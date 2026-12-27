import argparse
import functools
import hashlib
import hmac
import json
import re
import secrets
import shlex
import shutil
import sys
import time
from contract import create, digest, files, hash_file, initial_plan, load, tools_key, valid_text
from workflow import Flow, IDENTITY, STRUCTURE, REVIEW, reasons
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
WRITERS = {SCRIPTS}
BUNDLED = SCRIPTS.parent / "references"
PICTURES = BUNDLED / "pictures"
VERSION = 5
LETTERS, LENGTH, WORK = "CFHJKLMNPRTXY3479", 5, 12000
AXES = {"front": "x", "back": "x", "side_pos_x": "y", "side_neg_x": "y"}
TASK = "Task"
LEFTOVERS = "Leftovers"
SHEETS = "Sheets"
RUNS = "Runs"
HEAD = "Bald head"
OUTLINE = "Outline"
OWN = TASK, SHEETS, RUNS, HEAD, OUTLINE, LEFTOVERS, REVIEW, IDENTITY, STRUCTURE
LOOK = "Look "
FRAMED = "framed:"
REST = "stains, gaps and the rest"
HOW = "how"
PROGRESS = "progress.md"
FINISH = "finish.json"
AFTER = {
    14: ("LOW planned, triangles per part", "low-poly-optimization.md"),
    15: ("quad topology built", "game-mesh.md"),
    16: ("cage checked beside HIGH", "game-mesh.md"),
    17: ("bent at the joints", "game-mesh.md"),
    18: ("normals", "game-surface.md"),
    19: ("UVs", "surfacing-and-delivery.md"),
    20: ("delivery triangles", "game-surface.md"),
    21: ("texture, bake and shading", "surfacing-and-delivery.md"),
    22: ("final views compared with the design", "surfacing-and-delivery.md"),
    23: ("saved file reopened, exports imported again", "surfacing-and-delivery.md"),
}
ALWAYS = 22, 23
LOOKS = "20", "40", "60", "user"
ASKED = {"asked": "the request in the user's own words", "output": "what you will hand over", "keep": "what must survive, or `nothing`"}
PAGES = "hair", "body", "hands-feet", "clothes"
TASK_LINES = f"\n## {TASK}\n" + "".join(f"- {name}:\n" for name in ASKED)
HEAD_LINES = f"\n## {HEAD}\ncode:\n" + "".join(f"- {name}:\n" for name in LOOKS)
CODE_LINE = re.compile(r"(?im)^(?:code|number):.*$")
EASY = re.compile(
    r"\b(simplif\w*|simpler|easier|good enough|close enough|negligible|not important|acceptable|too small|minor|out of scope|no time|lack of time|save time|skipped|not needed|unnecessary|optional)\b"
    r"|đơn giản|không đáng kể|tạm được|quá nhỏ|không cần|bỏ qua|hết thời gian", re.IGNORECASE,
)
TEMPLATE = f"""# Items

Open every picture named below. A code of {LENGTH} characters stands somewhere in each, at another place every time. Write it behind `code:`, then one line for each item you see:

    - name: attached to, covered by, what lies under it, observed or inferred

Only a repeated close-up may say - nothing new. Under every outline picture describe the silhouette and any broken lines. Link every item to its own paths in plan.json. Record -> exact object names, -> texture or -> left out: user: and the exact request when a feature is built or explicitly omitted.
{TASK_LINES}"""


def fresh_code():
    return "".join(secrets.choice(LETTERS) for _ in range(LENGTH))


def is_code(text):
    return bool(re.fullmatch(f"[{LETTERS}]{{{LENGTH}}}", text))


@functools.lru_cache(maxsize=None)
def seal(picture, code):
    return hashlib.pbkdf2_hmac("sha256", str(code).upper().encode(), picture.encode(), WORK).hex()[:20]


def sheets(*numbers, must=False):
    index = PICTURES / "index.json"
    if must and not index.is_file():
        raise ValueError(f"Restore the required tutorial index at {index}")
    known = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else {}
    if must:
        selected=[name for name,row in known.items() if set(numbers).intersection(row["steps"]) and row.get("must")]
        missing=[name for name in selected if not (PICTURES/name).is_file()]
        if not selected or missing:
            raise ValueError(f"Restore required tutorial images for {numbers} at {PICTURES}: {missing}")
    return {name: own for name, own in known.items() if {*numbers} & {*own["steps"]} and (own.get("must") or not must) and (PICTURES / name).is_file()}


def read_items(path):
    sections, own = {}, None
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else ():
        if line.startswith("## "):
            own = sections.setdefault(line[3:].strip(), {"code": None, "items": []})
        elif own is not None and (found := re.match(r"(?:code|number):\s*`?(\w+)", line, re.IGNORECASE)):
            own["code"] = found[1].upper()
        elif own is not None and re.match(r"[-*]\s+\S", line):
            text, _, made = line[1:].replace("→", "->").partition("->")
            own["items"].append((text.strip(), made.strip()))
    return sections


def name_of(line):
    return line.lstrip("-* ").partition(":")[0].strip().strip("`")


