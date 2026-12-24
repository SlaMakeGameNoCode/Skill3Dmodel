import argparse
import hashlib
import json
import re
import shlex
import shutil
import sys
from fnmatch import fnmatchcase
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
BUNDLED = SCRIPTS.parent / "references"
PICTURES = BUNDLED / "pictures"
AXES = {"front": "x", "back": "x", "side_pos_x": "y", "side_neg_x": "y"}
ENOUGH = 0.8
REACH = 0.015
LEFTOVERS = "Leftovers"
SHEETS = "Sheets"
HEAD = "Bald head"
OUTLINE = "Outline"
LOOK = "Look "
REST = "the rest"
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

End a line with `-> ` and the files the step left, such as a picture, a report or a .blend, with paths from this folder. A step the user did not ask for ends with `-> not asked: ` and what they did ask for. Steps 22 and 23 always leave a file.

"""
LOOKS = "20", "40", "60", "user"
PAGES = "hair", "body", "hands-feet", "clothes"
HEAD_LINES = f"\n## {HEAD}\nnumber:\n" + "".join(f"- {name}:\n" for name in LOOKS)
TEMPLATE = """# Items

Open every picture named below. Write the number printed above it, then one line for each item you see in it:

    - name: attached to, covered by, what lies under it, observed or inferred

