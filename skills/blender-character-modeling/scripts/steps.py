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
from fnmatch import fnmatchcase
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
WRITERS = {SCRIPTS}
BUNDLED = SCRIPTS.parent / "references"
PICTURES = BUNDLED / "pictures"
VERSION = 3
LETTERS, LENGTH, WORK = "CFHJKLMNPRTXY3479", 5, 12000
AXES = {"front": "x", "back": "x", "side_pos_x": "y", "side_neg_x": "y"}
ENOUGH = 0.8
REACH = 0.015
TASK = "Task"
LEFTOVERS = "Leftovers"
SHEETS = "Sheets"
RUNS = "Runs"
HEAD = "Bald head"
OUTLINE = "Outline"
OWN = TASK, SHEETS, RUNS, HEAD, OUTLINE, LEFTOVERS
LOOK = "Look "
FRAMED = "framed:"
REST = "stains, gaps and the rest"
HOW = "how"
PROGRESS = "progress.md"
FINISH = "finish.md"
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
FINISH_TEXT = """# Steps 14 to 23

End a line with `-> ` and the files the step left, such as a picture, a report or a .blend, with paths from this folder. A step the user did not ask for ends with `-> not asked: ` and what they did ask for. Steps 22 and 23 always leave a file, made after those of the steps before them.

"""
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

Write `- nothing new` under a picture that only repeats items. Under an `outline-` picture name the items whose line is missing or broken and the points you read for them. When an item is built, end its line with `-> ` and the objects that carry it, `-> texture` for one that is painted, or `-> left out: why`.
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
    known = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else {}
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
    return any(fnmatchcase(own, name) for obj in objects for own in (obj, re.sub(r"\.[LR]$", "", obj)))


def called():
    if shutil.which("blender"):
        return "blender"
    path = getattr(getattr(sys.modules.get("bpy"), "app", None), "binary_path", "")
    return Path(path).as_posix() if path else ""


def contradicts(why, views):
    return len({view for view in views if re.search(rf"\b{re.escape(view)}\b", why, re.IGNORECASE)}) > 1


def refused(why, tried, views):
    if re.match(r"user:\s*\S+\s+\S+", why, re.IGNORECASE):
        return None
    if easy := EASY.search(why):
        return f"`{easy[0]}` says that it was less work or matters little, and only the user decides that"
    if len(why.split()) < 3:
        return "the reason is too short for the user to judge"
    if tried or contradicts(why, views):
        return None
    return "nothing was corrected at this place since the first look, and the reason names no two views that contradict each other"


def finish_open(folder):
    path = Path(folder).resolve() / FINISH
    if not path.is_file():
        path.write_text(FINISH_TEXT + "".join(f"- {number}: {what}\n" for number, (what, _) in AFTER.items()), encoding="utf-8")
    made = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if found := re.match(r"[-*]\s+(\d+)\b(.*)", line):
            made[int(found[1])] = found[2].replace("→", "->").partition("->")[2].strip()
    waiting, newest = [], 0.0
    for number, (what, page) in AFTER.items():
        said, start = made.get(number, ""), f"Step {number}, {what}"
        if re.match(r"not asked:\s*\S", said, re.IGNORECASE) and number not in ALWAYS:
            continue
        names = [name.strip().strip("`") for name in said.split(",") if name.strip()]
        lost = [name for name in names if not (path.parent / name).is_file()]
        if not names or lost:
            why = f"{path} names files that do not exist: {listed(lost)}" if lost else f"read {BUNDLED / page}, do it, and write behind {number} in {path} the files it left"
            waiting.append(f"{start}: {why}" + ("" if number in ALWAYS or lost else ", or `not asked: ` and what the user did ask for"))
            continue
        times = [(path.parent / name).stat().st_mtime for name in names]
        if number not in ALWAYS:
            newest = max(newest, *times)
        elif min(times) < newest:
            waiting.append(f"{start}: its files are older than those of the steps before it. Do it again on the final file")
    return waiting


