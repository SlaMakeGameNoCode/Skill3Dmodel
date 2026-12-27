import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(os.environ.get("SKILL_DIR", ROOT / "skills" / "blender-character-modeling")).resolve() / "scripts"
sys.path.insert(0, str(SCRIPTS))
import steps
if steps.VERSION!=3:
    raise SystemExit('Select a v3 installation in SKILL_DIR')

CODES = {"01-head-front.png": "K7PTX", "02-body-front+left.png": "C3RNH"}
FIGURES = {
    "front": {"view": "front", "check_only": False, "px": [10, 100, 90, 300]},
    "left": {"view": "side_pos_x", "check_only": False, "px": [110, 100, 150, 300]},
    "back": {"view": "back", "check_only": True, "px": [210, 100, 290, 300]},
}
TASK = "## Task\n- asked: make her from this sheet\n- output: a .blend\n- keep: nothing\n\n"
WHY = "a round tube takes no point there"
SHOWN = {"front.png": "HHHKK", "turned.png": "KKKHH"}
OPENED = f"## Runs\n- face-01: {' '.join(SHOWN.values())}\n- look-01: {' '.join(SHOWN.values())}\n\n"


def written(first="K7PTX", second="C3RNH", items=("- Hat: on the head", "- Shoe: on the foot"), left=(), task=TASK, runs=OPENED):
    head = f"## 01-head-front.png\ncode: {first}\n{items[0]}\n\n## 02-body-front+left.png\ncode: {second}\n"
    return "# Items\n\n    - name: example\n\n" + task + head + "\n".join(items[1:]) + "\n\n" + runs + "## Leftovers\n" + "\n".join(left) + "\n"


