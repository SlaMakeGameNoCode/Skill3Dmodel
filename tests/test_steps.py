import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(os.environ.get("SKILL_DIR", ROOT / "skills" / "blender-character-modeling")).resolve() / "scripts"
sys.path.insert(0, str(SCRIPTS))
import steps

INDEX = json.loads((SCRIPTS.parent / "references" / "pictures" / "index.json").read_text(encoding="utf-8"))
NUMBERS = {"01-head-front.png": 123, "02-body-front+left.png": 456}
FIGURES = {
    "front": {"view": "front", "check_only": False, "px": [10, 100, 90, 300]},
    "left": {"view": "side_pos_x", "check_only": False, "px": [110, 100, 150, 300]},
    "back": {"view": "back", "check_only": True, "px": [210, 100, 290, 300]},
}


def written(first="123", second="456", items=("- Hat: on the head", "- Shoe: on the foot"), left=()):
    head = f"## 01-head-front.png\nnumber: {first}\n{items[0]}\n\n## 02-body-front+left.png\nnumber: {second}\n"
    return "# Items\n\n    - name: example\n\n" + head + "\n".join(items[1:]) + "\n\n## Leftovers\n" + "\n".join(left) + "\n"


class Gate(unittest.TestCase):
    def setUp(self):
        place = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(place.cleanup)
        self.root = Path(place.name).resolve()
        self.study = self.root / "study"
        self.study.mkdir()
        (self.study / "study.json").write_text(json.dumps({
            "views_file": "../views.json", "figures": FIGURES, "close_ups": {name: steps.seal(name, number) for name, number in NUMBERS.items()},
        }), encoding="utf-8")
        self.steps = steps.Steps(self.study)
        kept, steps.PICTURES = steps.PICTURES, self.root / "pictures"
        self.addCleanup(setattr, steps, "PICTURES", kept)

    def hang(self, **own):
        steps.PICTURES.mkdir()
        index = {}
        for name, (numbers, must) in own.items():
            (steps.PICTURES / f"{name}.jpg").write_bytes(b"")
            index[f"{name}.jpg"] = {"steps": numbers, "title": name, "seal": steps.seal(f"{name}.jpg", 321), "source": [], **({"must": True} if must else {})}
        (steps.PICTURES / "index.json").write_text(json.dumps(index), encoding="utf-8")

    def read(self):
        self.steps.items.write_text(written(), encoding="utf-8")
        self.steps.note(rows=[[100, 300, 5]], view="front")
        self.steps.note(rows=[[100, 300, 5]], view="left")
        self.steps.note(curves={"front": ["Jaw", "Eye"], "left": ["Profile"], "back": []})

    def test_every_step_is_asked_for(self):
        found = "\n".join(self.steps.before_build())
        for words in ("2 of 2 close-ups", "front is read over 0%", "left is read over 0%", "none is traced in front and left"):
            self.assertIn(words, found)
        self.assertNotIn("back is read", found)
        with self.assertRaisesRegex(ValueError, "Not yet"):
            steps.require(self.study)
        self.read()
        self.assertEqual(self.steps.before_build(), [])
        steps.require(self.study)

    def test_the_printed_number_proves_the_picture_was_opened(self):
        self.read()
        for wrong in (written(second="457"), written(second="")):
            self.steps.items.write_text(wrong, encoding="utf-8")
            found = self.steps.before_build()
            self.assertEqual(len(found), 1)
            self.assertIn("02-body-front+left.png", found[0])
            self.assertNotIn("01-head-front.png", found[0])

    def test_a_list_without_items_does_not_count(self):
        self.read()
        self.steps.items.write_text(written(items=("- nothing new", "- nothing new")), encoding="utf-8")
        self.assertIn("names no item", self.steps.before_build()[0])
        self.steps.items.write_text(written(items=("- Hat: on the head", "")), encoding="utf-8")
        self.assertIn("1 of 2 close-ups", self.steps.before_build()[0])

    def test_rows_have_to_cover_the_figure(self):
        self.read()
        self.steps.log.write_text("", encoding="utf-8")
        self.steps.note(rows=[[100, 240, 5]], view="front")
        self.steps.note(rows=[[100, 300, 50]], view="left")
        self.steps.note(curves={"front": ["Jaw"], "left": ["Profile"]})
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
        self.steps.note(curves={"back": ["Nape"], "left": ["Profile"]})
        self.assertEqual(self.steps.before_build(), [])

    def test_every_item_needs_its_object(self):
        self.read()
        self.assertIn("Hat, Shoe", self.steps.before_look(["Hat", "Shoe.L"])[0])
        items = ("- Hat: on the head -> Hat, Hat band", "- Shoe: on the foot → Shoe", "- Lace: on the shoe -> Lace.*", "- Print: on the hat -> texture", "- Sock: in the shoe -> left out: hidden by the shoe", "- nothing new")
        self.steps.items.write_text(written(items=items, left=("- Hat, back, 2 px low",)), encoding="utf-8")
        astray, unlaid, outline, left = self.steps.before_look(["Hat", "Shoe.L", "Shoe.R", "Lace.001"])
        self.assertIn("never lay under the lines of the picture: Hat, Hat band, Lace.*, Shoe.", unlaid)
        self.steps.note(overlay=["Hat", "Hat band", "Shoe.L", "Shoe.R", "Lace.001"])
        self.assertIn("Step 11, outline", outline)
        self.assertIn("Hat band (Hat)", astray)
        self.assertNotIn("Shoe", astray)
        self.assertIn("Hat, back, 2 px low", left)
        self.assertEqual(self.steps.set_aside(), {"Sock": "hidden by the shoe"})
        self.steps.items.write_text(written(items=items, left=("- Hat, back, 2 px low -> raised",)), encoding="utf-8")
        self.measure()
        self.say()
        self.assertEqual(self.steps.before_look(["Hat", "Hat band", "Shoe.L", "Lace.001"]), [])

    def test_the_hair_waits_for_the_bald_head(self):
        self.read()
        self.assertIn("has not stood beside the human head", self.steps.before_hair()[0])
        self.assertIn("head_check.py", self.steps.next_step())
        self.steps.note(head="head.npz", picture="head-01/head.png", number=321, explained=None)
        self.steps.open_head()
        text = self.steps.items.read_text(encoding="utf-8")
        self.assertLess(text.index("## Bald head"), text.index("## Leftovers"))
        self.assertIn("copy the number", self.steps.before_hair()[0])
        self.steps.items.write_text(text.replace("## Bald head\nnumber:", "## Bald head\nnumber: 321").replace("- 20:", "- 20: rounder"), encoding="utf-8")
        self.assertIn("Still empty: 40, 60, user", self.steps.before_hair()[0])
        text = self.steps.items.read_text(encoding="utf-8")
        for name in ("40", "60", "user"):
            text = text.replace(f"- {name}:", f"- {name}: seen")
        self.steps.items.write_text(text, encoding="utf-8")
        self.assertEqual(self.steps.before_hair(), [])

    def test_the_lines_of_the_bald_head_survive_another_check(self):
        self.read()
        self.steps.note(head="head.npz", picture="head.png", number=321, explained=None)
        self.assertFalse(self.steps.open_head())
        text = self.steps.items.read_text(encoding="utf-8").replace("## Bald head\nnumber:", "## Bald head\nnumber: 321")
        for name in ("20", "40", "60", "user"):
            text = text.replace(f"- {name}:", f"- {name}: seen at {name}")
        self.steps.items.write_text(text, encoding="utf-8")
        self.assertEqual(self.steps.before_hair(), [])
        self.steps.note(head="head.npz", picture="head.png", number=654, explained=None)
        self.assertTrue(self.steps.open_head())
        again = self.steps.items.read_text(encoding="utf-8")
        self.assertEqual(again, text.replace("number: 321", "number:"))
        self.assertIn("copy the number", self.steps.before_hair()[0])
        self.steps.items.write_text(again.replace("## Bald head\nnumber:", "## Bald head\nnumber: 654"), encoding="utf-8")
        self.assertEqual(self.steps.before_hair(), [])

    def test_the_bald_head_is_no_item(self):
        self.read()
        self.steps.open_head()
        self.assertEqual(list(self.steps.seen()), list(NUMBERS))
        self.assertIn("Hat, Shoe", self.steps.before_look(["Hat"])[0])
        self.assertNotIn("20", self.steps.before_look(["Hat"])[0].rpartition("object`: ")[2])

    def measure(self, number=555, **overlap):
        self.steps.note(outline=overlap or {"front": 0.9, "left": 0.92}, picture="/outline/lines.png", number=number)
        return self.steps.open_outline(list(overlap or ("front", "left")))

    def say(self, number=555, front="hem too wide, SKIRT narrowed", left="same", user="shown, no answer yet"):
        text = self.steps.items.read_text(encoding="utf-8")
        head, mark, rest = text.partition(f"## {steps.OUTLINE}\n")
        _, last, tail = rest.partition(f"## {steps.LEFTOVERS}")
        self.steps.items.write_text(f"{head}{mark}number: {number}\n- front: {front}\n- left: {left}\n- user: {user}\n\n{last}{tail}", encoding="utf-8")

    def test_the_whole_figure_is_measured_before_its_parts_are_compared(self):
        self.read()
        self.assertIn("outline_check.py", self.steps.outline_open()[0])
        self.assertIn("not measured", "\n".join(self.steps.summary()))
        self.assertFalse(self.measure())
        self.assertIn("copy the number", self.steps.outline_open()[0])
        self.assertEqual(list(self.steps.seen()), list(NUMBERS))
        self.say(user="")
        self.assertIn("Still empty: user", self.steps.outline_open()[0])
        self.say()
        self.assertEqual(self.steps.outline_open(), [])
        self.assertIn("front 90%, left 92%", "\n".join(self.steps.summary()))
        self.assertTrue(self.measure(number=777))
        self.assertIn("SKIRT narrowed", self.steps.items.read_text(encoding="utf-8"))
        self.assertIn("copy the number", self.steps.outline_open()[0])

    def test_a_figure_in_perspective_has_no_outline_to_measure(self):
        self.read()
        for figure in self.steps.study["figures"].values():
            figure["perspective"] = True
        self.assertEqual(self.steps.outline_open(), [])

    def test_the_next_step_names_the_pictures_to_open(self):
        self.read()
        self.steps.note(head="head.npz", picture="head.png", number=321, explained=None)
        self.steps.open_head()
        text = self.steps.items.read_text(encoding="utf-8").replace("## Bald head\nnumber:", "## Bald head\nnumber: 321")
        for name in ("20", "40", "60", "user"):
            text = text.replace(f"- {name}:", f"- {name}: seen")
        self.steps.items.write_text(text.replace("- Hat: on the head", "- Hat: on the head -> Hat"), encoding="utf-8")
        found = self.steps.next_step()
        self.assertIn("1 items", found)
        self.assertIn("first Shoe", found)
        self.assertIn("02-body-front+left.png", found)
        self.assertNotIn("01-head-front.png", found)
        self.steps.items.write_text(text.replace("- Hat: on the head", "- Hat: on the head -> Hat").replace("- Shoe: on the foot", "- Shoe: on the foot -> Shoe"), encoding="utf-8")
        self.assertIn("overlay.py", self.steps.next_step())
        self.steps.note(overlay=["Hat"])
        self.assertIn("picture: Shoe.", self.steps.next_step())
        self.steps.note(overlay=["Shoe.L", "Shoe.R"])
        self.assertIn("outline_check.py", self.steps.next_step())
        self.measure()
        self.say()
        self.assertIn("deliver.py", self.steps.next_step())

    def look(self, model, **sources):
        areas = {f"{name}.png": {"picture": f"/parts/{name}.png", "from": source, "items": ["Hat", "Shoe", steps.REST]} for name, source in sources.items()}
        return self.steps.open_looks(model, areas)

    def answer(self, name, source, *lines):
        text = self.steps.items.read_text(encoding="utf-8")
        start = text.index(f"## Look {name}.png")
        end = text.find("\n## ", start) if "\n## " in text[start:] else len(text)
        number = steps.printed_number(f"{name}.png", [source])
        self.steps.items.write_text(text[:start] + f"## Look {name}.png\nnumber: {number}\n" + "\n".join(lines) + "\n" + text[end:], encoding="utf-8")

    def test_every_part_is_compared_before_the_handover(self):
        self.read()
        self.assertIn("part_check.py", self.steps.before_handover("one")[0])
        self.assertEqual(self.look("one", head="one", body="one"), ["head.png", "body.png"])
        self.assertEqual(list(self.steps.seen()), list(NUMBERS))
        unread, bare = self.steps.before_handover("one")
        self.assertIn("/parts/head.png, /parts/body.png", unread)
        self.assertIn("Hat in head.png, Shoe in head.png, the rest in head.png, Hat in body.png", bare)
        self.answer("head", "one", "- Hat: same")
        self.assertIn("what differs: Shoe in head.png, the rest in head.png, Hat in body.png", self.steps.before_handover("one")[1])
        self.answer("head", "one", "- Hat: same", "- Shoe: Same.", "- the rest: same")
        self.answer("body", "one", "- Hat: too flat -> stays: fine", "- Shoe: no laces -> stays: the user asked for plain shoes", "- the rest: a dent -> smoothed", "")
        differing, = self.steps.before_handover("one")
        self.assertIn("2 differences are open", differing)
        self.assertIn("Hat in body.png: too flat; the rest in body.png: a dent", differing)
        self.assertNotIn("laces", differing)
        self.assertIn("another build", self.steps.before_handover("two")[0])
        self.answer("body", "one", "- Hat: same", "- Shoe: no laces -> stays: the user asked for plain shoes", "- the rest: same", "")
        self.assertEqual(self.steps.before_handover("one"), [])
        self.assertEqual(self.steps.looked()[3], ["Shoe: no laces, because the user asked for plain shoes"])
        self.assertIn("2 of 2 pictures read, 0 lines empty, 0 differences open, 1 stay with a reason", "\n".join(self.steps.summary()))

    def test_unchanged_pictures_keep_their_answers(self):
        self.read()
        self.look("one", head="one", body="one")
        self.answer("head", "one", "- Hat: same", "- Shoe: same", "- the rest: same")
        self.answer("body", "one", "- Hat: same", "- Shoe: too long", "- the rest: same")
        self.assertEqual(self.look("two", head="one", body="two"), ["body.png"])
        text = self.steps.items.read_text(encoding="utf-8")
        self.assertEqual(text.count("## Look "), 2)
        self.assertEqual(text.count("- Shoe: too long"), 1)
        unread, differing = self.steps.before_handover("two")
        self.assertIn("/parts/body.png", unread)
        self.assertNotIn("/parts/head.png", unread)
        self.answer("body", "two", "- Hat: same", "- Shoe: same", "- the rest: same")
        self.assertEqual(self.steps.before_handover("two"), [])

    def test_the_pictures_of_a_step_are_opened_before_it(self):
        self.hang(cheek=([7], True), brow=([7], False), lock=([8, 15], True), seam=([19], True))
        self.read()
        self.steps.open_list()
        text = self.steps.items.read_text(encoding="utf-8")
        self.assertIn("\n## Sheets\n- cheek.jpg:\n- lock.jpg:\n", text)
        self.assertLess(text.index("## Sheets"), text.index("## Leftovers"))
        self.assertEqual(list(self.steps.seen()), list(NUMBERS))
        found, = self.steps.before_build()
        self.assertIn("cheek.jpg", found)
        self.assertNotIn("lock.jpg", found)
        self.assertNotIn("brow.jpg", found)
        self.steps.items.write_text(text.replace("- cheek.jpg:", "- cheek.jpg: 322"), encoding="utf-8")
        self.assertEqual(len(self.steps.before_build()), 1)
        self.steps.items.write_text(text.replace("- cheek.jpg:", "- cheek.jpg: 321"), encoding="utf-8")
        self.assertEqual(self.steps.before_build(), [])
        self.assertIn("1 of 2 opened", "\n".join(self.steps.summary()))
        self.steps.note(head="head.npz", picture="head.png", number=654, explained=None)
        self.steps.open_head()
        text = self.steps.items.read_text(encoding="utf-8").replace("## Bald head\nnumber:", "## Bald head\nnumber: 654")
        for name in ("20", "40", "60", "user"):
            text = text.replace(f"- {name}:", f"- {name}: seen")
        self.steps.items.write_text(text, encoding="utf-8")
        self.assertEqual(self.steps.before_hair(), [])
        self.assertIn("lock.jpg", self.steps.before_parts()[0])
        self.assertIn("Steps 8 to 10, sheets", self.steps.next_step())
        self.steps.items.write_text(text.replace("- lock.jpg:", "- lock.jpg: 321"), encoding="utf-8")
        self.assertEqual(self.steps.before_parts(), [])
        self.assertIn("parts/hair.md", self.steps.next_step().replace("\\", "/"))
        (steps.PICTURES / "cheek.jpg").unlink()
        self.steps.items.write_text(text.replace("- cheek.jpg: 321\n", "").replace("- lock.jpg:", "- lock.jpg: 321"), encoding="utf-8")
        self.assertEqual(self.steps.before_build(), [])

    def test_an_older_list_gets_the_pictures_too(self):
        self.read()
        self.hang(cheek=([7], True))
        self.assertIn("as in `- cheek.jpg: 123`", self.steps.before_build()[0])
        self.steps.open_list()
        text = self.steps.items.read_text(encoding="utf-8")
        self.steps.open_list()
        self.assertEqual(self.steps.items.read_text(encoding="utf-8"), text)
        self.assertEqual(text.count("## Sheets"), 1)

    def test_every_bundled_picture_has_its_place(self):
        folder = SCRIPTS.parent / "references" / "pictures"
        index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
        named = (SCRIPTS.parent / "references" / "pictures.md").read_text(encoding="utf-8")
        self.assertLessEqual({path.name for path in folder.glob("*.jpg")}, set(index))
        for name, own in index.items():
            self.assertIn(f"(pictures/{name})", named)
            self.assertTrue(own["source"] and all(1 <= number <= 23 for number in own["steps"]), name)
            self.assertEqual(sum(steps.seal(name, number) == own["seal"] for number in range(100, 1000)), 1, name)
        asked = [number for own in index.values() if own.get("must") for number in own["steps"]]
        self.assertLessEqual({7, 8, 9, 10}, set(asked))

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
        fresh = self.steps.items.read_text(encoding="utf-8")
        self.assertEqual(list(steps.read_items(self.steps.items)), [*NUMBERS, "Leftovers"])
        self.steps.open_list()
        self.assertEqual(self.steps.items.read_text(encoding="utf-8"), fresh)
        self.steps.items.write_text(written(left=("- Hat, back",)), encoding="utf-8")
        self.steps.study["close_ups"]["03-legs-front.png"] = steps.seal("03-legs-front.png", 789)
        self.steps.open_list()
        found = steps.read_items(self.steps.items)
        self.assertEqual(list(found), [*NUMBERS, "03-legs-front.png", "Leftovers"])
        self.assertEqual(found["01-head-front.png"], {"number": "123", "items": [("Hat: on the head", "")]})
        self.assertEqual(found["Leftovers"]["items"], [("Hat, back", "")])

    def test_the_printed_number_is_stable(self):
        self.assertEqual(steps.printed_number("a.png", ["x"]), steps.printed_number("a.png", ["x"]))
        found = {steps.printed_number(f"{n}.png", ["x"]) for n in range(40)}
        self.assertGreater(len(found), 30)
        self.assertTrue(all(100 <= number < 1000 for number in found))

    def test_the_overview_follows_the_delivered_file(self):
        self.read()
        run = [sys.executable, str(SCRIPTS / "steps.py"), str(self.study)]
        model = self.root / "model.blend"
        self.assertIn("not yet", subprocess.check_output(run, text=True, encoding="utf-8"))
        model.write_bytes(b"one")
        self.steps.note(delivered=str(model), sha256=steps.fingerprint(model))
        self.assertIn("is the file that passed", subprocess.check_output(run, text=True, encoding="utf-8"))
        model.write_bytes(b"two")
        self.assertIn("changed after it passed", subprocess.check_output(run, text=True, encoding="utf-8"))
        model.unlink()
        self.assertIn("is gone", subprocess.check_output(run, text=True, encoding="utf-8"))

    def overview(self, *options, **env):
        run = [sys.executable, str(SCRIPTS / "steps.py"), *map(str, options)]
        return subprocess.run(run, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, **env}, check=True).stdout.decode("utf-8")

    def test_names_in_any_language_are_printed(self):
        self.read()
        self.steps.items.write_text(written(items=("- Áo dài đỏ: trên thân", "- 髪: on the head")), encoding="utf-8")
        self.steps.note(head="head.npz", picture="head.png", number=321, explained=None)
        self.steps.open_head()
        text = self.steps.items.read_text(encoding="utf-8").replace("## Bald head\nnumber:", "## Bald head\nnumber: 321")
        for name in ("20", "40", "60", "user"):
            text = text.replace(f"- {name}:", f"- {name}: seen")
        self.steps.items.write_text(text, encoding="utf-8")
        numbers = "".join(f"- {name}: {next(n for n in range(100, 1000) if steps.seal(name, n) == own['seal'])}\n" for name, own in INDEX.items())
        self.steps.items.write_text(text.replace("## Bald head", f"## {steps.SHEETS}\n{numbers}\n## Bald head"), encoding="utf-8")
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

    def test_the_overview_goes_on_after_the_handover(self):
        self.read()
        model = self.root / "model.blend"
        model.write_bytes(b"one")
        self.steps.note(look={}, sha256=steps.fingerprint(model))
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

    def test_missing_and_old_studies_are_named(self):
        with self.assertRaisesRegex(ValueError, "holds no study"):
            steps.require(self.root / "nowhere")
        old = json.loads((self.study / "study.json").read_text(encoding="utf-8"))
        (self.study / "study.json").write_text(json.dumps({**old, "close_ups": list(NUMBERS)}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "older version"):
            steps.Steps(self.study)

    def test_bundled_examples_pass(self):
        steps.require(SCRIPTS.parent / "references" / "study")


if __name__ == "__main__":
    unittest.main()