class Steps:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        path = self.folder / "study.json"
        if not path.is_file():
            raise ValueError(f"{self.folder} holds no study. Run study_sheet.py on the views first")
        self.study = json.loads(path.read_text(encoding="utf-8"))
        if self.study.get("version") != VERSION:
            raise ValueError(f"{self.folder} was written by another version of this skill. Run study_sheet.py again with a new --out. Your lines in items.md stay, only the codes are new")
        self.key = hashlib.sha256(path.read_bytes()).digest()
        self.views = (self.folder / self.study["views_file"]).resolve()
        self.items = self.views.parent / "items.md"
        self.log = self.folder / "steps.jsonl"

    def mark(self, entry):
        return hmac.new(self.key, json.dumps(entry, ensure_ascii=False, sort_keys=True).encode(), "sha256").hexdigest()[:16]

    def note(self, **entry):
        if Path(sys._getframe(1).f_code.co_filename).resolve().parent not in WRITERS:
            raise ValueError(f"Only the tools of this skill write into {self.log}. Run the tool of that step")
        entry = json.loads(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M"), **entry}, ensure_ascii=False))
        with self.log.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps({**entry, "mark": self.mark(entry)}, ensure_ascii=False) + "\n")

    def notes(self, key=None):
        found = []
        for count, line in enumerate(self.log.read_text(encoding="utf-8").splitlines() if self.log.is_file() else (), 1):
            entry = json.loads(line)
            if entry.pop("mark", None) != self.mark(entry):
                raise ValueError(f"Line {count} of {self.log} was not written by a tool of this skill. Take it out and run the tool of that step")
            if key is None or key in entry:
                found.append(entry)
        return found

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
        self.items.write_text(text[:at].rstrip("\n") + "\n" + new + "\n" + tail.lstrip("\n"), encoding="utf-8")

    def open_run(self, folder):
        self.open_list()
        said = {name: codes for name, codes in self.said(RUNS).items() if codes}
        said.setdefault(Path(folder).name, "")
        text = re.sub(rf"\n## {RUNS}\n.*?(?=\n## |\Z)", "", self.items.read_text(encoding="utf-8"), flags=re.DOTALL)
        front, mark, tail = text.partition(f"\n## {LEFTOVERS}")
        self.items.write_text(front.rstrip("\n") + "\n" + "\n".join([f"\n## {RUNS}", *(f"- {name}: {codes}".rstrip() for name, codes in said.items())]) + "\n" + mark + tail, encoding="utf-8")

    def not_opened(self, entry):
        run = Path(entry["run"]).name
        codes = re.findall(f"[{LETTERS}]{{{LENGTH}}}", self.said(RUNS).get(run, "").upper())
        return [name for name, sealed in entry["seals"].items() if all(seal(f"{run} {name}", code) != sealed for code in codes)]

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
        return {name: own for name, own in read_items(self.items).items() if name not in OWN and not name.startswith(LOOK)}

    def items_of(self, picture):
        own = self.seen().get(picture, {"items": []})["items"]
        return [name_of(text) for text, made in own if not repeats(text) and not made.lower().startswith("left out")] + [REST]

    def looks(self):
        return (self.notes("look") or [{"look": {}}])[-1]["look"]

    def open_looks(self, model, areas, file):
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
        self.note(look={name: {key: value for key, value in area.items() if key != "kept"} for name, area in areas.items()}, sha256=model, file=file)
        return dropped

    def looked(self):
        sections, views = read_items(self.items), self.names()
        found = {key: [] for key in ("unread", "bare", "open", "refused", "stays")}
        for name, area in self.looks().items():
            own = sections.get(LOOK + name, {"code": None, "items": []})
            if seal(name, own["code"]) != area["seal"]:
                found["unread"].append(area["picture"])
                continue
            lines = {name_of(text): (text.partition(":")[2].strip(), made) for text, made in own["items"]}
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
                    no = refused(why[1], tried, views)
                    found["refused" if no else "stays"].append((label, no) if no else {"name": item, "picture": name, "said": said, "why": why[1], "code": item if item in codes else None})
                elif area.get("wire") and re.match(r"good\b", said, re.IGNORECASE):
                    if len(said.split()) < 5:
                        found["refused"].append((label, "say in words what the loops do there"))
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

    def rows_read(self):
        share = {}
        for name, figure in self.study["figures"].items():
            low, high = figure["px"][1], figure["px"][3]
            reach = max(1, round(REACH * (high - low)))
            stops = [stop for entry in self.notes("rows") if entry["view"] == name for stop in entry["rows"]]
            seen = {y + d for first, last, step in stops for y in range(first, last + 1, step) for d in range(-reach, reach + 1)}
            share[name] = len(seen.intersection(range(low, high))) / (high - low)
        return share

    def curves_traced(self):
        found = {name: set() for name in self.study["figures"]}
        for entry in self.notes("curves"):
            for name, curves in entry["curves"].items() if not self.not_opened(entry) else ():
                found[name].update(curves)
        return {name: len(curves) for name, curves in found.items()}

    def by_direction(self, values):
        groups = {}
        for name, figure in self.study["figures"].items():
            groups.setdefault(AXES[figure["view"]], []).append(name)
        return [max(names, key=lambda name: (values[name], not self.study["figures"][name]["check_only"])) for names in groups.values()]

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

    def open_step(self):
        reasons = self.before_build()
        if reasons:
            return f"Next: {reasons[0]}"
        reasons = self.before_hair()
        if reasons:
            how = f"{BUNDLED / 'parts/head.md'} and {BUNDLED / 'parts/eyes-mouth-ears.md'}"
            return f"Next: {reasons[0]}\nOpen again while you type the face: {listed(self.pictures('head', 'face', 'other'), 12)}\nHow it is done, with pictures: {how}"
        reasons = self.before_parts()
        if reasons:
            return f"Next: {reasons[0]}"
        waiting, where = [], []
        for picture, own in self.seen().items():
            names = [text.partition(":")[0] for text, made in own["items"] if not made and not repeats(text)]
            waiting += names
            where += [str(self.folder / picture)] if names and picture in self.study["close_ups"] else []
        if waiting:
            how = listed([str(BUNDLED / f"parts/{page}.md") for page in PAGES])
            return f"Next, steps 8 to 10: {len(waiting)} items in {self.items} name no object yet, first {listed(waiting)}.\nOpen again before you type their numbers: {listed(where, 4)}\nHow each part is done, with pictures: {how}"
        reasons = self.left_out_badly() + self.unlaid() + self.outline_open()
        if reasons:
            return f"Next: {reasons[0]}"
        left = [text for text, made in read_items(self.items).get(LEFTOVERS, {"items": []})["items"] if not made]
        if left:
            return f"Next, step 11: settle the leftovers in {self.items}, first {listed(left)}"
        if not self.notes("look"):
            run = self.on_model("part_check", "--out", self.folder.parent / "parts-01", model="COLORED.blend")
            return f"Next, steps 12 and 13: project the colors, set every part of the colored build beside the sheet with part_check.py, then run deliver.py. Run: {run}"
        if self.passed():
            waiting = finish_open(self.items.parent)
            return f"Next: {waiting[0]}" if waiting else None
        reasons = self.before_handover()
        return f"Next: {reasons[0]}" if reasons else "Next, step 13: run deliver.py on the build you looked at. After any change to it run part_check.py on the new one first"

    def before_build(self):
        reasons = []
        _, missing = self.answers(TASK, ASKED, 1)
        if missing:
            reasons.append(f"Step 1, task: under {TASK} in {self.items} write " + ", ".join(f"behind `{key}:` {ASKED[key]}" for key in missing))
        bare, unread = self.unlisted()
        if bare:
            reasons.append(
                f"Steps 3 and 5, items: {len(bare)} of {len(self.study['close_ups'])} pictures have no entry in {self.items}. "
                f"Open each one in {self.folder}, copy the code that stands somewhere in it and write one line per item: {listed(bare, 40)}"
            )
        if unread:
            reasons.append(f"Steps 3 and 5, items: the code in {self.items} is not the one in these pictures. Open them in {self.folder} and copy it: {listed(unread, 40)}")
        if not bare and all(repeats(text) for own in self.seen().values() for text, _ in own["items"]):
            reasons.append(f"Step 3, items: {self.items} names no item at all")
        share = self.rows_read()
        for name in self.by_direction(share):
            if share[name] < ENOUGH:
                top, ground = self.study["figures"][name]["px"][1::2]
                run = self.command("measure_sheet", "--view", name, "--rows", f"{top}:{ground}:5", "--split", 0.12, "--out", self.folder.parent / f"rows-{name}")
                reasons.append(f"Step 4, rows: {name} is read over {share[name]:.0%} of its height, {ENOUGH:.0%} is needed before its numbers are typed. Run: {run}")
        count = self.curves_traced()
        untraced = [name for name in self.by_direction(count) if not count[name]]
        last = (self.notes("curves") or [None])[-1]
        if untraced and last and all(last["curves"].get(name) for name in untraced):
            reasons.append(f"Step 6, curves of the face: {self.to_open(last)}. A curve that leaves the line under it is typed again")
        elif untraced:
            curves = self.folder.parent / "face.json"
            run = self.command("trace_sheet", "--curves", curves, "--out", self.folder.parent / "face-01")
            reasons.append(
                f'Step 6, curves of the face: none is traced in {" and ".join(untraced)}. '
                f'Type them into {curves} as "Draw the curves of the face" in {BUNDLED / "outline.md"} shows. Run: {run}'
            )
        return reasons + self.before_sheets("Step 7", 7)

    def no_human_head(self):
        why = self.said(HEAD).get("none", "")
        return why if len(why.split()) > 3 else None

    def before_hair(self):
        if self.no_human_head():
            return []
        checks = self.notes("head")
        if not checks:
            return [f"Step 7, bald head: it has not stood beside the human head yet. Run on the file with the bald head: {self.on_model('head_check', '--out', self.folder.parent / 'head-01')}"]
        last = checks[-1]
        code, bare = self.answers(HEAD, LOOKS)
        if seal("head", code) != last["seal"]:
            return [f"Step 7, bald head: open {last['picture']} and copy the code that stands in it into {self.items} under {HEAD}"]
        if bare:
            return [
                f"Step 7, bald head: under {HEAD} in {self.items} say in words what differs from the human head at 20, 40 and 60 degrees, "
                f"and behind user what the user said to {last['picture']}, or `shown, no answer yet`. Still empty: {listed(bare)}"
            ]
        return []

    def before_parts(self):
        return self.before_hair() or self.before_sheets("Steps 8 to 10", 8, 9, 10)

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
                f"write a line for every pink frame with the code beside it, and behind each item `same` or what differs: {listed(found['unread'], 60)}"
            )
        if found["bare"]:
            reasons.append(f"Step 13, look: these have no line in {self.items} yet. Write what differs, or `same` for an item without a difference: {listed(found['bare'], 60)}")
        if found["refused"]:
            why = {}
            for label, no in found["refused"]:
                why.setdefault(no, []).append(label)
            reasons.append("Step 13, look: these lines do not count. " + ". ".join(f"{no[0].upper()}{no[1:]}: {listed(labels, 60)}" for no, labels in why.items()))
        if found["open"]:
            reasons.append(
                f"Step 13, look: {len(found['open'])} differences are open in {self.items}. Correct all of them in one build and run part_check.py on it. "
                "What still differs after that may end with `-> stays: ` and the reason the user will read. Without a correction a difference stays only "
                f"when two views of the sheet contradict each other, named in the reason, or when the user said so, as in `-> stays: user: their words`. Open: {listed(found['open'], 12, '; ')}"
            )
        return reasons

    def unlaid(self):
        if self.in_perspective():
            return []
        runs = self.notes("overlay")
        laid = {name for entry in runs if not self.not_opened(entry) for name in entry["overlay"]}
        made = [made for own in self.seen().values() for text, made in own["items"] if not repeats(text) and not re.match(r"texture\b|left out:", made, re.IGNORECASE)]
        names = sorted({name.strip() for one in made for name in one.split(",") if name.strip() and not carried(name.strip(), laid)})
        if not names:
            return []
        if runs and all(carried(name, runs[-1]["overlay"]) for name in names):
            return [f"Steps 7 to 10, overlay: {self.to_open(runs[-1])}. The turned sides show what no view of the sheet does"]
        never = [name for name in names if not carried(name, {name for entry in runs for name in entry["overlay"]})]
        what = f"these parts never lay under the lines of the picture: {listed(never, 40)}" if never else f"these parts lay under the lines only in pictures that nobody opened: {listed(names, 40)}"
        run = self.on_model("overlay", "--out", self.folder.parent / "look-01", model="FIGURE.blend")
        return [
            f"Steps 7 to 10, overlay: {what}. "
            f"One run covers every part in the file. Open its pictures, the turned sides too, and correct the numbers you typed. Run: {run}"
        ]

    def outline_open(self):
        if self.in_perspective():
            return []
        checks = self.notes("outline")
        if not checks:
            run = self.on_model("outline_check", "--out", self.folder.parent / "outline-01", model="FIGURE.blend")
            return [f"Step 11, outline: the whole figure has not been measured against the sheet yet. Run on the build that holds every part: {run}"]
        last = checks[-1]
        code, bare = self.answers(OUTLINE, [*last["outline"], "user"])
        if seal("outline", code) != last["seal"]:
            return [f"Step 11, outline: open {last['picture']} and copy the code that stands in it into {self.items} under {OUTLINE}"]
        if bare:
            return [
                f"Step 11, outline: under {OUTLINE} in {self.items} say in words for every view where the two lines part and which numbers you changed for it, "
                f"and behind user what the user said to {last['picture']}, or `shown, no answer yet`. Still empty: {listed(bare)}"
            ]
        return []

    def outline_tried(self):
        return len({entry["sha256"] for entry in self.notes("outline")}) > 1

    def left_out_badly(self):
        weak = [f"{name}, because {no}" for name, why in self.ended("left out").items() if (no := refused(why, True, ()))]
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

    def before_look(self, objects):
        reasons = self.before_build() + self.before_parts() + self.parts_open(objects) + self.unlaid() + self.outline_open()
        left = [text for text, made in read_items(self.items).get(LEFTOVERS, {"items": []})["items"] if not made]
        if left:
            reasons.append(f"Step 11, leftovers: settle these and end their lines in {self.items} with `-> what you did`: {listed(left, 40)}")
        return reasons

    def unanswered(self):
        return [name for name in (HEAD, OUTLINE) if "no answer yet" in self.said(name).get("user", "").lower()]

    def passed(self):
        given, look = self.notes("delivered"), self.notes("look")
        if not given or not look or given[-1]["sha256"] != look[-1]["sha256"]:
            return False
        path = Path(given[-1]["delivered"])
        return path.is_file() and fingerprint(path) == given[-1]["sha256"]

    def ended(self, start):
        found = [item for own in self.seen().values() for item in own["items"]]
        return {text.partition(":")[0]: made.partition(":")[2].strip() for text, made in found if made.lower().startswith(start)}

    def look_so_far(self):
        if not self.notes("look"):
            return "not yet"
        found, looks = self.looked(), self.looks()
        frames = sum(len(area["frames"]) for area in looks.values())
        return (
            f"{len(looks) - len(found['unread'])} of {len(looks)} pictures read, {frames} areas framed, {len(found['bare'])} lines empty, "
            f"{len(found['open']) + len(found['refused'])} differences open, {len(found['stays'])} stay with a reason"
        )

    def outline_so_far(self):
        checks = self.notes("outline")
        if not checks:
            return "not measured" if self.outline_open() else "drawn in perspective"
        shares = ", ".join(f"{name} {share:.0%}" for name, share in checks[-1]["outline"].items())
        return shares + (", answers missing in items.md" if self.outline_open() else "")

    def head_so_far(self):
        if self.no_human_head():
            return f"no human face: {self.no_human_head()}"
        return "not checked" if not self.notes("head") else "answers missing in items.md" if self.before_hair() else "checked beside the human head"

    def summary(self):
        sections = read_items(self.items)
        bare, unread = self.unlisted()
        items = [item for own in self.seen().values() for item in own["items"] if not repeats(item[0])]
        left = [made for _, made in sections.get(LEFTOVERS, {"items": []})["items"]]
        total, wanted = len(self.study["close_ups"]), len(self.study.get("sheets", {}))
        newest = (self.notes("curves") or [None])[-1]
        unseen = f", pictures of {Path(newest['run']).name} not opened" if newest and self.not_opened(newest) else ""
        lines = [
            f"Step 1   task       {'missing in items.md' if self.answers(TASK, ASKED, 1)[1] else self.said(TASK)['asked']}",
            f"Step 3   items      {total - len(bare) - len(unread)} of {total} pictures listed, {len(items)} items",
            f"Step 4   rows       {', '.join(f'{name} {share:.0%}' for name, share in self.rows_read().items())}",
            f"Step 6   curves     {', '.join(f'{name} {count}' for name, count in self.curves_traced().items())}{unseen}",
            f"Step 7   sheets     {wanted - len(self.unopened(7, 8, 9, 10))} of {wanted} opened",
            f"Step 7   bald head  {self.head_so_far()}",
            f"Step 8   parts      {sum(bool(made) for _, made in items)} of {len(items)} items built",
            f"Step 8   overlay    {'parts missing or pictures not opened' if self.unlaid() else 'every built part was laid under the picture' if self.notes('overlay') else 'not yet'}",
            f"Step 11  outline    {self.outline_so_far()}",
            f"Step 11  leftovers  {sum(not made for made in left)} open of {len(left)}",
            f"Step 13  look       {self.look_so_far()}",
        ]
        given = self.notes("delivered")
        if not given:
            return [*lines, "Step 13  delivery   not yet"]
        path = Path(given[-1]["delivered"])
        state = "is gone" if not path.is_file() else "is the file that passed" if fingerprint(path) == given[-1]["sha256"] else "changed after it passed"
        lines.append(f"Step 13  delivery   {path} {state}")
        if self.passed():
            lines.append(f"Step 14+ finish     {len(AFTER) - len(finish_open(self.items.parent))} of {len(AFTER)} closed in {self.items.parent / FINISH}")
        return lines

    def told(self, entry):
        if "study" in entry:
            return "3", f"Sheet studied, {entry['study']} pictures to open"
        if "rows" in entry:
            return "4", f"Rows of {entry['view']} read: " + ", ".join(f"{first} to {last} px, every {step}" for first, last, step in entry["rows"])
        if "curves" in entry:
            return "6", "Curves of the face traced: " + ", ".join(f"{name} {len(curves)}" for name, curves in entry["curves"].items())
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
        rows = [f"| {entry['at']} | {' | '.join(self.told(entry))} |" for entry in self.notes()]
        state = "\n".join(f"    {line}" for line in self.summary())
        text = f"# Progress\n\nThe tools write this file. It shows what was run and when, and where the character stands.\n\n{state}\n\n| Time | Step | What happened |\n| --- | --- | --- |\n" + "\n".join(rows) + "\n"
        (self.items.parent / PROGRESS).write_text(text, encoding="utf-8")

    def closing(self):
        self.write_progress()
        return f"{self.next_step()}\n{self.where()}"

    def where(self):
        return f"Study: {self.folder.as_posix()}"


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def numbered(reasons):
    return "\n".join(f"{number}. {reason}" for number, reason in enumerate(reasons, 1))


