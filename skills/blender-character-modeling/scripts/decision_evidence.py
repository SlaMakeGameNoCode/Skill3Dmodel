"""Local evidence for already verified decisions. No transcript is copied into the study."""
import hmac
import os
from pathlib import Path
import re
from datetime import datetime
from contract import digest,load


def protected(data,open_existing):
    """Use Windows user protection. Off Windows use a private per-user validation key."""
    if os.name!="nt":
        root=Path(os.environ.get("XDG_STATE_HOME") or Path.home()/".local/state")/"blender-character-modeling"
        key=root/"decision.key"
        if not open_existing and not key.exists():
            root.mkdir(mode=0o700,parents=True,exist_ok=True)
            try:
                with os.fdopen(os.open(key,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
                    f.write(os.urandom(32))
            except FileExistsError:
                pass
        secret=key.read_bytes()
        if len(secret)!=32 or key.is_symlink() or key.stat().st_mode&0o077:
            raise OSError("Cannot verify the private decision key")
        if open_existing:
            payload,signature=data[:-32],data[-32:]
            return payload if hmac.compare_digest(signature,hmac.digest(secret,payload,"sha256")) else b""
        return data+hmac.digest(secret,data,"sha256")
    import ctypes as c
    class Blob(c.Structure):
        _fields_=[("size",c.c_uint32),("ptr",c.c_void_p)]
    buf=c.create_string_buffer(data)
    src,dst=Blob(len(data),c.addressof(buf)),Blob()
    api=c.windll.crypt32
    call=api.CryptUnprotectData if open_existing else api.CryptProtectData
    if not call(c.byref(src),None,None,None,None,1,c.byref(dst)):
        raise OSError("The local user could not verify this decision receipt")
    try:
        return c.string_at(dst.ptr,dst.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(dst.ptr))


class Proof:
    def __init__(self,folder,stamp):
        self.stamp=stamp.encode("ascii")
        self.root=folder/".decision-receipts"
        self.path=self.root/(stamp+".bin")

    def local(self):
        return self.path.resolve()==self.path and not self.path.is_symlink() and not self.root.is_symlink()

    def valid(self):
        try:
            return (self.local() and self.path.is_file() and 0<self.path.stat().st_size<=16384
                    and hmac.compare_digest(protected(self.path.read_bytes(),True),self.stamp))
        except (OSError,RuntimeError):
            return False

    def remember(self):
        if not self.local():
            raise ValueError("Decision evidence must stay inside the study")
        sealed=protected(self.stamp,False)
        self.root.mkdir(exist_ok=True)
        try:
            with self.path.open("xb") as stream:
                stream.write(sealed)
        except FileExistsError:
            if not self.valid():
                raise ValueError(f"Damaged decision evidence at {self.path}. Restore the verified receipt") from None


def proof_for(folder,study,action,target,quote,brief,context):
    if not folder or not study.get("started_at"):
        return None
    # The immutable study already includes the originating thread, views, image
    # fingerprints, registration and creation time. A new frame needs a new reply.
    stamp=digest(["decision-v1",study,action,target,quote,brief,context])
    return Proof(Path(folder).resolve(),stamp)


def submitted(meta,page,answers,thread,after,job,number,tab):
    """Only one identified question of a submitted DOC.LAB round from this conversation."""
    if meta["id"]!=job or type(number) is not int or number<1:
        return ()
    row=next(r for r in meta["vong"] if r["so"]==number)
    if row.get("loai")!="trang" or row.get("t3")!=thread.lower():
        return ()
    opened=datetime.fromisoformat(row["tao"].replace("Z","+00:00")).timestamp()
    sent=answers.get("gui")
    if type(sent) not in (int,float) or not after<=opened<=sent/1000:
        return ()
    question=next(t for t in page["tab"] if t["id"]==tab and t.get("pa"))
    selected=answers.get("chon",{}).get(tab)
    options=question["pa"]
    result=[]
    if type(selected) is int and 0<=selected<len(options):
        result.append(options[selected]["ten"])
    elif selected=="rieng":
        result.append(answers["rieng"][tab]["ten"])
    remark=answers.get("loi",{}).get(tab)
    # A written qualification overrides a potentially ambiguous selected option.
    return [remark] if isinstance(remark,str) and remark.strip() else result


def sent_reply(folder,thread,after,action,target,quote):
    from decisions import normalize, view_option
    if not thread or os.environ.get("T3CODE_THREAD_ID")!=thread:
        return False
    try:
        case=Path(folder).resolve()
        locator=load(case/"plan.json").get("decision_pages",{}).get(action+"."+target)
        if not locator:
            return False
        job,n,tab=locator["job"],locator["round"],locator["tab"]
        if not re.fullmatch(r"[\w-]{1,96}",job) or type(n) is not int or n<1:
            return False
        project=next(p for p in case.parents if (p/"docs/trang").is_dir())
        base=project/"docs"/"trang"/job
        files=(base/"viec.json",base/f"vong-{n}.json",base/f"vong-{n}.tra-loi.json")
        if any(f.resolve()!=f or not f.is_file() or f.stat().st_size>8*1024*1024 for f in files):
            return False
        meta,page,answers=(load(f) for f in files)
        lines=submitted(meta,page,answers,thread,after,job,n,tab)
        if not any(isinstance(line,str) and normalize(line)==normalize(quote) for line in lines):
            return False
        if action=="primary" and view_option(target,quote):
            index=answers.get("chon",{}).get(tab)
            if type(index) is not int or str(answers.get("loi",{}).get(tab,"")).strip():
                return False
            question=next(t for t in page["tab"] if t["id"]==tab)
            options=question["pa"]
            title=normalize(question.get("ten","")).rstrip("?.!")
            if not re.fullmatch(r"(?:(?:chọn|ưu tiên|dùng|lấy) (?:góc|hình|ảnh|mặt)(?: nào)?(?: làm chuẩn)?|(?:choose|select) (?:the )?(?:primary )?view)",title):
                return False
            return (len(options)>1 and 0<=index<len(options) and normalize(options[index]["ten"])==normalize(quote)
                    and sum(view_option(target,o["ten"]) for o in options)==1)
        return True
    except (StopIteration,OSError,KeyError,ValueError,TypeError,AttributeError,RuntimeError):
        return False
