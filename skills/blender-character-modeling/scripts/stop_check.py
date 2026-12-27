import hashlib
import json
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from steps import FINISH, SCRIPTS, Steps, finish_open

PLACE = re.compile(r'(?m)^Active character (Study|Finish): ((?:[A-Za-z]:)?/[^\r\n"]+)$')
BUILT = re.compile(r"bpy\.ops\.wm\.save_\w*mainfile|\.from_pydata\(|bmesh\.new\(|primitive_\w+_add")
BEGAN = re.compile(r'"timestamp":\s*"([^"]+)"')
LET_GO = (
    "Stop here only if the user asked for this stopping point or for something else, or if you need an answer that only they can give. "
    "Then name the open step in your answer and stop again."
)


def blocks(value):
    if isinstance(value,str):
        yield value
    elif isinstance(value,list):
        for row in value:
            if isinstance(row,dict) and row.get("type")=="text":
                yield row.get("text","")


def read(path):
    # A mere Study: path in an audit log is not a build. Restrict to actual tool output
    # since the last user message, and never resume a past task after a new request.
    places, built, used, began = [], False, False, 0.
    with Path(path).expanduser().open(encoding="utf-8", errors="replace") as fp:
        for line in fp:
            try:
                row=json.loads(line)
            except ValueError:
                continue
            if not isinstance(row,dict):
                continue
            content=(row.get("message") or {}).get("content",[]) if isinstance(row.get("message"),dict) else []
            if row.get("type")=="user" and any(blocks(content)) and not row.get("isMeta"):
                places,built,used=[],False,False
                if found:=BEGAN.search(line):
                    began=datetime.fromisoformat(found[1].replace("Z","+00:00")).timestamp()
            for block in content if isinstance(content,list) else ():
                if not isinstance(block,dict):
                    continue
                if block.get("type")=="tool_result":
                    for raw in blocks(block.get("content")):
                        places.extend(PLACE.findall(raw.replace("\r\n","\n")))
                elif block.get("type")=="tool_use":
                    payload=block.get("input",{})
                    command=payload.get("command","") if isinstance(payload,dict) else ""
                    built=built or bool(BUILT.search(command))
                    used=used or SCRIPTS.parent.name in command
    return places,built,used,began


class Project:
    def __init__(self, kind, folder):
        self.steps = Steps(folder) if kind == "Study" else None
        self.folder = self.steps.items.parent if self.steps else Path(folder).resolve()
        self.files = [path for path in (self.steps.log, self.steps.items) if path.is_file()] if self.steps else []
        self.files += [self.folder/name for name in (FINISH,"finish-steps.jsonl") if (self.folder/name).is_file()]
        if self.steps:
            self.files += [self.steps.folder/n for n in ("plan.json","measurements.json","observations.json") if (self.steps.folder/n).is_file()]

    def touched(self, began):
        return any(path.stat().st_mtime >= began for path in self.files)

    def state(self):
        return str(self.folder)+"".join(hashlib.sha256(path.read_bytes()).hexdigest() for path in self.files)

    def waiting(self):
        if not self.steps:
            try:
                return next(iter(finish_open(self.folder)), None)
            except (ValueError,OSError,KeyError,TypeError) as error:
                return str(error)
        try:
            return self.steps.open_step()
        except (ValueError,OSError,KeyError,TypeError) as error:
            return str(error)

    def untold(self, answer):
        page = self.steps and (self.steps.notes("delivered") or [{}])[-1].get("page")
        return page if page and Path(page).name not in answer else None


def projects(places, began):
    active={}
    for kind,folder in reversed(places):
        location=Path(folder)
        if not (location/("study.json" if kind=="Study" else FINISH)).is_file():
            continue
        root=location.parent if kind=="Study" else location
        if any((p/".character-test").is_file() for p in (location,root)):
            continue
        try:
            project=Project(kind,folder)
            if (project.folder/".character-test").is_file():
                continue
            if project.touched(began):
                # One project may appear under both names. Keep the more complete study.
                if project.folder not in active or project.steps:
                    active[project.folder]=project
        except (ValueError,KeyError,TypeError,OSError):
            continue
    return list(active.values())


def asked_of(found, built, answer):
    for project in found:
        if step := project.waiting():
            return f"The character in {project.folder} is not finished.\n{step}\nGo on with this step now. {LET_GO}", f"The character in {project.folder} is not finished. {step.splitlines()[0][:240]}"
    for project in found:
        if page := project.untold(answer):
            return f"Every step is closed, but your answer does not give the user {page}. Name that page and what it lists: what still differs from the sheet, and what was left out or not asked for.", None
    if built and not found:
        return (
            "Geometry was built or saved in this session, and no study stands behind it, so no step of the skill blender-character-modeling was checked. "
            f"For a new character begin with step 1 of {SCRIPTS.parent / 'SKILL.md'} and build from the study. For an existing model run steps.py PROJECT --finish. {LET_GO}"
        ), "A model was built without the study that the skill blender-character-modeling asks for, so none of its steps was checked."
    return None, None


def main():
    given = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    page = given.get("transcript_path")
    if given.get("background_tasks") or not page or not Path(page).expanduser().is_file():
        return
    places, built, used, began = read(page)
    if "--every-session" in sys.argv and not used:
        built = False
    found = projects(places, began)
    if places and not found:
        return
    memory = Path(tempfile.gettempdir()) / f"blender-character-{re.sub(r'[^0-9A-Za-z-]', '', given['session_id'])}.json"
    before = json.loads(memory.read_text(encoding="utf-8")) if memory.is_file() else {}
    state = "".join(project.state() for project in found) or "nothing"
    order, notice = asked_of(found, built, given.get("last_assistant_message") or "")
    if state != before.get("state"):
        memory.write_text(json.dumps({"state": state}), encoding="utf-8")
        if order:
            print(json.dumps({"decision": "block", "reason": order}))
    elif notice and not before.get("told"):
        memory.write_text(json.dumps({"state": state, "told": True}), encoding="utf-8")
        print(json.dumps({"systemMessage": notice}))


if __name__ == "__main__":
    main()
