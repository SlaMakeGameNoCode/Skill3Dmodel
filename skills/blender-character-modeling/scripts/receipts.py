"""Independent sequential evidence for each append. A reworded, re-stamped or truncated line disagrees with the saved receipt."""
from pathlib import Path
from contract import digest, create, load


def directory(log):
    return log.parent/("."+log.stem+"-receipts")


def seal_record(log, entry, number):
    target=directory(log)
    target.mkdir(exist_ok=True)
    if target.is_symlink():
        raise ValueError("Receipt directory must be local to the study")
    path=target/f"{number:06d}.json"
    proof={"sequence":number,"digest":digest(entry)}
    if "look" in entry:
        proof["frames"]={name:area["frames"] for name,area in entry["look"].items()}
    if path.exists():
        if load(path)!=proof:
            raise ValueError(f"Conflicting evidence at {path}. Preserve both runs and regenerate from the last intact version")
    else:
        create(path,proof)


def check_records(log,records,required=False):
    target=directory(log)
    if not required and not target.exists():
        return
    paths=sorted(target.glob("*.json"))
    if len(paths)!=len(records):
        raise ValueError(f"Missing log line or receipt in {log}, restore the original evidence")
    for number,(path,entry) in enumerate(zip(paths,records),1):
        proof=load(path)
        if (path.name!=f"{number:06d}.json" or proof.get("sequence")!=number or
                proof.get("digest")!=digest(entry) or ("look" in entry and
                proof.get("frames")!={name:area["frames"] for name,area in entry["look"].items()})):
            raise ValueError(f"Line {number} of {log} disagrees with the original evidence. Run the check again on a fresh copy")