class Gate(unittest.TestCase):
    def setUp(self):
        place = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(place.cleanup)
        self.addCleanup(setattr, steps, "WRITERS", steps.WRITERS)
        steps.WRITERS = {SCRIPTS, Path(__file__).resolve().parent}
        self.root = Path(place.name).resolve()
        self.study = self.root / "study"
        self.study.mkdir()
        self.store()
        self.steps = steps.Steps(self.study)

    def store(self, sheets=None, **changed):
        study = {
            "version": steps.VERSION, "views_file": "../views.json", "figures": FIGURES,
            "close_ups": {name: steps.seal(name, code) for name, code in CODES.items()}, "sheets": sheets or {},
        }
        (self.study / "study.json").write_text(json.dumps({**study, **changed}), encoding="utf-8")

    def text(self):
        return self.steps.items.read_text(encoding="utf-8")

    def put(self, text):
        self.steps.items.write_text(text, encoding="utf-8")

    def swap(self, *pairs):
        text = self.text()
        for old, new in pairs:
            self.assertIn(old, text)
            text = text.replace(old, new, 1)
        self.put(text)

    def ran(self, name, **note):
        self.steps.note(**note, run=str(self.root / name), seals={picture: steps.seal(f"{name} {picture}", code) for picture, code in SHOWN.items()})

    def trace(self, name="face-01", **curves):
        self.ran(name, curves=curves or {"front": ["Jaw", "Eye"], "left": ["Profile"], "back": []})

    def lay(self, *names, run="look-01"):
        self.ran(run, overlay=list(names))

    def read(self):
        self.put(written())
        self.steps.note(rows=[[100, 300, 5]], view="front")
        self.steps.note(rows=[[100, 300, 5]], view="left")
        self.trace()

    def head(self, code="PXTRH", answer=True):
        self.steps.note(head="head.npz", picture="head-01/head.png", seal=steps.seal("head", code), explained=None)
        again = self.steps.open_head()
        if answer:
            self.swap(("## Bald head\ncode:", f"## Bald head\ncode: {code}"), *((f"- {name}:", f"- {name}: rounder at the cheek") for name in ("20", "40", "60", "user")))
        return again

    def measure(self, code="LMNPR", model="one", **overlap):
        self.steps.note(outline=overlap or {"front": 0.9, "left": 0.92}, picture="/outline/lines.png", seal=steps.seal("outline", code), sha256=model)
        return self.steps.open_outline(list(overlap or ("front", "left")))

    def say(self, code="LMNPR", front="hem too wide, SKIRT narrowed", left="runs along the sheet", user="shown, no answer yet"):
        head, mark, rest = self.text().partition(f"## {steps.OUTLINE}\n")
        _, last, tail = rest.partition(f"## {steps.LEFTOVERS}")
        self.put(f"{head}{mark}code: {code}\n- front: {front}\n- left: {left}\n- user: {user}\n\n{last}{tail}")

    def test_every_step_is_asked_for(self):
        found = "\n".join(self.steps.before_build())
        for words in ("Step 1, task", "2 of 2 pictures", "front is read over 0%", "left is read over 0%", "none is traced in front and left"):
            self.assertIn(words, found)
        self.assertNotIn("back is read", found)
        with self.assertRaisesRegex(ValueError, "Not yet"):
            steps.require(self.study)
        self.read()
        self.assertEqual(self.steps.before_build(), [])
        steps.require(self.study)

    def test_the_task_stands_in_the_words_of_the_user(self):
        self.read()
        self.put(written(task=TASK.replace("a .blend", "")))
        found, = self.steps.before_build()
        self.assertIn("behind `output:`", found)
        self.assertNotIn("behind `asked:`", found)
        self.put(written(task=""))
        self.assertIn("behind `asked:`", self.steps.before_build()[0])
        self.steps.open_list()
        self.assertLess(self.text().index("## Task"), self.text().index("## 01-head"))
        self.assertEqual(self.text().count("## Task"), 1)
        self.steps.open_list()
        self.assertEqual(self.text().count("## Task"), 1)

    def test_the_hidden_code_proves_the_picture_was_opened(self):
        self.read()
        for wrong in (written(second="C3RNF"), written(second="")):
            self.put(wrong)
            found = self.steps.before_build()
            self.assertEqual(len(found), 1)
            self.assertIn("02-body-front+left.png", found[0])
            self.assertNotIn("01-head-front.png", found[0])
        self.put(written(second="`c3rnh`"))
        self.assertEqual(self.steps.before_build(), [])

    def test_a_code_cannot_be_worked_out(self):
        codes = {steps.fresh_code() for _ in range(200)}
        self.assertGreater(len(codes), 190)
        self.assertTrue(all(steps.is_code(code) for code in codes))
        self.assertFalse(any(steps.is_code(word) for word in ("Plate", "PLATE", "Hat", "TRUNK", "K7PT", "K7PTXX")))
        self.assertNotEqual(steps.seal("a.png", "K7PTX"), steps.seal("b.png", "K7PTX"))
        kept = json.loads((self.study / "study.json").read_text(encoding="utf-8"))
        self.assertFalse(any(code in json.dumps(kept) for code in CODES.values()))
        self.assertGreater(len(steps.LETTERS) ** steps.LENGTH * steps.WORK, 1e10)

    def test_a_list_without_items_does_not_count(self):
        self.read()
        self.put(written(items=("- nothing new", "- nothing new")))
        self.assertIn("names no item", self.steps.before_build()[0])
        self.put(written(items=("- Hat: on the head", "")))
        self.assertIn("1 of 2 pictures", self.steps.before_build()[0])

    def test_rows_have_to_cover_the_figure(self):
        self.read()
        self.steps.log.write_text("", encoding="utf-8")
        self.steps.note(rows=[[100, 240, 5]], view="front")
        self.steps.note(rows=[[100, 300, 50]], view="left")
        self.trace(front=["Jaw"], left=["Profile"])
        share = self.steps.rows_read()
        self.assertAlmostEqual(share["front"], 0.72, 2)
        self.assertLess(share["left"], 0.2)
        self.assertEqual(len(self.steps.before_build()), 2)
        self.steps.note(rows=[[236, 280, 4]], view="front")
        self.steps.note(rows=[[100, 300, 5]], view="left")
        self.assertEqual(self.steps.before_build(), [])

    def test_a_view_of_the_same_direction_is_enough(self):
        self.read()
        self.steps.log.write_text("", encoding="utf-8")
        self.steps.note(rows=[[100, 300, 5]], view="back")
        self.steps.note(rows=[[100, 300, 5]], view="left")
        self.trace(back=["Nape"], left=["Profile"])
        self.assertEqual(self.steps.before_build(), [])

    def test_a_line_written_by_hand_does_not_count(self):
        self.read()
        whole = self.steps.log.read_text(encoding="utf-8")
        for line in ({"overlay": ["Hat", "Shoe"]}, {"overlay": ["Hat", "Shoe"], "mark": "0123456789abcdef"}):
            self.steps.log.write_text(whole + json.dumps(line) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Line 4 of .* was not written by a tool"):
                self.steps.before_build()
        self.steps.log.write_text(whole.replace("[100, 300, 5]", "[100, 300, 9]", 1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Line 1 of"):
            self.steps.rows_read()
        self.steps.log.write_text(whole, encoding="utf-8")
        self.assertEqual(self.steps.before_build(), [])

    def test_only_the_tools_write_the_log(self):
        self.read()
        whole = self.steps.log.read_bytes()
        steps.WRITERS = {SCRIPTS}
        with self.assertRaisesRegex(ValueError, "Only the tools of this skill write"):
            self.steps.note(overlay=["Hat", "Shoe"], run="look-01", seals={})
        self.assertEqual(self.steps.log.read_bytes(), whole)

    def test_a_run_counts_once_its_pictures_were_opened(self):
        self.read()
        self.put(written(items=("- Hat: on the head -> Hat", "- Shoe: on the foot -> Shoe"), runs=""))
        found, = self.steps.before_build()
        self.assertIn("Step 6, curves of the face: open these pictures", found)
        self.assertIn("behind `- face-01:` under Runs", found)
        self.assertIn("pictures of face-01 not opened", "\n".join(self.steps.summary()))
        self.steps.open_run("face-01")
        self.assertIn("\n## Runs\n- face-01:\n", self.text())
        self.assertLess(self.text().index("## Runs"), self.text().index("## Leftovers"))
        self.swap(("- face-01:", "- face-01: HHHKK, KKKFF"))
        self.assertIn("turned.png", self.steps.before_build()[0])
        self.assertNotIn("front.png", self.steps.before_build()[0].rpartition("items.md: ")[2])
        self.swap(("KKKFF", "`kkkhh`"))
        self.assertEqual(self.steps.before_build(), [])
        self.lay("Hat", "Shoe.L", run="look-07")
        self.steps.open_run("look-07")
        self.assertIn("- face-01: HHHKK, `kkkhh`\n- look-07:\n", self.text())
        self.assertIn("behind `- look-07:`", self.steps.unlaid()[0])
        self.lay("Hat", run="look-08")
        self.steps.open_run("look-08")
        self.assertNotIn("look-07", self.text())
        self.assertIn("only in pictures that nobody opened: Hat, Shoe. One run", self.steps.unlaid()[0])
        self.swap(("- look-08:", "- look-08: KKKHH HHHKK\n- look-07: KKKHH HHHKK"))
        self.assertEqual(self.steps.unlaid(), [])

    def test_what_is_left_out_needs_a_reason_that_counts(self):
        self.read()
        for why, counts in (("hidden by the coat on every side", True), ("too small to matter here", False), ("tiny", False), ("user: no socks please", True), ("bỏ qua vì không cần", False)):
            self.put(written(items=("- Hat: on the head -> Hat", f"- Sock: in the shoe -> left out: {why}")))
            found = self.steps.parts_open(["Hat"])
            self.assertEqual(found == [], counts, why)
            self.assertTrue(counts or "Sock, because" in found[0])

    def test_every_item_needs_its_object(self):
        self.read()
        self.head()
        self.assertIn("Hat, Shoe", self.steps.before_look(["Hat", "Shoe.L"])[0])
        items = ("- Hat: on the head -> Hat, Hat band", "- Shoe: on the foot → Shoe", "- Lace: on the shoe -> Lace.*", "- Print: on the hat -> texture", "- Sock: in the shoe -> left out: hidden by the shoe", "- nothing new")
        self.put(written(items=items, left=("- Hat, back, 2 px low",)))
        self.head()
        astray, unlaid, outline, left = self.steps.before_look(["Hat", "Shoe.L", "Shoe.R", "Lace.001"])
        self.assertIn("never lay under the lines of the picture: Hat, Hat band, Lace.*, Shoe.", unlaid)
        self.lay("Hat", "Hat band", "Shoe.L", "Shoe.R", "Lace.001")
        self.assertIn("Step 11, outline", outline)
        self.assertIn("Hat band (Hat)", astray)
        self.assertNotIn("Shoe", astray)
        self.assertIn("Hat, back, 2 px low", left)
        self.assertEqual(self.steps.ended("left out"), {"Sock": "hidden by the shoe"})
        self.assertEqual(list(self.steps.ended("texture")), ["Print"])
        self.swap(("2 px low", "2 px low -> raised"))
        self.measure()
        self.say()
        self.assertEqual(self.steps.before_look(["Hat", "Hat band", "Shoe.L", "Lace.001"]), [])

    def test_the_hair_waits_for_the_bald_head(self):
        self.read()
        self.assertIn("has not stood beside the human head", self.steps.before_hair()[0])
        self.assertIn("head_check.py", self.steps.next_step())
        self.assertIn("Step 7, bald head", "\n".join(self.steps.before_look(["Hat", "Shoe"])))
        self.head(answer=False)
        self.assertLess(self.text().index("## Bald head"), self.text().index("## Leftovers"))
        self.assertIn("copy the code", self.steps.before_hair()[0])
        self.swap(("## Bald head\ncode:", "## Bald head\ncode: PXTRH"), ("- 20:", "- 20: rounder at the cheek"), ("- 40:", "- 40: ok"))
        self.assertIn("Still empty: 40, 60, user", self.steps.before_hair()[0])
        self.swap(("- 40: ok", "- 40: swells at the cheek"), ("- 60:", "- 60: a narrower chin"), ("- user:", "- user: fine"))
        self.assertEqual(self.steps.before_hair(), [])

    def test_the_lines_of_the_bald_head_survive_another_check(self):
        self.read()
        self.assertFalse(self.head())
        self.assertEqual(self.steps.before_hair(), [])
        text = self.text()
        self.assertTrue(self.head("FFFFF", answer=False))
        self.assertEqual(self.text(), text.replace("code: PXTRH", "code:"))
        self.assertIn("copy the code", self.steps.before_hair()[0])
        self.swap(("## Bald head\ncode:", "## Bald head\ncode: FFFFF"))
        self.assertEqual(self.steps.before_hair(), [])

    def test_a_character_without_a_human_face_says_so(self):
        self.read()
        self.swap(("## Leftovers", "## Bald head\n- none: a dog\n\n## Leftovers"))
        self.assertIn("has not stood", self.steps.before_hair()[0])
        self.swap(("- none: a dog", "- none: the head is that of a dog"))
        self.assertEqual(self.steps.before_hair(), [])
        self.assertIn("no human face: the head is that of a dog", "\n".join(self.steps.summary()))

    def test_the_bald_head_is_no_item(self):
        self.read()
        self.head()
        self.assertEqual(list(self.steps.seen()), list(CODES))
        found = self.steps.before_look(["Hat"])[0]
        self.assertIn("Hat, Shoe", found)
        self.assertNotIn("20", found.rpartition("object`: ")[2])

    def test_the_whole_figure_is_measured_before_its_parts_are_compared(self):
        self.read()
        self.assertIn("outline_check.py", self.steps.outline_open()[0])
        self.assertIn("not measured", "\n".join(self.steps.summary()))
        self.assertFalse(self.measure())
        self.assertIn("copy the code", self.steps.outline_open()[0])
        self.assertEqual(list(self.steps.seen()), list(CODES))
        self.say(user="", left="same")
        self.assertIn("Still empty: left, user", self.steps.outline_open()[0])
        self.say()
        self.assertEqual(self.steps.outline_open(), [])
        self.assertFalse(self.steps.outline_tried())
        self.assertIn("front 90%, left 92%", "\n".join(self.steps.summary()))
        self.assertTrue(self.measure("HHHHH", "two"))
        self.assertTrue(self.steps.outline_tried())
        self.assertIn("SKIRT narrowed", self.text())
        self.assertIn("copy the code", self.steps.outline_open()[0])

    def test_a_figure_in_perspective_has_no_outline_to_measure(self):
        self.read()
        for figure in self.steps.study["figures"].values():
            figure["perspective"] = True
        self.assertEqual(self.steps.outline_open(), [])

    def test_the_next_step_names_the_pictures_to_open(self):
        self.read()
        self.head()
        self.swap(("- Hat: on the head", "- Hat: on the head -> Hat"))
        found = self.steps.next_step()
        self.assertIn("1 items", found)
        self.assertIn("first Shoe", found)
        self.assertIn("02-body-front+left.png", found)
        self.assertNotIn("01-head-front.png", found)
        self.swap(("- Shoe: on the foot", "- Shoe: on the foot -> Shoe"))
        self.assertIn("overlay.py", self.steps.next_step())
        self.lay("Hat")
        self.assertIn("picture: Shoe.", self.steps.next_step())
        self.lay("Shoe.L", "Shoe.R")
        self.assertIn("outline_check.py", self.steps.next_step())
        self.measure()
        self.say()
        self.assertIn("deliver.py", self.steps.next_step())

    def look(self, model, kept=(), tried=(), frames=None, wire=()):
        areas = {}
        for name in ("head", "body", *wire):
            sealed = [{"number": n, "seal": steps.seal(f"{name}.png {n}", code), "tried": code in tried, "view": "front", "box": [0, 0, 9, 9]} for n, code in enumerate((frames or {}).get(name, ()), 1)]
            areas[f"{name}.png"] = {
                "picture": f"/parts/{name}.png", "seal": steps.seal(f"{name}.png", self.code(name, "one" if name in kept else model)), "items": ["wireframe"] if name in wire else ["Hat", "Shoe", steps.REST],
                "frames": sealed, "tried": name in tried, "wire": name in wire, "kept": name in kept,
            }
        return self.steps.open_looks(model, areas, "looks/01.npz")

    def code(self, name, model):
        return {"head": "HHH", "body": "NNN", "mesh": "MMM"}[name] + {"one": "33", "two": "44", "three": "77"}[model]

    def answer(self, name, model, *lines):
        text = self.text()
        start = text.index(f"## Look {name}.png")
        end = text.find("\n## ", start)
        end = end if end > 0 else len(text)
        self.put(text[:start] + f"## Look {name}.png\ncode: {self.code(name, model)}\n" + "\n".join(lines) + "\n" + text[end:])

    def test_every_part_is_compared_before_the_handover(self):
        self.read()
        self.assertIn("part_check.py", self.steps.before_handover("one")[0])
        self.look("one")
        self.assertEqual(list(self.steps.seen()), list(CODES))
        unread, = self.steps.before_handover("one")
        self.assertIn("/parts/head.png, /parts/body.png", unread)
        self.answer("head", "one", "- Hat: same")
        self.assertIn(f"Shoe in head.png, {steps.REST} in head.png", self.steps.before_handover("one")[1])
        self.answer("head", "one", "- Hat: same", "- Shoe: Same.", f"- {steps.REST}: same")
        self.answer("body", "one", "- Hat: same", "- Shoe: no laces -> stays: user: plain shoes please", f"- {steps.REST}: a dent -> smoothed")
        differing, = self.steps.before_handover("one")
        self.assertIn("1 differences are open", differing)
        self.assertIn(f"Open: {steps.REST} in body.png: a dent", differing)
        self.assertNotIn("laces", differing)
        self.assertIn("another build", self.steps.before_handover("two")[0])
        self.answer("body", "one", "- Hat: same", "- Shoe: no laces -> stays: user: plain shoes please", f"- {steps.REST}: same")
        self.assertEqual(self.steps.before_handover("one"), [])
        kept, = self.steps.looked()["stays"]
        self.assertEqual((kept["name"], kept["said"], kept["why"], kept["code"]), ("Shoe", "no laces", "user: plain shoes please", None))
        self.assertIn("2 of 2 pictures read, 0 areas framed, 0 lines empty, 0 differences open, 1 stay with a reason", "\n".join(self.steps.summary()))

    def test_a_difference_stays_only_after_a_correction(self):
        self.read()
        rest = f"- {steps.REST}: same"
        for why, tried, counts in (
            (WHY, False, False), (WHY, True, True), ("simplified to an even tube", True, False), ("đã làm đơn giản đi cho nhanh", True, False), ("fine", True, False),
            ("front and left draw it at two heights", False, True), ("the front draws it that way", False, False), ("user: leave it out", False, True), ("user:", True, False),
        ):
            self.look("one", tried=("body",) if tried else ())
            self.answer("head", "one", "- Hat: same", "- Shoe: same", rest)
            self.answer("body", "one", "- Hat: same", f"- Shoe: no laces -> stays: {why}", rest)
            found = self.steps.looked()
            self.assertEqual((len(found["stays"]), len(found["refused"])), (1, 0) if counts else (0, 1), (why, tried))
            self.assertEqual(bool(self.steps.before_handover("one")), not counts, why)

    def test_a_framed_area_needs_its_own_line(self):
        self.read()
        self.look("one", frames={"body": ["FFFFF", "JJJJJ"]})
        self.assertIn("framed: 2 here", self.text())
        self.assertNotIn("FFFFF", self.text())
        self.answer("head", "one", "- Hat: same", "- Shoe: same", f"- {steps.REST}: same")
        rest = ("- Hat: same", "- Shoe: same", f"- {steps.REST}: same")
        self.answer("body", "one", *rest)
        self.assertIn("frame 1 of 2 in body.png, frame 2 of 2 in body.png", self.steps.before_handover("one")[0])
        self.answer("body", "one", "- FFFFF: same", "- LLLLL: too long", *rest)
        bare, refused = self.steps.before_handover("one")
        self.assertIn("frame 2 of 2 in body.png", bare)
        self.assertIn("The tool measured a difference in this frame, so say what it is: FFFFF in body.png", refused)
        self.assertIn("No frame of this picture carries this code: LLLLL in body.png", refused)
        self.answer("body", "one", "- FFFFF: the hem is too wide", f"- JJJJJ: the toe is too short -> stays: {WHY}", *rest)
        refused, differing = self.steps.before_handover("one")
        self.assertIn("nothing was corrected at this place".capitalize(), refused)
        self.assertIn("FFFFF in body.png: the hem is too wide", differing)
        dropped = self.look("two", kept=("head",), frames={"body": ["RRRRR"]}, tried=("RRRRR",))
        self.assertEqual(dropped, ["body.png: the hem is too wide", f"body.png: the toe is too short -> stays: {WHY}"])
        self.assertNotIn("FFFFF", self.text())
        self.assertIn(f"code: {self.code('head', 'one')}", self.text())
        self.answer("body", "two", f"- RRRRR: the toe is too short -> stays: {WHY}", *rest)
        self.assertEqual(self.steps.before_handover("two"), [])
        self.assertEqual(self.steps.looked()["stays"][0]["code"], "RRRRR")

    def test_a_wireframe_is_described_and_not_waved_through(self):
        self.read()
        rest = ("- Hat: same", "- Shoe: same", f"- {steps.REST}: same")
        for said, counts in (("same", False), ("good", False), ("good: fine", False), ("good: three closed rings round every opening", True), ("a fan at the crown", False)):
            self.look("one", wire=("mesh",))
            self.answer("head", "one", *rest)
            self.answer("body", "one", *rest)
            self.answer("mesh", "one", f"- wireframe: {said}")
            self.assertEqual(self.steps.before_handover("one") == [], counts, said)

    def test_unchanged_pictures_keep_their_answers(self):
        self.read()
        self.look("one")
        self.answer("head", "one", "- Hat: same", "- Shoe: same", f"- {steps.REST}: same")
        self.answer("body", "one", "- Hat: same", "- Shoe: too long", f"- {steps.REST}: same")
        self.look("two", kept=("head",))
        self.assertEqual(self.text().count("## Look "), 2)
        self.assertEqual(self.text().count("- Shoe: too long"), 1)
        unread, = self.steps.before_handover("two")
        self.assertIn("/parts/body.png", unread)
        self.assertNotIn("/parts/head.png", unread)
        self.answer("body", "two", "- Hat: same", "- Shoe: same", f"- {steps.REST}: same")
        self.assertEqual(self.steps.before_handover("two"), [])

    def test_the_pictures_of_a_step_are_opened_before_it(self):
        self.store(sheets={"cheek.png": {"steps": [7], "seal": steps.seal("cheek.png", "TTTTT")}, "lock.png": {"steps": [8, 15], "seal": steps.seal("lock.png", "YYYYY")}})
        self.steps = steps.Steps(self.study)
        self.read()
        self.steps.open_list()
        self.assertIn("\n## Sheets\n- cheek.png:\n- lock.png:\n", self.text())
        self.assertLess(self.text().index("## Sheets"), self.text().index("## Leftovers"))
        self.assertEqual(list(self.steps.seen()), list(CODES))
        found, = self.steps.before_build()
        self.assertIn("cheek.png", found)
        self.assertNotIn("lock.png", found)
        self.swap(("- cheek.png:", "- cheek.png: TTTTY"))
        self.assertEqual(len(self.steps.before_build()), 1)
        self.swap(("- cheek.png: TTTTY", "- cheek.png: TTTTT"))
        self.assertEqual(self.steps.before_build(), [])
        self.assertIn("1 of 2 opened", "\n".join(self.steps.summary()))
        self.head()
        self.assertEqual(self.steps.before_hair(), [])
        self.assertIn("lock.png", self.steps.before_parts()[0])
        self.assertIn("Steps 8 to 10, sheets", self.steps.next_step())
        self.swap(("- lock.png:", "- lock.png: `YYYYY`"))
        self.assertEqual(self.steps.before_parts(), [])
        self.assertIn("parts/hair.md", self.steps.next_step().replace("\\", "/"))

    def test_every_bundled_picture_has_its_place(self):
        folder = SCRIPTS.parent / "references" / "pictures"
        index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
        named = (SCRIPTS.parent / "references" / "pictures.md").read_text(encoding="utf-8")
        self.assertLessEqual({path.name for path in folder.glob("*.jpg")}, set(index))
        for name, own in index.items():
            self.assertIn(f"(pictures/{name})", named)
            self.assertTrue(own["source"] and all(1 <= number <= 23 for number in own["steps"]), name)
            self.assertNotIn("seal", own)
        self.assertLessEqual({7, 8, 9, 10}, {number for own in steps.sheets(7, 8, 9, 10, must=True).values() for number in own["steps"]})

    def test_every_bundled_picture_names_its_source(self):
        folder = SCRIPTS.parent / "references" / "pictures"
        index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
        credits = (folder / "README.md").read_text(encoding="utf-8")
        self.assertEqual({path.name for path in folder.glob("*.jpg")}, set(index))
        for name, own in index.items():
            rows = [row for row in credits.splitlines() if f"]({name}) |" in row]
            self.assertEqual(len(rows), len(own["source"]), name)
            for row, source in zip(rows, own["source"]):
                if source.startswith("video "):
                    _, link, shown = source.split(", ", 2)
                    self.assertTrue(link.startswith("https://youtu.be/"), source)
                    self.assertIn(link, row)
                    self.assertIn(shown, row)
                else:
                    self.assertIn(source, row)

    def test_the_list_survives_another_study(self):
        self.steps.open_list()
        fresh = self.text()
        self.assertEqual(list(steps.read_items(self.steps.items)), ["Task", *CODES, "Leftovers"])
        self.steps.open_list()
        self.assertEqual(self.text(), fresh)
        self.put(written(left=("- Hat, back",)))
        self.steps.study["close_ups"]["03-legs-front.png"] = steps.seal("03-legs-front.png", "LLLLL")
        self.steps.open_list()
        found = steps.read_items(self.steps.items)
        self.assertEqual(list(found), ["Task", *CODES, "03-legs-front.png", "Runs", "Leftovers"])
        self.assertEqual(found["01-head-front.png"], {"code": "K7PTX", "items": [("Hat: on the head", "")]})
        self.assertEqual(found["Leftovers"]["items"], [("Hat, back", "")])

    def overview(self, *options, **env):
        run = [sys.executable, str(SCRIPTS / "steps.py"), *map(str, options)]
        return subprocess.run(run, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, **env}, check=True).stdout.decode("utf-8")

    def test_the_overview_follows_the_delivered_file(self):
        self.read()
        model = self.root / "model.blend"
        self.assertIn("not yet", self.overview(self.study))
        model.write_bytes(b"one")
        self.steps.note(delivered=str(model), sha256=steps.fingerprint(model))
        self.assertIn("is the file that passed", self.overview(self.study))
        model.write_bytes(b"two")
        self.assertIn("changed after it passed", self.overview(self.study))
        model.unlink()
        self.assertIn("is gone", self.overview(self.study))

    def test_the_progress_file_writes_itself(self):
        self.read()
        self.head()
        self.lay("Hat")
        self.measure()
        self.look("one", frames={"body": ["FFFFF"]})
        self.steps.closing()
        found = (self.root / steps.PROGRESS).read_text(encoding="utf-8")
        for words in ("Rows of front read: 100 to 300 px, every 5", "front 2, left 1", "Bald head measured", "1 objects laid", "front 90.0%, left 92.0%", "2 pictures beside the sheet, 1 areas framed"):
            self.assertIn(words, found)

    def test_names_in_any_language_are_printed(self):
        self.read()
        self.put(written(items=("- Áo dài đỏ: trên thân", "- 髪: on the head")))
        self.head()
        self.assertIn("first Áo dài đỏ, 髪", self.overview(self.study, PYTHONIOENCODING="cp1252"))

    def test_the_command_holds_the_blender_that_ran(self):
        program = self.root / "blender.exe"
        kept, steps.called = steps.called, lambda: ""
        self.addCleanup(setattr, steps, "called", kept)
        self.steps.note(blender=str(program))
        self.assertTrue(self.steps.command("overlay").startswith("blender --background"))
        program.write_bytes(b"")
        self.assertIn("blender.exe", self.steps.command("overlay").split(" --background")[0])
        self.assertNotIn("\\", self.steps.command("overlay", "--out", self.root / "a").split(" --background")[1])

    def test_the_steps_after_the_detailed_model_leave_files(self):
        project = self.root / "project"
        project.mkdir()
        self.assertIn("Next: Step 14", self.overview(project, "--finish"))
        path = project / steps.FINISH
        lines = [f"- {number}: x -> not asked: the user asked for HIGH only" for number in steps.AFTER]
        path.write_text("\n".join(lines), encoding="utf-8")
        self.assertEqual([one[:7] for one in steps.finish_open(project)], ["Step 22", "Step 23"])
        path.write_text("\n".join(lines[:-2] + ["- 22: views -> view.png, back.png", "- 23: reopened -> again.json"]), encoding="utf-8")
        (project / "view.png").write_bytes(b"")
        found = steps.finish_open(project)
        self.assertIn("do not exist: back.png", found[0])
        self.assertNotIn("view.png", found[0])
        for name in ("back.png", "again.json"):
            (project / name).write_bytes(b"")
        self.assertEqual(steps.finish_open(project), [])
        self.assertIn("Every step is closed", self.overview(project, "--finish"))

    def test_the_last_two_steps_come_after_the_others(self):
        path = self.root / steps.FINISH
        lines = [f"- {number}: x -> not asked: HIGH only" for number in steps.AFTER]
        path.write_text("\n".join(["- 14: plan -> plan.md", *lines[1:-2], "- 22: views -> view.png", "- 23: reopened -> again.json"]), encoding="utf-8")
        for name, age in (("view.png", 100), ("again.json", 300), ("plan.md", 200)):
            (self.root / name).write_bytes(b"")
            os.utime(self.root / name, (age, age))
        found, = steps.finish_open(self.root)
        self.assertIn("Step 22", found)
        self.assertIn("older than those of the steps before it", found)

    def test_the_overview_goes_on_after_the_handover(self):
        self.read()
        model = self.root / "model.blend"
        model.write_bytes(b"one")
        self.steps.note(look={}, sha256=steps.fingerprint(model), file="looks/01.npz")
        self.steps.note(delivered=str(model), sha256=steps.fingerprint(model))
        self.assertTrue(self.steps.passed())
        self.assertIn("0 of 10 closed", self.overview(self.study))
        model.write_bytes(b"two")
        self.assertFalse(self.steps.passed())

    def test_an_open_answer_of_the_user_is_remembered(self):
        self.read()
        self.measure()
        self.say()
        self.assertEqual(self.steps.unanswered(), [steps.OUTLINE])
        self.say(user="narrower hem, please")
        self.assertEqual(self.steps.unanswered(), [])

    def stop(self, *said, answer="Done.", began="2026-01-01T00:00:00Z", options=(), **given):
        page = self.root / "session.jsonl"
        lines = [{"type": "user", "timestamp": began, "message": {"content": "Make her"}}, *said]
        page.write_text("\n".join(json.dumps(line, ensure_ascii=False, separators=(",", ":")) for line in lines), encoding="utf-8")
        text = json.dumps({"session_id": "a-1", "transcript_path": str(page), "last_assistant_message": answer, "background_tasks": [], **given})
        run = subprocess.run([sys.executable, str(SCRIPTS / "stop_check.py"), *options], input=text.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, "TMPDIR": str(self.root)})
        self.assertEqual((run.returncode, run.stderr), (0, b""))
        return json.loads(run.stdout) if run.stdout else None

    def printed(self, text=None):
        return {"type": "user", "message": {"content": [{"type": "tool_result", "content": text or self.steps.closing()}]}}

    def test_an_agent_does_not_stop_between_two_steps(self):
        self.read()
        shown = self.printed()
        self.assertIsNone(self.stop(shown, background_tasks=[{"type": "shell"}]))
        self.assertIsNone(self.stop(shown, began=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600))))
        found = self.stop(shown)
        self.assertEqual(found["decision"], "block")
        self.assertIn("Step 7, bald head", found["reason"])
        self.assertIn("only if the user asked", found["reason"])
        found = self.stop(shown)
        self.assertEqual(list(found), ["systemMessage"])
        self.assertIn("is not finished", found["systemMessage"])
        self.assertIsNone(self.stop(shown))
        self.head()
        self.assertIn("items.md name no object yet", self.stop(shown)["reason"])

    def test_a_model_without_a_study_is_noticed(self):
        self.assertIsNone(self.stop(self.printed("hello")))
        built = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "bpy.ops.wm.save_as_mainfile(filepath='a.blend')"}}]}}
        self.assertIsNone(self.stop(self.printed("bpy.ops.wm.save_as_mainfile()"), session_id="b-2"))
        self.assertIn("no study stands behind it", self.stop(built, session_id="c-3")["reason"])
        self.assertIn("without the study", self.stop(built, session_id="c-3")["systemMessage"])
        self.assertIsNone(self.stop(built, session_id="c-3"))
        self.assertIsNone(self.stop(transcript_path=str(self.root / "nowhere.jsonl")))
        self.assertIsNone(self.stop(transcript_path=None))

    def test_one_hook_for_every_session_leaves_other_work_alone(self):
        call = lambda text: {"type": "response_item", "payload": {"type": "function_call", "arguments": json.dumps({"command": text})}}
        built = call("bpy.ops.wm.save_as_mainfile(filepath='crate.blend')")
        self.assertIsNone(self.stop(built, session_id="d-4", options=("--every-session",)))
        opened = call("cat ~/.codex/skills/blender-character-modeling/SKILL.md")
        self.assertIn("no study stands behind it", self.stop(opened, built, session_id="e-5", options=("--every-session",))["reason"])
        self.read()
        shown = {"type": "response_item", "payload": {"type": "function_call_output", "output": json.dumps({"output": self.steps.closing() + "\n"})}}
        self.assertIn("Step 7, bald head", self.stop(shown, session_id="f-6", options=("--every-session",))["reason"])

    def test_the_answer_gives_the_user_the_handover(self):
        self.read()
        model, page = self.root / "model.blend", self.root / "given" / "handover.md"
        model.write_bytes(b"one")
        self.put(written(items=("- Hat: on the head -> Hat", "- Shoe: on the foot -> Shoe")))
        self.head()
        self.lay("Hat", "Shoe")
        self.measure()
        self.say()
        self.steps.note(look={}, sha256=steps.fingerprint(model), file="looks/01.npz")
        self.steps.note(delivered=str(model), sha256=steps.fingerprint(model), page=str(page))
        self.assertIn("Step 14", self.stop(self.printed())["reason"])
        (self.root / "view.png").write_bytes(b"")
        lines = [f"- {number}: x -> not asked: HIGH only" for number in steps.AFTER]
        (self.root / steps.FINISH).write_text("\n".join([*lines[:-2], "- 22: views -> view.png", "- 23: reopened -> view.png"]), encoding="utf-8")
        self.assertIsNone(self.steps.open_step())
        found = self.stop(self.printed())
        self.assertIn(f"does not give the user {page}", found["reason"])
        self.assertIsNone(self.stop(self.printed()))
        self.put(self.text() + "\n")
        self.assertIsNone(self.stop(self.printed(), answer=f"She is ready, see {page}"))

    def test_the_list_of_an_existing_model_counts_too(self):
        project = self.root / "dự án"
        project.mkdir()
        shown = self.printed(self.overview(project, "--finish"))
        self.assertIn("Step 14", self.stop(shown)["reason"])

    def test_missing_and_old_studies_are_named(self):
        with self.assertRaisesRegex(ValueError, "holds no study"):
            steps.require(self.root / "nowhere")
        for old in ({"version": None}, {"close_ups": list(CODES), "version": 2}):
            self.store(**old)
            with self.assertRaisesRegex(ValueError, "another version"):
                steps.Steps(self.study)

    def test_bundled_examples_pass(self):
        steps.require(SCRIPTS.parent / "references" / "study")


if __name__ == "__main__":
    unittest.main()
