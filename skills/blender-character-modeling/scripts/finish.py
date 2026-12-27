"""Steps 14-23. A request determines scope, each actual audit is tied to its inputs and outputs."""
import json
from pathlib import Path
from contract import (changed, create, digest, files, hash_file, load, read, tools_key,
                      valid_text, validate_scope)

from evidence_paths import finish_path, local_files, local_path

REPORT="finish-steps.jsonl"
CONFIG="finish.json"
EACH=range(14,24)


def init_finish(root,s=None,delivery=None):
    dest=root/CONFIG
    if dest.exists():
        return
    plan=load(s.folder/"plan.json") if s else {}
    create(dest,dict(project_root=str(root.resolve()),asked=s.said("Task")["asked"] if s else "", origin="study" if s else "existing",
                     source=delivery or "",source_provenance="" if s is None else "From this verified character study",
                     profile=plan.get("profile","human"),basis=plan.get("basis",""),
                     topology=plan.get("topology","HIGH"),rules=plan.get("rules",{}),requested=plan.get("requested",[]),
                     direct_low_request=plan.get("direct_low_request"),exports=plan.get("exports",[]),evidence={},reviews={}))


def records(root):
    path=root/REPORT
    from receipts import check_records
    entries=[]
    out={}
    for n,line in enumerate(read(path).splitlines() if path.is_file() else (),1):
        entry=json.loads(line)
        key=entry.pop("stamp",None)
        if key!=digest(entry):
            raise ValueError(f"Damaged finish evidence at line {n}")
        entries.append(entry)
        out[entry["step"]]=entry
    check_records(path,entries,required=bool(entries))
    return out


def write_receipt(root,record):
    from receipts import seal_record
    path=root/REPORT
    record={**record,"project_root":str(root.resolve())}
    seal_record(path,record,len(read(path).splitlines())+1 if path.is_file() else 1)
    with path.open("a",encoding="utf-8") as fp:
        fp.write(json.dumps({**record,"stamp":digest(record)},ensure_ascii=False,allow_nan=False)+"\n")


def scope(root,config,s=None):
    if not valid_text(config.get("asked"),1) or not config.get("source"):
        raise ValueError("Fill the exact brief, source .blend, basis, requested steps and exports in finish.json")
    if s is None:
        src=finish_path(root,config,config["source"])
        related={root,src.parent}
        if src.parent.name.casefold() in {"model","models","high","final","output","exports","delivery"}:
            related.add(src.parent.parent)
        if (config.get("origin")!="existing" or any((p/"study.json").exists() or (p/"study"/"study.json").exists()
                or (p/"steps.jsonl").exists() for p in related) or any(root.glob("*/study.json"))):
            raise ValueError("Use the originating study for a new character. --finish is for independently supplied models")
        if not valid_text(config.get("source_provenance"),5):
            raise ValueError("Record who supplied the existing file and the requested finishing scope in source_provenance")
    else:
        plan=load(s.folder/"plan.json")
        def brief(value):
            return " ".join(value.split()).rstrip(".!?…")
        if config.get("origin")!="study" or brief(config["asked"])!=brief(s.said("Task")["asked"]) or any(config.get(k)!=plan.get(k) for k in ("requested","exports","rules","profile","basis","topology","direct_low_request")):
            raise ValueError("Finish scope differs from the brief in the originating study")
        delivered=s.notes("delivered")[-1]
        src=finish_path(root,config,config["source"])
        if src!=Path(delivered["delivered"]).resolve() or hash_file(src)!=delivered["sha256"]:
            raise ValueError(f"Finish source is not the approved HIGH. Check source in finish.json against {delivered['delivered']} and verify the file is unchanged")
    validate_scope(config)
    src=finish_path(root,config,config["source"])
    if src.suffix.lower()!=".blend" or not src.is_file() or not src.stat().st_size:
        raise ValueError("Give an existing, nonempty source .blend")
    return digest([{k:v for k,v in config.items() if k not in ("reviews","evidence")},hash_file(src)])


