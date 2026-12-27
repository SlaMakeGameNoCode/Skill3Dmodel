"""Resolve evidence in the project that is actually open, after checking its original receipts."""
from pathlib import Path


def local_path(value, original, root):
    if not original or not isinstance(value,str):
        return value
    path=Path(value)
    old=Path(original)
    if not old.is_absolute() or not path.is_absolute() or not path.is_relative_to(old):
        return value
    tail=path.relative_to(old)
    if ".." in tail.parts:
        raise ValueError(f"Ambiguous project path: {path}")
    return str(root/tail)


def local_files(stamps, original, root):
    return {local_path(name,original,root):stamp for name,stamp in stamps.items()}


def local_entry(entry,root):
    old=entry.get("project_root")
    if not old or Path(old)==root:
        return entry
    result=dict(entry)
    for key in ("run","model","binding","board","head","picture","retained_from","file","delivered","page"):
        if key in result:
            result[key]=local_path(result[key],old,root)
    for key in ("files","final_views"):
        if key in result:
            result[key]=local_files(result[key],old,root)
    for area in result.get("look",{}).values():
        if "picture" in area:
            area["picture"]=local_path(area["picture"],old,root)
    return result


def view_paths(row,original,root):
    return {k:local_path(v,original,root) if k in ("image","sheet","mask") else v for k,v in row.items()}


def finish_path(root,config,name):
    return (root/local_path(name,config.get("project_root"),root)).resolve()