def require(folder):
    folder = Path(folder).resolve()
    if BUNDLED in folder.parents:
        return None
    steps = Steps(folder)
    reasons = steps.before_build()
    if reasons:
        raise ValueError(f"Not yet. The picture has to be read before anything is built from it.\n{numbered(reasons)}")
    return steps


def main():
    p = argparse.ArgumentParser(description="Show which steps of a character are done and what comes next. Runs with plain Python 3.")
    p.add_argument("study", type=Path, help="Directory written by study_sheet.py. With --finish the folder of the project")
    p.add_argument("--finish", action="store_true", help="An existing model without a study: keep steps 14 to 23 in finish.md of this folder")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else None)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if args.finish:
        if not args.study.is_dir():
            p.error(f"{args.study} is no folder")
        waiting = finish_open(args.study)
        print(f"{len(AFTER) - len(waiting)} of {len(AFTER)} steps closed\n" + (f"Next: {waiting[0]}" if waiting else "Every step is closed. Write the handoff") + f"\nFinish: {args.study.resolve().as_posix()}")
        return
    steps = Steps(args.study)
    print("\n".join(steps.summary()))
    reasons = steps.before_build()
    print(f"Before the first part is built:\n{numbered(reasons)}" if reasons else steps.next_step())
    steps.write_progress()
    print(steps.where())


if __name__ == "__main__":
    main()