def evaluate(root,cfg,s,n,last,initial,done,advisories=None):
    from steps import seal
    auto=s is not None and not cfg["requested"] and not cfg["exports"] and n>=22
    if auto:
        delivered=s.notes("delivered")[-1]
        if n==22:
            from workflow import Flow, Pending
            if not delivered.get("seals"):
                raise ValueError("Missing final visual checks")
            try:
                flow=Flow(s)
                flow.visual(delivered,True)
                if advisories is not None:
                    advisories.extend(flow.warnings.values())
            except Pending as exc:
                return False,str(exc)
            if not delivered.get("final_views") or changed(delivered["final_views"]) or s.before_handover(delivered["sha256"]):
                raise ValueError("Missing or changed final views of the exact HIGH")
        else:
            path=Path(delivered["page"]).parent/"reopened.json"
            if changed({str(path):delivered.get("reopened","")}):
                raise ValueError("Reopen report missing or changed")
            result=load(path)
            if result.get("sha256")!=delivered["sha256"] or not result.get("meshes") or not result.get("faces") or result.get("without_material") or any(not v["packed"] for v in result.get("pictures",{}).values()):
                raise ValueError("Reopen did not verify this delivered file")
        return True,digest([delivered["sha256"],n])
    record=last.get(n)
    if not record:
        return False,f"Run finish_check.py --step {n} on a saved revision, then inspect and answer in {CONFIG}"
    if record["scope"]!=initial or record["tools"]!=tools_key() or record["prior"]!=digest(done):
        raise ValueError("Scope, source, earlier evidence or tools changed. Recheck this stage")
    if record["input"]!=cfg["evidence"].get(str(n),{}):
        raise ValueError("The audit settings changed")
    original=record.get("project_root")
    out=local_path(record["out"],original,root)
    stale=changed(local_files(record["files"],original,root))
    if stale:
        raise ValueError(f"Evidence or model changed: {stale[0]}")
    if record.get("errors"):
        raise ValueError(" | ".join(record["errors"][:4]))
    if n==14:
        baked=cfg.get("evidence",{}).get("15",{}).get("texture_receivers",{})
        if any(size==0 and name not in baked for name,size in record["audit"]["budget"].items()):
            raise ValueError("Each zero-triangle source needs its declared texture receiver at step 15")
    reaction=cfg["reviews"].get(str(n),{})
    from decisions import normalize,observation
    if not observation(reaction.get("observed")):
        return False,f"Review {out} and record the visible check and any limitations"
    if any(normalize(reaction["observed"])==normalize(cfg["reviews"].get(str(k),{}).get("observed",""))
           for k in done if k in last):
        return False,f"Write a distinct observation for step {n}"
    if n==22 and not str(reaction.get("shown","")).lower().startswith(("shown,","user:","shown ")):
        return False,"Show the final comparison, then write shown, no answer yet or user: their words"
    if any(seal(f"{record['out']} {name}",reaction.get("codes",{}).get(name,""))!=value for name,value in record["seals"].items()):
        return False,f"Read the current picture codes in {out}"
    return True,digest([record,reaction])


def final_states(folder,s=None,locked=None,through=23,with_chain=False):
    from workflow import LABELS
    root=Path(folder).resolve()
    config_path=root/CONFIG
    cfg=load(config_path) if config_path.exists() else {}
    current=(load(s.folder/"plan.json") if (s.folder/"plan.json").exists() else {}) if s else cfg
    wanted=current.get("requested",[])
    scope_known=isinstance(wanted,list) and bool(current.get("profile"))
    last=records(root) if not locked and cfg else {}
    result,done={},{}
    for n in EACH:
        if n>through:
            break
        applies=not scope_known or n in wanted or n>=22
        why=""
        advisories=[]
        if not applies:
            state=None
            why="Outside requested scope. "+(s.said("Task").get("asked","") if s else cfg.get("asked",""))
        elif locked:
            state,why="LOCKED",f"needs {locked}"
        elif not cfg:
            state,why="WORKING","Set the source, requested stages and exports in finish.json"
            locked=n
        else:
            try:
                initial=scope(root,cfg,s)
                okay,detail=evaluate(root,cfg,s,n,last,initial,done,advisories)
                if okay:
                    state="PASSED"
                    done[n]=detail
                else:
                    state,why="WORKING",detail
                    locked=n
            except (ValueError,OSError,KeyError,TypeError,IndexError) as e:
                state,why,locked="FAILED",str(e),n
        result[n]=dict(step=n,label=LABELS[n-1],applicable=applies,status=state,reason=why)
        if state=="PASSED" and n in last:
            from decisions import grounded_review
            note=cfg.get("reviews",{}).get(str(n),{}).get("observed","")
            if note and not grounded_review(note,cfg):
                advisories.append(f"Step {n}: wording check inconclusive. Verify the observation against the actual pictures")
        if advisories:
            result[n]["warnings"]=advisories
    return (result,done) if with_chain else result