Write `- nothing new` under a picture that only repeats items. When an item is built, end its line with `-> ` and the objects that carry it, `-> texture` for one that is painted, or `-> left out: why`.
"""


def printed_number(picture, sheets):
    return int(hashlib.sha256("\n".join([picture, *sheets]).encode()).hexdigest(), 16) % 900 + 100


def seal(picture, number):
    return hashlib.sha256(f"{picture} {number}".encode()).hexdigest()[:16]


def sheets(*numbers, must=False):
    index = PICTURES / "index.json"
    known = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else {}
    return {name: own for name, own in known.items() if {*numbers} & {*own["steps"]} and (own.get("must") or not must) and (PICTURES / name).is_file()}


def read_items(path):
    sections, own = {}, None
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else ():
        if line.startswith("## "):
            own = sections.setdefault(line[3:].strip(), {"number": None, "items": []})
        elif own is not None and (found := re.match(r"number:\s*(\d+)", line, re.IGNORECASE)):
            own["number"] = found[1]
        elif own is not None and re.match(r"[-*]\s+\S", line):
            text, _, made = line[1:].replace("→", "->").partition("->")
            own["items"].append((text.strip(), made.strip()))
    return sections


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


def finish_open(folder):
    path = Path(folder).resolve() / FINISH
    if not path.is_file():
        path.write_text(FINISH_TEXT + "".join(f"- {number}: {what}\n" for number, (what, _) in AFTER.items()), encoding="utf-8")
    made = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if found := re.match(r"[-*]\s+(\d+)\b(.*)", line):
            made[int(found[1])] = found[2].replace("→", "->").partition("->")[2].strip()
    waiting = []
    for number, (what, page) in AFTER.items():
        said, start = made.get(number, ""), f"Step {number}, {what}"
        if re.match(r"not asked:\s*\S", said, re.IGNORECASE) and number not in ALWAYS:
            continue
        names = [name.strip().strip("`") for name in said.split(",") if name.strip()]
        lost = [name for name in names if not (path.parent / name).is_file()]
        if not names or lost:
            why = f"{path} names files that do not exist: {listed(lost)}" if lost else f"read {BUNDLED / page}, do it, and write behind {number} in {path} the files it left"
            waiting.append(f"{start}: {why}" + ("" if number in ALWAYS or lost else ", or `not asked: ` and what the user did ask for"))
    return waiting


class Steps:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        path = self.folder / "study.json"
        if not path.is_file():
            raise ValueError(f"{self.folder} holds no study. Run study_sheet.py on the views first")
        self.study = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(self.study["close_ups"], dict):
            raise ValueError(f"{self.folder} was written by an older version of this skill. Run study_sheet.py again")
        self.items = (self.folder / self.study["views_file"]).resolve().parent / "items.md"
        self.log = self.folder / "steps.jsonl"

    def note(self, **entry):
        with self.log.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def notes(self, key):
        lines = self.log.read_text(encoding="utf-8").splitlines() if self.log.is_file() else []
        return [entry for entry in map(json.loads, lines) if key in entry]

    def open_list(self):
        text = self.items.read_text(encoding="utf-8") if self.items.is_file() else TEMPLATE
        known = read_items(self.items)
        at = min((text.find(f"\n## {name}") for name in (SHEETS, HEAD, OUTLINE, LEFTOVERS) if f"\n## {name}" in text), default=len(text))
        new = "".join(f"\n## {picture}\nnumber:\n" for picture in self.study["close_ups"] if picture not in known)
        wanted = sheets(7, 8, 9, 10, must=True)
        if wanted and SHEETS not in known:
            new += f"\n## {SHEETS}\n" + "".join(f"- {name}:\n" for name in wanted)
        if new or LEFTOVERS not in known:
            tail = text[at:] if LEFTOVERS in known else text[at:].rstrip("\n") + f"\n\n## {LEFTOVERS}\n"
            self.items.write_text(text[:at].rstrip("\n") + "\n" + new + "\n" + tail.lstrip("\n"), encoding="utf-8")

    def open_answers(self, name, lines):
        self.open_list()
        text = self.items.read_text(encoding="utf-8")
        own = re.search(rf"\n## {name}\n.*?(?=\n## |\Z)", text, flags=re.DOTALL)
        if own:
            text = text[: own.start()] + re.sub(r"(?im)^number:.*$", "number:", own[0]) + text[own.end() :]
        else:
            front, mark, tail = text.partition(f"\n## {LEFTOVERS}")
            text = front.rstrip("\n") + "\n" + lines + mark + tail
        self.items.write_text(text, encoding="utf-8")
        return bool(own)

    def open_head(self):
        return self.open_answers(HEAD, HEAD_LINES)

    def open_outline(self, views):
        return self.open_answers(OUTLINE, f"\n## {OUTLINE}\nnumber:\n" + "".join(f"- {name}:\n" for name in (*views, "user")))

    def answers(self, name, keys):
        own = read_items(self.items).get(name, {"number": None, "items": []})
        said = {key.strip(): text.strip() or made for key, _, text, made in ((*text.partition(":"), made) for text, made in own["items"])}
        return own["number"], [key for key in keys if not said.get(key)]

    def seen(self):
        return {name: own for name, own in read_items(self.items).items() if name not in (SHEETS, HEAD, OUTLINE, LEFTOVERS) and not name.startswith(LOOK)}

    def items_of(self, picture):
        own = self.seen().get(picture, {"items": []})["items"]
        return [text.partition(":")[0].strip() for text, made in own if not repeats(text) and not made.lower().startswith("left out")] + [REST]

    def looks(self):
        return (self.notes("look") or [{"look": {}}])[-1]["look"]

    def open_looks(self, model, areas):
        text = self.items.read_text(encoding="utf-8")
        shape = rf"\n## {LOOK}(.+)\n((?s:.*?))(?=\n## |\Z)"
        before = {name.strip(): lines.splitlines() for name, lines in re.findall(shape, text)}
        text = re.sub(shape, "", text).rstrip("\n") + "\n"
        fresh, log = [], {}
        for name, area in areas.items():
            number = str(printed_number(name, [area["from"]]))
            lines = [line for line in before.get(name, []) if line.strip()]
            given = [line for line in lines if re.match(r"number:", line, re.IGNORECASE)]
            read = any(re.match(rf"number:\s*{number}\b", line, re.IGNORECASE) for line in given)
            kept = [line for line in lines if line not in given]
            known = {line[1:].partition(":")[0].strip() for line in kept}
            fresh += [] if read else [name]
            text += "\n".join([f"\n## {LOOK}{name}", f"number: {number}" if read else "number:", *kept, *(f"- {item}:" for item in area["items"] if item not in known)]) + "\n"
            log[name] = {**area, "seal": seal(name, number)}
        self.items.write_text(text, encoding="utf-8")
        self.note(look=log, sha256=model)
        return fresh

    def looked(self):
        sections = read_items(self.items)
        unread, bare, differing, staying = [], [], [], []
        for name, area in self.looks().items():
            own = sections.get(LOOK + name, {"number": None, "items": []})
            if seal(name, own["number"]) != area["seal"]:
                unread.append(area["picture"])
            named = [(*(part.strip() for part in text.partition(":")[::2]), made) for text, made in own["items"]]
            named += [(item, "", "") for item in area["items"] if item not in {name for name, *_ in named}]
            for item, said, made in named:
                why = re.match(r"stays:\s*(\S+(?:\s+\S+){2,})", made, re.IGNORECASE)
                if not said:
                    bare.append(f"{item} in {name}")
                elif why:
                    staying.append(f"{item}: {said}, because {why[1]}")
                elif said.lower().rstrip(".") != "same":
                    differing.append(f"{item} in {name}: {said}")
        return unread, bare, differing, staying

    def unlisted(self):
        sections, bare, unread = read_items(self.items), [], []
        for picture, sealed in self.study["close_ups"].items():
            own = sections.get(picture, {"number": None, "items": []})
            if not own["items"]:
                bare.append(picture)
            elif seal(picture, own["number"]) != sealed:
                unread.append(picture)
        return bare, unread

    def unopened(self, *numbers):
        said = dict(text.partition(":")[::2] for text, _ in read_items(self.items).get(SHEETS, {"items": []})["items"])
        return [name for name, own in sheets(*numbers, must=True).items() if seal(name, said.get(name, "").strip()) != own["seal"]]

    def before_sheets(self, label, *numbers):
        names = self.unopened(*numbers)
        return [
            f"{label}, sheets: open these pictures of how it is done in {PICTURES} and copy the number at the top right of each "
            f"into {self.items} under {SHEETS}, one line each, as in `- {names[0]}: 123`: {listed(names, 40)}. {BUNDLED / 'pictures.md'} names the page that explains each"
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
            for name, curves in entry["curves"].items():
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

    def next_step(self):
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
        reasons = self.unlaid() + self.outline_open()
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
            return f"Next: {waiting[0]}" if waiting else "Every step is closed. Write the handoff, with what stays different and what was not asked for"
        reasons = self.before_handover()
        return f"Next: {reasons[0]}" if reasons else "Next, step 13: run deliver.py on the build you looked at. After any change to it run part_check.py on the new one first"

    def before_build(self):
        reasons = []
        bare, unread = self.unlisted()
        if bare:
            reasons.append(
                f"Step 3, items: {len(bare)} of {len(self.study['close_ups'])} close-ups have no entry in {self.items}. "
                f"Open each one in {self.folder}, write the number printed above it and one line per item: {listed(bare, 40)}"
            )
        if unread:
            reasons.append(f"Step 3, items: open these again and copy the number printed above the picture into {self.items}: {listed(unread, 40)}")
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
        if untraced:
            curves = self.folder.parent / "face.json"
            run = self.command("trace_sheet", "--curves", curves, "--out", self.folder.parent / "face-01")
            reasons.append(
                f'Step 6, curves of the face: none is traced in {" and ".join(untraced)}. '
                f'Type them into {curves} as "Draw the curves of the face" in {BUNDLED / "outline.md"} shows. Run: {run}'
            )
        return reasons + self.before_sheets("Step 7", 7)

    def before_hair(self):
        checks = self.notes("head")
        if not checks:
            return [f"Step 7, bald head: it has not stood beside the human head yet. Run on the file with the bald head: {self.on_model('head_check', '--out', self.folder.parent / 'head-01')}"]
        last = checks[-1]
        number, bare = self.answers(HEAD, LOOKS)
        if number != str(last["number"]):
            return [f"Step 7, bald head: open {last['picture']} and copy the number printed above it into {self.items} under {HEAD}"]
        if bare:
            return [
                f"Step 7, bald head: under {HEAD} in {self.items} say what differs from the human head at 20, 40 and 60 degrees, "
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
        unread, bare, differing, _ = self.looked()
        reasons = []
        if unread:
            reasons.append(f"Step 13, look: open these pictures and copy the number printed above each into {self.items}, under its own heading `## {LOOK}<picture>`: {listed(unread, 40)}")
        if bare:
            reasons.append(f"Step 13, look: compare these with the sheet and write behind each in {self.items} `same`, or what differs: {listed(bare, 60)}")
        if differing:
            reasons.append(
                f"Step 13, look: {len(differing)} differences are open in {self.items}. Correct the model and run part_check.py on the new build, "
                f"or end the line with `-> stays: ` and the reason the user will read. A part without a difference has the one word `same`. Open: {listed(differing, 12, '; ')}"
            )
        return reasons

    def unlaid(self):
        if all(figure.get("perspective") for figure in self.study["figures"].values()):
            return []
        laid = {name for entry in self.notes("overlay") for name in entry["overlay"]}
        made = [made for own in self.seen().values() for text, made in own["items"] if not repeats(text) and not re.match(r"texture\b|left out:", made, re.IGNORECASE)]
        names = sorted({name.strip() for one in made for name in one.split(",") if name.strip() and not carried(name.strip(), laid)})
        if not names:
            return []
        run = self.on_model("overlay", "--out", self.folder.parent / "look-01", model="FIGURE.blend")
        return [
            f"Steps 7 to 10, overlay: these parts never lay under the lines of the picture: {listed(names, 40)}. "
            f"One run covers every part in the file. Open its pictures, the turned sides too, and correct the numbers you typed. Run: {run}"
        ]

    def outline_open(self):
        if all(figure.get("perspective") for figure in self.study["figures"].values()):
            return []
        checks = self.notes("outline")
        if not checks:
            run = self.on_model("outline_check", "--out", self.folder.parent / "outline-01", model="FIGURE.blend")
            return [f"Step 11, outline: the whole figure has not been measured against the sheet yet. Run on the build that holds every part: {run}"]
        last = checks[-1]
        number, bare = self.answers(OUTLINE, [*last["outline"], "user"])
        if number != str(last["number"]):
            return [f"Step 11, outline: open {last['picture']} and copy the number printed above it into {self.items} under {OUTLINE}"]
        if bare:
            return [
                f"Step 11, outline: under {OUTLINE} in {self.items} say for every view where the two lines part and which numbers you changed for it, "
                f"and behind user what the user said to {last['picture']}, or `shown, no answer yet`. Still empty: {listed(bare)}"
            ]
        return []

    def parts_open(self, objects):
        reasons, waiting, astray = [], [], []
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
        reasons, sections = self.before_build() + self.parts_open(objects) + self.unlaid() + self.outline_open(), read_items(self.items)
        left = [text for text, made in sections.get(LEFTOVERS, {"items": []})["items"] if not made]
        if left:
            reasons.append(f"Step 11, leftovers: settle these and end their lines in {self.items} with `-> what you did`: {listed(left, 40)}")
        return reasons

    def unanswered(self):
        sections = read_items(self.items)
        said = {name: text.partition(":")[2].strip() or made for name in (HEAD, OUTLINE) for text, made in sections.get(name, {"items": []})["items"] if text.partition(":")[0].strip() == "user"}
        return [name for name, text in said.items() if "no answer yet" in text.lower()]

    def passed(self):
        given, look = self.notes("delivered"), self.notes("look")
        if not given or not look or given[-1]["sha256"] != look[-1]["sha256"]:
            return False
        path = Path(given[-1]["delivered"])
        return path.is_file() and fingerprint(path) == given[-1]["sha256"]

    def set_aside(self):
        found = [item for own in self.seen().values() for item in own["items"]]
        return {text.partition(":")[0]: made.partition(":")[2].strip() for text, made in found if made.lower().startswith("left out")}

    def look_so_far(self):
        if not self.notes("look"):
            return "not yet"
        unread, bare, differing, staying = self.looked()
        total = len(self.looks())
        return f"{total - len(unread)} of {total} pictures read, {len(bare)} lines empty, {len(differing)} differences open, {len(staying)} stay with a reason"

    def outline_so_far(self):
        checks = self.notes("outline")
        if not checks:
            return "not measured" if self.outline_open() else "drawn in perspective"
        shares = ", ".join(f"{name} {share:.0%}" for name, share in checks[-1]["outline"].items())
        return shares + (", answers missing in items.md" if self.outline_open() else "")

    def summary(self):
        sections = read_items(self.items)
        bare, unread = self.unlisted()
        items = [item for own in self.seen().values() for item in own["items"] if not repeats(item[0])]
        left = [made for _, made in sections.get(LEFTOVERS, {"items": []})["items"]]
        total = len(self.study["close_ups"])
        wanted = len(sheets(7, 8, 9, 10, must=True))
        lines = [
            f"Step 3   items      {total - len(bare) - len(unread)} of {total} close-ups listed, {len(items)} items",
            f"Step 4   rows       {', '.join(f'{name} {share:.0%}' for name, share in self.rows_read().items())}",
            f"Step 6   curves     {', '.join(f'{name} {count}' for name, count in self.curves_traced().items())}",
            f"Step 7   sheets     {wanted - len(self.unopened(7, 8, 9, 10))} of {wanted} opened",
            f"Step 7   bald head  {'not checked' if not self.notes('head') else 'answers missing in items.md' if self.before_hair() else 'checked beside the human head'}",
            f"Step 8   parts      {sum(bool(made) for _, made in items)} of {len(items)} items built",
            f"Step 8   overlay    {'parts missing' if self.unlaid() else 'every built part was laid under the picture' if self.notes('overlay') else 'not yet'}",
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
        print(f"{len(AFTER) - len(waiting)} of {len(AFTER)} steps closed\n" + (f"Next: {waiting[0]}" if waiting else "Every step is closed. Write the handoff"))
        return
    steps = Steps(args.study)
    print("\n".join(steps.summary()))
    reasons = steps.before_build()
    print(f"Before the first part is built:\n{numbered(reasons)}" if reasons else steps.next_step())


if __name__ == "__main__":
    main()