def repeats(text):
    return text.lower().startswith("nothing new")


def listed(names, most=6, between=", "):
    return between.join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def carried(name, objects):
    return bool(name) and not any(c in name for c in "*?[]") and any(name in (obj, re.sub(r"\.[LR]$", "", obj)) for obj in objects)


def called():
    if shutil.which("blender"):
        return "blender"
    path = getattr(getattr(sys.modules.get("bpy"), "app", None), "binary_path", "")
    return Path(path).as_posix() if path else ""


def measured_conflict(why, table, views, item=None, frame=None):
    """Resolve a contradiction from calibrated board rows. Pixel values never come from prose."""
    match=re.fullmatch(r"conflict\s+(\S+)\s+(\S+)\s+(.+)",why,re.I)
    if not match or not valid_text(match[3],5):
        return None
    ka,kb=match[1],match[2]
    a,b=table.get(ka,{}),table.get(kb,{})
    if (ka.split("@")[0]!=kb.split("@")[0] or a.get("view")==b.get("view")
            or any(r.get("source")!="measured" or r.get("projected") or r.get("view") not in views for r in (a,b))):
        return None
    va,vb=views[a["view"]],views[b["view"]]
    if AXES.get(va["view"])!=AXES.get(vb["view"]) or a["op"]=="slope":
        return None
    common=set(a["items"]) & set(b["items"])
    if not common or (item and item not in common):
        return None
    if frame:
        local=next((r for r in (a,b) if r["view"]==frame["view"]),None)
        if not local:
            return None
        x,y,X,Y=frame["pixels"]
        pad=local["floor"]
        if not any(x-pad<=u<=X+pad and y-pad<=v<=Y+pad for u,v in (local["a"],local["b"])):
            return None
    margin=sum(max(r["floor"],r["scale"]*r["pct"]/100)*v["unit"] for r,v in ((a,va),(b,vb)))
    if abs(a["target"]*va["unit"]-b["target"]*vb["unit"])<=margin:
        return None
    return {k:{"view":r["view"],"px":r["target"]} for k,r in ((ka,a),(kb,b))}


def refused(why, tried, *, identity=False, decisions=(), conflict=None):
    if why.lower().startswith("user:"):
        quote=why.partition(":")[2].strip()
        if quote in decisions and quote:
            return None
        return "the user must explicitly accept this frame code or item in a separate reply recorded under Reviews"
    if identity:
        return "resolve the head or face difference or cite the user's explicit decision"
    if easy := EASY.search(why):
        return f"'{easy[0]}' says that it was less work or matters little, and only the user decides that"
    if not valid_text(why,5):
        return "give a specific reason for this residual difference"
    if re.search(r"[-+]?\d+(?:\.\d+)?\s*(?:px|mm|%|pixels?)",why,re.I):
        return "do not type pixel claims. Cite two board keys with conflict KEY_A KEY_B and a reason"
    if why.casefold().startswith("conflict "):
        return None if conflict else "the two board rows do not establish a conflict at this location"
    return "a smaller difference still needs correction, a measured source conflict or explicit user acceptance"


def finish_open(folder):
    from finish import final_states
    return [f"Step {n}: {row['reason']}" for n,row in final_states(Path(folder).resolve()).items() if row["applicable"] and row["status"] in ("FAILED","WORKING")]


