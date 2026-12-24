import hashlib
import json
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from steps import FINISH, SCRIPTS, Steps, finish_open

PLACE = re.compile(r'(Study|Finish): ((?:[A-Za-z]:)?/[^"\\\n]+)')
CALL = re.compile(r'"(?:tool_use|function_call|custom_tool_call|local_shell_call)"')
BUILT = re.compile(r"bpy\.ops\.wm\.save_\w*mainfile|\.from_pydata\(|bmesh\.new\(|primitive_\w+_add")
BEGAN = re.compile(r'"timestamp":\s*"([^"]+)"')
LET_GO = (
    "Stop here only if the user asked for this stopping point or for something else, or if you need an answer that only they can give. "
    "Then name the open step in your answer and stop again."
)


def read(path):
    places, built, used, began = {}, False, False, None
    with Path(path).expanduser().open(encoding="utf-8", errors="replace") as fp:
        for line in fp:
            if began is None and (found := BEGAN.search(line)):
                began = datetime.fromisoformat(found[1].replace("Z", "+00:00")).timestamp()
            for place in PLACE.findall(line):
                places.pop(place, None)
                places[place] = True
            if CALL.search(line):
                built, used = built or bool(BUILT.search(line)), used or SCRIPTS.parent.name in line
    return list(places), built, used, began or 0.0


class Project:
    def __init__(self, kind, folder):
        self.steps = Steps(folder) if kind == "Study" else None
        self.folder = self.steps.items.parent if self.steps else Path(folder).resolve()
        self.files = [path for path in (self.steps.log, self.steps.items) if path.is_file()] if self.steps else []
        self.files += [self.folder / FINISH] if (self.folder / FINISH).is_file() else []

    def touched(self, began):
        return any(path.stat().st_mtime >= began for path in self.files)

    def state(self):
        return "".join(hashlib.sha256(path.read_bytes()).hexdigest() for path in self.files)

    def waiting(self):
        if not self.steps:
            return next(iter(finish_open(self.folder)), None)
        try:
            return self.steps.open_step()
        except ValueError as error:
            return str(error)

    def untold(self, answer):
        page = self.steps and (self.steps.notes("delivered") or [{}])[-1].get("page")
        return page if page and Path(page).name not in answer else None


def projects(places, began):
    found = {}
    for kind, folder in places:
        if (Path(folder) / "study.json" if kind == "Study" else Path(folder) / FINISH).is_file():
            try:
                project = Project(kind, folder)
            except ValueError:
                continue
            if project.touched(began) and (project.steps or project.folder not in found):
                found[project.folder] = project
    return list(found.values())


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