class Steps:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        path = self.folder / "study.json"
        if not path.is_file():
            raise ValueError(f"{self.folder} holds no study. Run study_sheet.py on the views first")
        self.study = json.loads(path.read_text(encoding="utf-8"))
        self.legacy = self.study.get("version") in (3,4)
        if not self.legacy and self.study.get("version") != VERSION:
            raise ValueError(f"{self.folder} was written by another version of this skill. Run study_sheet.py again with a new --out. Your lines in items.md stay, only the codes are new")
        self.key = hashlib.sha256(path.read_bytes()).digest()
        self.views = (self.folder / self.study["views_file"]).resolve()
        self.items = self.views.parent / "items.md"
        self.log = self.folder / "steps.jsonl"

    def _mark(self, entry):
        if Path(sys._getframe(1).f_code.co_filename).resolve()!=Path(__file__).resolve():
            raise ValueError("Journal stamps are internal. Run the check that produced this record")
        return hmac.new(self.key, json.dumps(entry, ensure_ascii=False, sort_keys=True).encode(), "sha256").hexdigest()[:16]

    def note(self, **entry):
        if Path(sys._getframe(1).f_code.co_filename).resolve().parent not in WRITERS:
            raise ValueError(f"Only the tools of this skill write into {self.log}. Run the tool of that step")
        if self.legacy:
            raise ValueError(f"v{self.study['version']} is readable for review only. Create a new v5 study before continuing")
        entry = json.loads(json.dumps({"tools": tools_key(), "project_root":str(self.items.parent), "at": time.strftime("%Y-%m-%d %H:%M"), **entry}, ensure_ascii=False))
        from receipts import seal_record
        number=len(self.log.read_text(encoding="utf-8").splitlines())+1 if self.log.is_file() else 1
        seal_record(self.log,entry,number)
        with self.log.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps({**entry, "mark": self._mark(entry)}, ensure_ascii=False) + "\n")

    def notes(self, key=None):
        from receipts import check_records
        found = []
        for count, line in enumerate(self.log.read_text(encoding="utf-8").splitlines() if self.log.is_file() else (), 1):
            entry = json.loads(line)
            if entry.pop("mark", None) != self._mark(entry):
                raise ValueError(f"Line {count} of {self.log} was not written by a tool of this skill. Take it out and run the tool of that step")
            found.append(entry)
        check_records(self.log,found,required=not self.legacy)
        from evidence_paths import local_entry
        return [local_entry(entry,self.items.parent) for entry in found if key is None or key in entry]

    def names(self):
        given = json.loads(self.views.read_text(encoding="utf-8")) if self.views.is_file() else []
        return [*self.study["figures"], *(entry["name"] for entry in given if entry.get("view") == "other")]

    def open_list(self):
        text = self.items.read_text(encoding="utf-8") if self.items.is_file() else TEMPLATE
        known = read_items(self.items)
        if f"\n## {TASK}" not in text:
            front, mark, tail = text.partition("\n## ")
            text = front.rstrip("\n") + "\n" + TASK_LINES + mark + tail
        at = min((text.find(f"\n## {name}") for name in OWN[1:] if f"\n## {name}" in text), default=len(text))
        new = "".join(f"\n## {picture}\ncode:\n" for picture in self.study["close_ups"] if picture not in known)
        if self.study.get("sheets") and SHEETS not in known:
            new += f"\n## {SHEETS}\n" + "".join(f"- {name}:\n" for name in self.study["sheets"])
        tail = text[at:] if LEFTOVERS in known else text[at:].rstrip("\n") + f"\n\n## {LEFTOVERS}\n"
        if self.legacy:
            raise ValueError(f"Read-only v{self.study['version']} study")
        if not (self.folder/"plan.json").exists():
            create(self.folder/"plan.json",initial_plan(self.study["figures"]))
        for title,keys in ((IDENTITY,["curves","likeness"]),(STRUCTURE,["anatomy"]),(REVIEW,[])):
            if title not in known:
                new+=f"\n## {title}\n"+"".join(f"- {k}:\n" for k in keys)
        self.items.write_text(text[:at].rstrip("\n") + "\n" + new + "\n" + tail.lstrip("\n"), encoding="utf-8")

    def open_run(self, folder):
        self.open_list()
        said = {name: codes for name, codes in self.said(RUNS).items() if codes}
        said.setdefault(Path(folder).name, "")
        text = re.sub(rf"\n## {RUNS}\n.*?(?=\n## |\Z)", "", self.items.read_text(encoding="utf-8"), flags=re.DOTALL)
        front, mark, tail = text.partition(f"\n## {LEFTOVERS}")
        self.items.write_text(front.rstrip("\n") + "\n" + "\n".join([f"\n## {RUNS}", *(f"- {name}: {codes}".rstrip() for name, codes in said.items())]) + "\n" + mark + tail, encoding="utf-8")

    def prompt_review(self,folder):
        self.open_run(folder)
        text=self.items.read_text(encoding="utf-8")
        head=f"## {REVIEW}\n"
        if Path(folder).name not in self.said(REVIEW):
            self.items.write_text(text.replace(head,head+f"- {Path(folder).name}:\n",1),encoding="utf-8")

    def new_run(self,path):
        path=Path(path)
        if path.exists() or path.is_symlink() or ":" in path.name or any(Path(n["run"]).name.casefold()==path.name.casefold() for n in self.notes("run")):
            raise ValueError(f"Use a fresh, uniquely named --out directory for each attempt: {path}")

    def record_run(self,folder,seals,extra=(),review=True,**record):
        folder=Path(folder).resolve()
        self.note(run=str(folder),seals=seals,files=files([*(folder/f for f in seals),*extra]),**record)
        (self.prompt_review if review else self.open_run)(folder)

    def not_opened(self, entry):
        run = Path(entry["run"]).name
        codes = re.findall(f"[{LETTERS}]{{{LENGTH}}}", self.said(RUNS).get(run, "").upper())
        # People usually enter the codes in picture order. Verify the matching
        # position first. Reordered responses still use the same per-picture verifier.
        missing=[]
        for i,(name,sealed) in enumerate(entry["seals"].items()):
            place=f"{run} {name}"
            if i<len(codes) and seal(place,codes[i])==sealed:
                continue
            if not any(seal(place,code)==sealed for j,code in enumerate(codes) if j!=i):
                missing.append(name)
        return missing

    def to_open(self, entry):
        return (
            f"open these pictures in {entry['run']}, correct what is off, and write the codes that stand in them "
            f"behind `- {Path(entry['run']).name}:` under {RUNS} in {self.items}: {listed(self.not_opened(entry), 40)}"
        )

    def open_answers(self, name, lines):
        self.open_list()
        text = self.items.read_text(encoding="utf-8")
        own = re.search(rf"\n## {name}\n.*?(?=\n## |\Z)", text, flags=re.DOTALL)
        if own:
            text = text[: own.start()] + CODE_LINE.sub("code:", own[0]) + text[own.end() :]
        else:
            front, mark, tail = text.partition(f"\n## {LEFTOVERS}")
            text = front.rstrip("\n") + "\n" + lines + mark + tail
        self.items.write_text(text, encoding="utf-8")
        return bool(own)

    def open_head(self):
        return self.open_answers(HEAD, HEAD_LINES)

    def open_outline(self, views):
        return self.open_answers(OUTLINE, f"\n## {OUTLINE}\ncode:\n" + "".join(f"- {name}:\n" for name in (*views, "user")))

    def said(self, name):
        own = read_items(self.items).get(name, {"items": []})
        return {key.strip(): text.strip() or made for key, _, text, made in ((*text.partition(":"), made) for text, made in own["items"])}

    def answers(self, name, keys, least=3):
        own, said = read_items(self.items).get(name, {"code": None}), self.said(name)
        return own["code"], [key for key in keys if len(said.get(key, "").split()) < (least if key != "user" else 1)]

    def seen(self):
        return {name: own for name, own in read_items(self.items).items() if name in self.study["close_ups"] and not name.startswith("outline-")}

    def items_of(self, picture):
        own = self.seen().get(picture, {"items": []})["items"]
        return [name_of(text) for text, made in own if not repeats(text) and not made.lower().startswith("left out")] + [REST]

    def looks(self):
        return (self.notes("look") or [{"look": {}}])[-1]["look"]

    def open_looks(self, model, areas, file, *, coverage=None):
        text = self.items.read_text(encoding="utf-8")
        shape = rf"\n## {LOOK}(.+)\n((?s:.*?))(?=\n## |\Z)"
        before = {name.strip(): lines.splitlines() for name, lines in re.findall(shape, text)}
        text = re.sub(shape, "", text).rstrip("\n") + "\n"
        dropped = []
        for name, area in areas.items():
            lines = [line for line in before.get(name, []) if line.strip() and not line.startswith(FRAMED)]
            code = [line for line in lines if CODE_LINE.match(line)] if area["kept"] else []
            stale = [] if area["kept"] else [line for line in lines if is_code(name_of(line))]
            lines = [line for line in lines if not CODE_LINE.match(line) and line not in stale]
            dropped += [f"{name}: {line.partition(':')[2].strip()}" for line in stale]
            known = {name_of(line) for line in lines}
            count = len(area["frames"])
            framed = [f"{FRAMED} {count} here. Write one line for each: `- CODE: what differs there`"] if count else []
            text += "\n".join([f"\n## {LOOK}{name}", *(code or ["code:"]), *framed, *lines, *(f"- {item}:" for item in area["items"] if item not in known)]) + "\n"
        self.items.write_text(text, encoding="utf-8")
        self.note(coverage=coverage, look={name: {key: value for key, value in area.items() if key != "kept"} for name, area in areas.items()}, sha256=model, file=file, files=files([self.folder / file, *(a["picture"] for a in areas.values())]))
        return dropped

    def decisions(self,sections=None):
        sections=sections or read_items(self.items)
        decisions={made.partition(":")[2].strip() for _,made in sections.get(REVIEW,{}).get("items",[])
                   if made.lower().startswith("user:")}
        for group in (HEAD,OUTLINE):
            value=self.said(group).get("user","")
            if value.casefold().startswith("user:"):
                decisions.add(value.partition(":")[2].strip())
        return decisions

    def approved(self,action,target,quote,*,evidence=None):
        from decisions import confirmed
        return confirmed(self.study,action,target,quote,self.said(TASK).get("asked",""),self.folder,context=evidence)

    def looked(self):
        sections = read_items(self.items)
        decisions=self.decisions(sections)
        plan=load(self.folder/"plan.json") if (self.folder/"plan.json").exists() else {}
        identities={n for n,e in plan.get("items",{}).items() if e.get("group") in ("face","head")}
        results=None
        explanations=set()
        surface_notes=set()
        context=None
        found = {key: [] for key in ("unread", "bare", "open", "refused", "stays")}
        for name, area in self.looks().items():
            own = sections.get(LOOK + name, {"code": None, "items": []})
            if seal(name, own["code"]) != area["seal"]:
                found["unread"].append(area["picture"])
                continue
            lines={name_of(text): (text.partition(":")[2].strip(), made) for text, made in own["items"]}
            if len(lines)!=len(own["items"]):
                found["refused"].append((name,"give one answer for each item and frame"))
            codes = {}
            for number, frame in enumerate(area["frames"], 1):
                code = next((key for key in lines if is_code(key) and seal(f"{name} {number}", key) == frame["seal"]), None)
                if code:
                    codes[code] = frame
                else:
                    found["bare"].append(f"frame {number} of {len(area['frames'])} in {name}")
            for item in (*lines, *(item for item in area["items"] if item not in lines)):
                said, made = lines.get(item, ("", ""))
                label, tried = f"{item} in {name}", codes.get(item, area)["tried"]
                why = re.match(r"stays:\s*(.*)", made, re.IGNORECASE)
                if is_code(item) and item not in codes:
                    found["refused"].append((label, "no frame of this picture carries this code"))
                elif not said:
                    found["bare"].append(label)
                elif why:
                    frame=codes.get(item)
                    identity=item in identities or bool(frame and frame.get("identity"))
                    conflict=None
                    if why[1].casefold().startswith("conflict "):
                        if context is None:
                            last=Flow(self).latest
                            context=(load(last["board"]["board"]),load(Path(last["curves"]["run"])/"curves.json")["views"])
                        conflict=measured_conflict(why[1],*context,None if frame else item,frame)
                    quote=why[1].partition(":")[2].strip()
                    approved=quote in decisions and self.approved("accept",item,quote,evidence=[name,area["seal"],frame])
                    no=refused(why[1],tried,identity=identity,decisions={quote} if approved else (),conflict=conflict)
                    if no and why[1].casefold().startswith("user:"):
                        from decisions import example
                        no+=f". Example of a separate reply: {example('accept',item)}"
                    if frame and frame.get("twin") and conflict:
                        no="paired differences require independent evidence for both sides or an explicit user decision"
                    if not valid_text(said,4):
                        no="describe the observed difference in this frame"
                    if not why[1].casefold().startswith("user:"):
                        token=" ".join(why[1].casefold().split())
                        if token in explanations:
                            no="repeated explanation. Describe this particular residual difference"
                        explanations.add(token)
                    if no:
                        found["refused"].append((label,no))
                    else:
                        found["stays"].append({"name":item,"picture":name,"said":said,"why":why[1],
                                               "code":item if frame else None,"measurements":conflict})
                elif item==REST:
                    note=" ".join(said.casefold().split())
                    if not note.startswith("clear ") or not valid_text(note[6:],4) or note in surface_notes:
                        found["refused"].append((label,"inspect the local surface and turns. Use clear followed by a distinct observation, or describe the outstanding difference"))
                    surface_notes.add(note)
                elif area.get("wire") and re.match(r"good\b", said, re.IGNORECASE):
                    if len(said.split()) < 5:
                        found["refused"].append((label, "say in words what the loops do there"))
                elif said.lower().startswith("hidden "):
                    if area.get("wire") or item in codes or not self.valid_hidden(item,said):
                        found["refused"].append((label,"reserve hidden for a fully occluded item and describe its base fit"))
                elif said.lower().rstrip(".") == "same" and item in identities:
                    found["refused"].append((label, "link the actual identity measurement as checked <key> and describe the likeness"))
                elif said.lower().startswith("checked "):
                    measure = said.split()[1] if len(said.split())>1 else ""
                    if results is None:
                        results=self.color_results()
                    if item in codes or area.get("wire") or not self.valid_measure(item,measure,said,plan,results):
                        found["refused"].append((label,"cite a passing measurement for this item and the observed shape"))
                elif said.lower().rstrip(".") == "same" and (item in codes or area.get("wire")):
                    found["refused"].append((label, "the tool measured a difference in this frame, so say what it is" if item in codes else "say in words what the loops do there"))
                elif said.lower().rstrip(".") != "same":
                    found["open"].append(f"{label}: {said}")
        return found

    def unlisted(self):
        sections, bare, unread = read_items(self.items), [], []
        for picture, sealed in self.study["close_ups"].items():
            own = sections.get(picture, {"code": None, "items": []})
            if not own["items"]:
                bare.append(picture)
            elif seal(picture, own["code"]) != sealed:
                unread.append(picture)
        return bare, unread

    def unopened(self, *numbers):
        said = self.said(SHEETS)
        return [name for name, own in self.study.get("sheets", {}).items() if {*numbers} & {*own["steps"]} and seal(name, said.get(name, "").strip("` ")) != own["seal"]]

    def before_sheets(self, label, *numbers):
        names = self.unopened(*numbers)
        return [
            f"{label}, sheets: open these pictures of how it is done in {self.folder / HOW} and copy the code that stands in each "
            f"into {self.items} under {SHEETS}, one line each, as in `- {names[0]}: CODE`: {listed(names, 40)}. {BUNDLED / 'pictures.md'} names the page that explains each"
        ] if names else []

    def valid_hidden(self,item,said):
        entry=load(self.folder/"plan.json").get("items",{}).get(item,{})
        return (entry.get("mode")=="hidden" and bool(entry.get("views"))
                and all(isinstance(v,dict) and valid_text(v.get("hidden")) for v in entry["views"].values())
                and valid_text(said,6))

    def color_results(self):
        return next((r.get("results",{}) for r in reversed(self.notes("stage")) if r["stage"]=="colors"),{})

    def valid_measure(self,item,key,said,plan=None,results=None):
        if not valid_text(said,5):
            return False
        if plan is None:
            plan=load(self.folder/"plan.json")
        entry=plan.get("items",{}).get(item,{})
        which=entry.get("part")
        if plan.get("profile")=="human":
            from metrology import FEATURE_MEASURES
            allowed=FEATURE_MEASURES.get(entry.get("feature"))
            if allowed and key[len(which or "")+1:].split("@")[0] not in allowed|{"trace"}:
                return False
        if results is None:
            results=self.color_results()
        result=results.get(key)
        if entry.get("mode") in ("mesh","paint"):
            visible={v:set(lines) for v,lines in entry.get("views",{}).items() if isinstance(lines,list)}
            checked={}
            for r in results.values():
                if r.get("source")=="traced" and item in r.get("items",[]):
                    if not r["passed"] or r.get("awaiting_assembly"):
                        return False
                    checked[r["view"]]=set(r["paths"])
            if not visible or checked!=visible:
                return False
        return bool(which and key.split("@",1)[0].rpartition(".")[0]==which and result
                    and result["passed"] and item in result.get("items",[]))

    def row_evidence(self, records=None, toolkey=None):
        """A new complete sampling can replace an older run without editing its history."""
        current=toolkey or tools_key()
        rows=[r for r in (self.notes("rows") if records is None else records) if "rows" in r and r.get("tools")==current]
        for name,fig in self.study["figures"].items():
            lo,hi=fig["px"][1::2]
            sampled,used=set(),[]
            for r in reversed(rows):
                if r["view"]!=name:
                    continue
                points={y for y in r.get("sampled",[]) if type(y) is int and lo<=y<hi}
                if points-sampled:
                    used.append(r)
                    sampled.update(points)
            yield name,len(sampled)/max(1,hi-lo),used

    def rows_read(self):
        return {v:share for v,share,_ in self.row_evidence()}

    def command(self, script, *options, scene=()):
        noted = [entry["blender"] for entry in self.notes("blender") if Path(entry["blender"]).is_file()]
        words = [called() or (noted or ["blender"])[-1], "--background", "--factory-startup", "--disable-autoexec", *scene, "--python-exit-code", "1", "--python"]
        plain = [option.as_posix() if isinstance(option, Path) else str(option) for option in options]
        return shlex.join([*words, (SCRIPTS / f"{script}.py").as_posix(), "--", "--study", self.folder.as_posix(), *plain])

    def on_model(self, script, *options, model="HEAD.blend"):
        return self.command(script, *options, scene=(model.as_posix() if isinstance(model, Path) else model,))

    def pictures(self, *kinds):
        return [str(self.folder / name) for name in self.study["close_ups"] if any(f"-{kind}-" in name for kind in kinds)]

    def in_perspective(self):
        return all(figure.get("perspective") for figure in self.study["figures"].values())

    def next_step(self):
        return self.open_step() or f"Every step is closed. Write the handoff, with what stays different and what was not asked for. The user asked: {self.said(TASK).get('asked')}"

    def statuses(self):
        if self.legacy:
            raise ValueError(f"Read-only v{self.study['version']} history. See workflow.md before building or claiming v5 completion")
        return Flow(self).statuses()

    def open_step(self):
        if self.legacy:
            return f"Next: legacy v{self.study['version']} study is readable, but unverified. Create a v5 study in a fresh folder (workflow.md)"
        _,next_step=self.statuses()
        return f"Next: {next_step}" if next_step else None

    def before_build(self,rough=False):
        if self.legacy:
            return [self.open_step()]
        stop="4.2" if rough else "7.0"
        problems=reasons(self,stop)
        return problems or ([] if rough else self.before_sheets("Step 7",7))

    def no_human_head(self):
        plan=load(self.folder/"plan.json")
        return plan.get("nonhuman_evidence") if plan.get("profile")=="nonhuman" else None

    def before_hair(self):
        return reasons(self,"7")

    def before_parts(self):
        return self.before_hair()

    def look_key(self):
        plan=load(self.folder/"plan.json") if (self.folder/"plan.json").is_file() else {}
        from contract import border_inputs,join_inputs
        # The file stamps cover the pictures themselves. Only their location can change.
        looks={k:{i:v for i,v in area.items() if i!="picture"} for k,area in self.looks().items()}
        return digest([looks,self.looked(),self.ended("left out"),self.ended("texture"),
                       {k:plan.get(k) for k in ("topology","rules","direct_low_request","absent","absence_views")},border_inputs(plan),join_inputs(plan),
                       {n:d for n,d in read_items(self.items).items() if n.startswith(LOOK) or n==LEFTOVERS}])

    def before_handover(self, model=None):
        last = (self.notes("look") or [None])[-1]
        if not last:
            run = self.on_model("part_check", "--out", self.folder.parent / "parts-01", model="COLORED.blend")
            return [f"Step 13, look: the parts have not stood beside the sheet yet. Run on the finished build: {run}"]
        if model and last["sha256"] != model:
            return ["Step 13, look: the parts were looked at in another build. Run part_check.py on this one. Pictures that did not change keep their lines"]
        found = self.looked()
        reasons = []
        if found["unread"]:
            reasons.append(
                f"Step 13, look: open these pictures. In {self.items}, under the heading `## {LOOK}<picture>`, copy the code that stands somewhere in each, "
                f"describe every pink frame and use checked <key> for facial identity. Inspect: {listed(found['unread'], 60)}"
            )
        if found["bare"]:
            reasons.append(f"Step 13, look: these have no line in {self.items} yet. Use checked <key> for identity. Describe differences and actual wire flow: {listed(found['bare'], 60)}")
        if found["refused"]:
            why = {}
            for label, no in found["refused"]:
                why.setdefault(no, []).append(label)
            reasons.append("Step 13, look: these lines do not count. " + ". ".join(f"{no[0].upper()}{no[1:]}: {listed(labels, 60)}" for no, labels in why.items()))
        if found["open"]:
            reasons.append(
                f"Step 13, look: {len(found['open'])} differences are open in {self.items}. Correct the affected units and rerun part_check.py. "
                "What still differs after that may end with `-> stays: ` and the reason the user will read. Without a correction a difference stays only "
                f"for a local measured conflict (conflict KEY_A KEY_B and a reason) or a quoted user decision. Head and face frames require a fix or the user's words. Open: {listed(found['open'], 12, '; ')}"
            )
        return reasons

    def unlaid(self):
        return reasons(self,"10")

    def outline_open(self):
        return reasons(self,"11")

    def outline_tried(self,view,current):
        rows=self.notes("outline")
        if not rows:
            return False
        last=rows[-1]
        return any(r.get("key")==last.get("key") and r.get("cameras")==last.get("cameras")
                   and r["geometry"]!=last["geometry"] and view in r["outline"] and current>r["outline"][view]+.0001
                   for r in rows[:-1])

    def left_out_badly(self):
        weak = [f"{name}, because {no}" for name, why in self.ended("left out").items() if (no := None if why.lower().startswith("user:") and valid_text(why) else "quote the explicit user omission")]
        return [f"Steps 7 to 10, parts: build these items, paint them (`-> texture`) or ask the user and end the line with `-> left out: user: ` and their words. The reasons in {self.items} do not count: {listed(weak, 40, '; ')}"] if weak else []

    def parts_open(self, objects):
        reasons, waiting, astray = self.left_out_badly(), [], []
        for text, made in (item for own in self.seen().values() for item in own["items"]):
            label = text.partition(":")[0]
            if repeats(text) or re.match(r"texture\b|left out:\s*\S", made, re.IGNORECASE):
                continue
            names = [name.strip() for name in made.split(",") if name.strip()]
            if not names:
                waiting.append(label)
            astray += [f"{name} ({label})" for name in names if not carried(name, objects)]
        if waiting:
            reasons.append(f"Steps 7 to 10, parts: build these items and end their lines in {self.items} with `-> object`: {listed(waiting, 40)}")
        if astray:
            reasons.append(f"Steps 7 to 10, parts: these objects are named in {self.items} and absent from the model: {listed(astray, 40)}")
        return reasons

    def before_look(self,objects):
        return reasons(self,"12") or self.parts_open(objects)

    def unanswered(self):
        open_items=[name for name in (HEAD, OUTLINE) if "no answer yet" in self.said(name).get("user", "").lower()]
        return open_items+[name_of(t) for t,m in read_items(self.items).get(REVIEW,{}).get("items",[]) if "no answer yet" in m.lower()]

    def passed(self):
        given, look = self.notes("delivered"), self.notes("look")
        if not given or not look or given[-1]["sha256"] != look[-1]["sha256"]:
            return False
        path = Path(given[-1]["delivered"])
        return path.is_file() and fingerprint(path) == given[-1]["sha256"]

    def ended(self, start):
        found = [item for own in self.seen().values() for item in own["items"]]
        return {text.partition(":")[0]: made.partition(":")[2].strip() for text, made in found if made.lower().startswith(start)}

    def summary(self):
        states,_=self.statuses()
        return [f"Step {n:2}  {r['status'] if r['applicable'] else 'OUT OF SCOPE':<12} {r['label']}  {r['reason']}" for n,r in states.items()]

    def told(self, entry):
        if "begin" in entry:
            return "Part", f"Started {entry['begin']}"
        if "study" in entry:
            return "3", f"Sheet studied, {entry['study']} pictures to open"
        if "rows" in entry:
            return "4", f"Rows of {entry['view']} read: " + ", ".join(f"{first} to {last} px, every {step}" for first, last, step in entry["rows"])
        if "curves" in entry:
            return "5", "Contour groups traced: " + ", ".join(f"{name} {len(curves)}" for name, curves in entry["curves"].items())
        if "board" in entry:
            return "4.2", f"Measurement board {entry['board']}"
        if "stage" in entry:
            return entry["stage"], " | ".join(entry.get("errors",[])) or f"Fit checked in {entry['run']}"
        if "head" in entry:
            return "7", f"Bald head measured, {entry['picture']}" + (f". Accepted because {entry['explained']}" if entry.get("explained") else "")
        if "overlay" in entry:
            return "7 to 10", f"{len(entry['overlay'])} objects laid under the lines of the picture"
        if "outline" in entry:
            return "11", "Outline measured: " + ", ".join(f"{name} {share:.1%}" for name, share in entry["outline"].items()) + f", {entry['picture']}"
        if "look" in entry:
            return "13", f"{len(entry['look'])} pictures beside the sheet, {sum(len(area['frames']) for area in entry['look'].values())} areas framed"
        return "13", f"Handed over: {entry['delivered']}"

    def write_progress(self):
        if self.legacy:
            return
        rows = [f"| {entry['at']} | {' | '.join(self.told(entry))} |" for entry in self.notes()]
        state = "\n".join(f"    {line}" for line in self.summary())
        text = f"# Progress\n\nThe tools write this file. It shows what was run and when, and where the character stands.\n\n{state}\n\n| Time | Step | What happened |\n| --- | --- | --- |\n" + "\n".join(rows) + "\n"
        (self.items.parent / PROGRESS).write_text(text, encoding="utf-8")

    def closing(self):
        self.write_progress()
        return f"{self.next_step()}\nActive character {self.where()}"

    def where(self):
        return f"Study: {self.folder.as_posix()}"


fingerprint = hash_file


def numbered(reasons):
    return "\n".join(f"{number}. {reason}" for number, reason in enumerate(reasons, 1))


def require(folder,rough=False):
    folder = Path(folder).resolve()
    steps=Steps(folder)
    problems=steps.before_build(rough)
    if problems:
        raise ValueError(f"Not yet. Check the source and blockout before detail.\n{numbered(problems)}")
    return steps


def prepare(steps):
    from metrology import templates
    flow=Flow(steps)
    plan=flow.plan
    names=flow.listed_items()
    draft=steps.folder/"inventory-template.json"
    if not plan.get("items") and names and not draft.exists():
        example={"part":"","group":"","feature":"","mode":"mesh","views":{v:[] for v in steps.study["figures"]}}
        create(draft,{name:example for name in names})
        print(f"Complete the map from {draft} and copy into plan.json / items")
    if plan.get("parts"):
        flow.inventory()
        for filename,data in zip(("measurements.json","observations.json"),templates(plan)):
            dest=steps.folder/filename
            if not dest.exists():
                create(dest,data)
                print(f"Created {dest}")


def main():
    p=argparse.ArgumentParser(description="Inspect a character study or enforce its final gate")
    p.add_argument("study",type=Path)
    p.add_argument("--finish",action="store_true",help="Existing asset only. Use a separate project directory")
    p.add_argument("--begin",help="Activate one named part after its prerequisites pass")
    p.add_argument("--templates",action="store_true",help="Prepare missing input forms without overwriting answers")
    p.add_argument("--check",action="store_true",help="Exit nonzero unless all applicable steps passed")
    p.add_argument("--json",action="store_true",help="Machine-readable status with no side effects")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8",errors="replace")
    if args.finish:
        from finish import final_states,init_finish
        root=args.study.resolve()
        if not root.is_dir():
            p.error("Choose an existing project folder")
        if not args.json and not args.check:
            init_finish(root)
        states=final_states(root)
        first=next((r for r in states.values() if r["applicable"] and r["status"]!="PASSED"),None)
        pending=f"Step {first['step']}: {first['reason']}" if first else None
        place=f"Finish: {root.as_posix()}"
    else:
        steps=Steps(args.study)
        if steps.legacy:
            print(json.dumps({"version":steps.study["version"],"runs":len(steps.notes()),"verified":False,"next":steps.open_step()}) if args.json else
                  f"{steps.where()}\nRead-only v{steps.study['version']} history, {len(steps.notes())} runs. No v5 pass.\n{steps.open_step()}")
            return int(args.check)
        if args.templates:
            prepare(steps)
        if args.begin:
            Flow(steps).begin(args.begin)
        states,pending=steps.statuses()
        place=steps.where()
        if not args.json and not args.check:
            steps.write_progress()
    warnings=list(dict.fromkeys(w for row in states.values() for w in row.get("warnings",[])))
    if args.json:
        report={"steps":states,"ready":not pending,"next":pending,"warnings":warnings,
                "scope":"finish_only" if args.finish else "full_character",
                "full_character_verified":not pending and not args.finish}
        if args.finish:
            report.update(unverified_steps=list(range(1,14)),notice="Existing source only. Steps 1–13 have not been checked here")
        print(json.dumps(report,ensure_ascii=False))
    else:
        for n,r in states.items():
            print(f"{n:2} {r['status'] if r['applicable'] else 'OUT OF SCOPE':<12} {r['label']} {r['reason']}")
        for warning in warnings:
            print("Warning: "+warning)
        if args.finish:
            print("FINISH ONLY. Existing supplied model. Steps 1–13 unverified. No approval of a new character.")
        print("Next: "+pending if pending else ("Requested finishing checks passed" if args.finish else
              "COMPLETE. Include the evidence, remaining differences and scope in the handoff"))
        print(place)
    return int(bool(pending) and args.check)


if __name__=="__main__":
    try:
        code=main()
    except (ValueError,OSError,KeyError,TypeError,IndexError) as e:
        print(f"NOT READY: {e}",file=sys.stderr)
        code=2
    if code:
        raise SystemExit(code)
