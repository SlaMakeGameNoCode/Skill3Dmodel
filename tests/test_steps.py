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

    def read(self):
        self.put(written())
        self.steps.note(rows=[[100, 300, 5]], view="front")
        self.steps.note(rows=[[100, 300, 5]], view="left")
        self.trace()

    def measure(self, code="LMNPR", model="one", **overlap):
        self.steps.note(outline=overlap or {"front": 0.9, "left": 0.92}, picture="/outline/lines.png", seal=steps.seal("outline", code), sha256=model)
        return self.steps.open_outline(list(overlap or ("front", "left")))

    def say(self, code="LMNPR", front="hem too wide, SKIRT narrowed", left="runs along the sheet", user="shown, no answer yet"):
        head, mark, rest = self.text().partition(f"## {steps.OUTLINE}\n")
        _, last, tail = rest.partition(f"## {steps.LEFTOVERS}")
        self.put(f"{head}{mark}code: {code}\n- front: {front}\n- left: {left}\n- user: {user}\n\n{last}{tail}")

    def test_a_code_cannot_be_worked_out(self):
        codes = {steps.fresh_code() for _ in range(200)}
        self.assertGreater(len(codes), 190)
        self.assertTrue(all(steps.is_code(code) for code in codes))
        self.assertFalse(any(steps.is_code(word) for word in ("Plate", "PLATE", "Hat", "TRUNK", "K7PT", "K7PTXX")))
        self.assertNotEqual(steps.seal("a.png", "K7PTX"), steps.seal("b.png", "K7PTX"))
        kept = json.loads((self.study / "study.json").read_text(encoding="utf-8"))
        self.assertFalse(any(code in json.dumps(kept) for code in CODES.values()))
        self.assertGreater(len(steps.LETTERS) ** steps.LENGTH * steps.WORK, 1e10)

    def test_only_the_tools_write_the_log(self):
        self.read()
        whole = self.steps.log.read_bytes()
        steps.WRITERS = {SCRIPTS}
        with self.assertRaisesRegex(ValueError, "Only the tools of this skill write"):
            self.steps.note(overlay=["Hat", "Shoe"], run="look-01", seals={})
        self.assertEqual(self.steps.log.read_bytes(), whole)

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

    def test_the_command_holds_the_blender_that_ran(self):
        program = self.root / "blender.exe"
        kept, steps.called = steps.called, lambda: ""
        self.addCleanup(setattr, steps, "called", kept)
        self.steps.note(blender=str(program))
        self.assertTrue(self.steps.command("overlay").startswith("blender --background"))
        program.write_bytes(b"")
        self.assertIn("blender.exe", self.steps.command("overlay").split(" --background")[0])
        self.assertNotIn("\\", self.steps.command("overlay", "--out", self.root / "a").split(" --background")[1])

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

    def test_a_model_without_a_study_is_noticed(self):
        self.assertIsNone(self.stop(self.printed("hello")))
        built = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "bpy.ops.wm.save_as_mainfile(filepath='a.blend')"}}]}}
        self.assertIsNone(self.stop(self.printed("bpy.ops.wm.save_as_mainfile()"), session_id="b-2"))
        self.assertIn("no study stands behind it", self.stop(built, session_id="c-3")["reason"])
        self.assertIn("without the study", self.stop(built, session_id="c-3")["systemMessage"])
        self.assertIsNone(self.stop(built, session_id="c-3"))
        self.assertIsNone(self.stop(transcript_path=str(self.root / "nowhere.jsonl")))
        self.assertIsNone(self.stop(transcript_path=None))

    def test_missing_and_old_studies_are_named(self):
        with self.assertRaisesRegex(ValueError, "holds no study"):
            steps.require(self.root / "nowhere")
        for old in ({"version": None}, {"close_ups": list(CODES), "version": 2}):
            self.store(**old)
            with self.assertRaisesRegex(ValueError, "another version"):
                steps.Steps(self.study)

    def test_stop_only_on_latest_active_character(self):
        self.put(TASK)
        self.assertIsNone(self.stop(self.printed(self.steps.where()),session_id="audit"))
        self.assertIsNone(self.stop(self.printed("An old log says Active character "+self.steps.where()),session_id="old"))
        current=self.printed("Active character "+self.steps.where())
        self.assertIn("not finished",self.stop(current,session_id="current")["reason"])
        self.assertIsNone(self.stop(current,{"type":"user","message":{"content":"Only review it"}},session_id="new"))
        (self.root/".character-test").touch()
        self.assertIsNone(self.stop(current,session_id="test"))

    def test_later_test_folder_does_not_hide_a_real_study(self):
        self.put(TASK)
        fixture=self.root/"fixture"
        fixture.mkdir()
        (fixture/".character-test").touch()
        fake=fixture/"study"
        fake.mkdir()
        (fake/"study.json").write_bytes((self.study/"study.json").read_bytes())
        real="Active character "+self.steps.where()
        test="Active character "+steps.Steps(fake).where()
        self.assertIn("not finished",self.stop(self.printed(real),self.printed(test),session_id="mixed")["reason"])
        self.assertIn("not finished",self.stop(self.printed(real+"\n"+test),session_id="together")["reason"])
        self.assertIsNone(self.stop(self.printed(test),session_id="onlyfake"))

    def test_user_decisions_are_scoped(self):
        from decisions import confirmed,explicit
        from unittest.mock import patch
        self.put(TASK)
        self.assertFalse(self.steps.decisions())
        self.assertFalse(explicit("omit","mouth","Build this doll from"))
        self.assertFalse(explicit("omit","mouth","Do not omit the mouth"))
        self.assertFalse(explicit("accept","FJMH4","I approve another item"))
        self.assertFalse(explicit("accept","FJMH4","Accept FJMH4?"))
        self.assertTrue(explicit("omit","mouth","Bỏ miệng"))
        self.assertTrue(explicit("accept","FJMH4","Chấp nhận vùng FJMH4"))
        self.assertFalse(confirmed({},"omit","mouth","Omit mouth","Build the doll"))
        with patch("decisions.authored_lines",return_value={"accept fjmh4"}):
            self.assertTrue(confirmed({},"accept","FJMH4","Accept FJMH4","Make the test body"))
            self.assertFalse(confirmed({},"accept","YMRPR","Accept FJMH4","Make the test body"))
            self.assertFalse(confirmed({},"accept","FJMH4","Accept FJMH4","Accept FJMH4"))

    def test_exact_natural_replies_and_qualified_or_unrelated_answers(self):
        from decisions import explicit,example
        for action,target,quote in [
            ("omit","mouth","bỏ miệng đi"),("omit","mouth","Không cần miệng"),
            ("accept","K2W7M","Đồng ý khung K2W7M"),("primary","front","Lấy hình trước làm chuẩn"),
            ("primary","front","Lấy hình trước làm chuẩn nhé."),("source","left","Dùng góc trái làm ảnh mẫu gốc"),
            ("omit","right_hand","Bỏ bàn tay phải đi"),("source","right","Dùng ảnh phải làm mẫu gốc")]:
            self.assertTrue(explicit(action,target,quote),quote)
            self.assertTrue(explicit(action,target,example(action,target)))
        for action,target,quote in [
            ("omit","mouth","Không cần bỏ miệng"),("omit","mouth","Đừng bỏ miệng đi"),
            ("omit","mouth","bỏ miệng đi được không"),("omit","mouth","Không cần miệng?"),
            ("accept","K2W7M","Đồng ý khung K2W7M nếu sửa lại"),("accept","K2W7M","Đồng ý khung K2W7MX"),
            ("accept","K2W7M","Không đồng ý khung K2W7M"),("primary","back","Lấy hình trước làm chuẩn"),
            ("source","right","Dùng góc trái làm ảnh mẫu gốc"),("source","front","Dùng ảnh trước"),
            ("primary","front","Lấy hình trước làm chuẩn nếu cần"),("omit","mouth","Bỏ miệng và mũi đi")]:
            self.assertFalse(explicit(action,target,quote),quote)

    def test_verified_receipt_is_specific_to_this_study_and_frame(self):
        from decisions import confirmed
        from unittest.mock import patch
        context=dict(request_thread="one",started_at=1780000000,sources={"front":"original"})
        def check(study=context,code="K2W7M",where="front"):
            return confirmed(study,"accept",code,"Đồng ý khung "+code,"Build her",self.study,context=where)
        with patch.dict(os.environ,XDG_STATE_HOME=str(self.root/"private")):
            with patch("decisions.authored_lines",return_value={"đồng ý khung k2w7m"}):
                self.assertTrue(check())
            with patch("decisions.authored_lines",return_value=set()),patch.dict(os.environ,T3CODE_THREAD_ID="another"):
                self.assertTrue(check())
                self.assertFalse(check(where="back"))
                self.assertFalse(check(code="K2W7X"))
                self.assertFalse(check(dict(context,started_at=1780000001)))
                self.assertFalse(check(dict(context,sources={"front":"other"})))
                self.assertFalse(check(dict(context,request_thread="someone")))
                receipt,=(self.study/".decision-receipts").glob("*.bin")
                receipt.write_bytes(b"approved")
                self.assertFalse(check())

    def test_only_a_sent_doclab_answer_for_the_original_round_is_eligible(self):
        from decision_evidence import submitted
        meta=dict(id="doll",vong=[dict(so=2,t3="one",loai="trang",tao="2026-01-01T00:00:00Z")])
        page=dict(tab=[dict(id="primary",pa=[dict(ten="Choose front"),dict(ten="Choose back")])])
        reply=dict(gui=1770000000000,chon={"primary":0},nhap=dict(chu="Choose back"))
        def verify(data=reply,thread="one",after=1700000000):
            return submitted(meta,page,data,thread,after,"doll",2,"primary")
        self.assertEqual(verify(),["Choose front"])
        self.assertFalse(verify(thread="another"))
        self.assertFalse(verify(after=1780000000))
        self.assertFalse(verify(dict(reply,gui=None)))
        self.assertFalse(verify(dict(reply,chon={})))
        self.assertEqual(verify(dict(reply,loi={"primary":"Only after fixing it"})),["Only after fixing it"])
        self.assertEqual(verify(dict(reply,chon={"primary":"rieng"},rieng={"primary":{"ten":"Choose back"}})),["Choose back"])

    def test_local_reply_needs_the_exact_project_job_tab_and_submission(self):
        from decision_evidence import sent_reply
        from unittest.mock import patch
        base=self.root/"docs"/"trang"/"doll"
        base.mkdir(parents=True)
        def save(path,payload):
            path.write_text(json.dumps(payload),encoding="utf-8")
        save(self.study/"plan.json",dict(decision_pages={"primary.front":dict(job="doll",round=2,tab="angle")}))
        save(base/"viec.json",dict(id="doll",vong=[dict(so=2,t3="one",loai="trang",tao="2026-01-01T00:00:00Z")]))
        save(base/"vong-2.json",dict(tab=[dict(id="angle",pa=[dict(ten="Choose front"),dict(ten="Choose back")])]))
        path=base/"vong-2.tra-loi.json"
        def check(target="front",quote="Choose front"):
            return sent_reply(self.study,"one",1700000000,"primary",target,quote)
        with patch.dict(os.environ,T3CODE_THREAD_ID="one"):
            self.assertFalse(check())
            save(path,dict(gui=None,chon=dict(angle=0)))
            self.assertFalse(check())
            save(path,dict(gui=1770000000000,chon=dict(angle=0)))
            self.assertTrue(check())
            self.assertFalse(check("back"))
            self.assertFalse(check(quote="Choose back"))
            save(path,dict(gui=1770000000000,chon=dict(angle=0),loi=dict(angle="Wait for a second look")))
            self.assertFalse(check())
            save(path,dict(gui=1770000000000,chon=dict(angle=0)))
            with patch.dict(os.environ,T3CODE_THREAD_ID="another"):
                self.assertFalse(check())

    def test_short_doclab_option_requires_a_bound_submitted_view_question(self):
        from decisions import confirmed
        from unittest.mock import patch
        src=self.root/"docs/trang/selection"
        src.mkdir(parents=True)
        def save(path,data):
            path.write_text(json.dumps(data),encoding="utf8")
        question=dict(id="direction",ten="Chọn góc",pa=[dict(ten="Hình trước (khuyến nghị)"),dict(ten="Hình nghiêng")])
        page=src/"vong-1.json"
        reply=src/"vong-1.tra-loi.json"
        chose=dict(gui=1770000000000,chon=dict(direction=0))
        save(self.study/"plan.json",{"decision_pages":{"primary.front":dict(job="selection",round=1,tab="direction")}})
        save(src/"viec.json",dict(id="selection",vong=[dict(so=1,t3="local",loai="trang",tao="2026-01-01T00:00:00Z")]))
        save(page,dict(tab=[question]))
        def check(data,action="primary",target="front"):
            save(reply,data)
            return confirmed(dict(request_thread="local",started_at=1700000000),action,target,
                             "Hình trước (khuyến nghị)","Build the doll",self.study)
        with patch("decisions.authored_lines",return_value={"hình trước (khuyến nghị)"}),patch.dict(os.environ,T3CODE_THREAD_ID="local"):
            self.assertFalse(check(dict(chose,gui=None)))
            self.assertFalse(check(dict(chose,chon=dict(direction=1))))
            self.assertFalse(check(dict(chose,loi=dict(direction="Chưa chắc"))))
            self.assertFalse(check(dict(chose,chon=dict(direction="rieng"),rieng={"direction":question["pa"][0]})))
            self.assertFalse(check(chose,"source"))
            self.assertFalse(check(chose,"primary","side"))
            save(page,dict(tab=[dict(question,ten="Hình nào cần bỏ?")]))
            self.assertFalse(check(chose))
            save(page,dict(tab=[question]))
            self.assertTrue(check(chose))
            question["pa"][0]["ten"]="Hình trước"
            save(page,dict(tab=[question]))
            self.assertTrue(confirmed(dict(request_thread="local",started_at=1700000000),"primary","front",
                                      "Hình trước","Build the doll",self.study))

    def test_specific_everyday_decisions_keep_their_scope(self):
        from decisions import explicit
        for action,target,text in [
            ("omit","mouth","Ừ bỏ miệng đi"),("omit","mouth","Thôi bỏ miệng đi"),("omit","mouth","Không vẽ miệng"),
            ("accept","K2W7M","Khung K2W7M được rồi"),("accept","K2W7M","K2W7M ok"),
            ("accept","K2W7M","Bỏ qua khung K2W7M"),("primary","front","Hình trước là chuẩn"),
            ("primary","front","Lấy hình phía trước làm chuẩn")]:
            self.assertTrue(explicit(action,target,text),text)
            for variant in ("Đừng "+text,text+"?",text+" nếu được",text+" nhưng chưa duyệt"):
                self.assertFalse(explicit(action,target,variant),variant)
        self.assertFalse(explicit("primary","front","Hình trước"))
        self.assertFalse(explicit("omit","mouth","Ok"))
        self.assertFalse(explicit("accept","K2W7M","K2W7N ok"))

    def test_local_evidence_follows_a_copy_but_external_inputs_stay_external(self):
        import shutil
        from contract import files,changed
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temp:
            external=Path(temp)/"external.blend"
            model=self.root/"inside.blend"
            for path in (model,external):
                path.write_bytes(b"first")
            self.steps.note(model=str(model),run=str(self.root/"first"),files=files([external,model]))
            dest=Path(temp)/"copy"
            shutil.copytree(self.root,dest)
            moved=steps.Steps(dest/"study")
            checked=moved.notes("model")[0]
            self.assertEqual(Path(checked["model"]),dest/"inside.blend")
            self.assertEqual(Path(checked["run"]),dest/"first")
            self.assertIn(str(external.resolve()),checked["files"])
            self.assertFalse(changed(checked["files"]))
            (dest/"inside.blend").write_bytes(b"second")
            self.assertEqual(changed(checked["files"]),[str(dest/"inside.blend")])
            self.assertFalse(changed(self.steps.notes("model")[0]["files"]))
            moved.note(model=str(dest/"inside.blend"),files=files([dest/"inside.blend"]))
            self.assertEqual(len(moved.notes("model")),2)

    def test_an_old_real_study_does_not_hide_a_current_reminder(self):
        import stop_check
        import shutil
        old=self.root/"untouched"
        shutil.copytree(self.study,old/"study")
        self.put("## Task")
        self.steps.note(study=1)
        os.utime(old/"study/study.json",(1,1))
        found=stop_check.projects([("Study",str(self.study)),("Study",str(old/"study"))],time.time()-30)
        self.assertEqual([p.folder for p in found],[self.root])

    def test_residual_needs_evidence_even_after_improvement(self):
        self.assertTrue(steps.refused("Chỗ này gần giống rồi nên để vậy",True))
        self.assertTrue(steps.refused("A tiny improvement near the waist and collar",True))

    def test_repeated_review_with_part_name_changes(self):
        from workflow import Flow
        from contract import tools_key
        self.put("## Reviews\n- arms: The arms contours appear to agree on every side\n- legs: The legs contours appear to agree on every side\n")
        with self.assertRaisesRegex(ValueError,"stock review"):
            Flow(self.steps).visual(dict(run=str(self.root/"arms"),files={},seals={},tools=tools_key()))

    def test_replaced_frame_record_does_not_match_receipt(self):
        import hmac,hashlib
        self.steps.note(look={"view":{"frames":[{"identity":True}]}})
        initial=self.steps.log.read_text(encoding="utf8")
        row=json.loads(initial)
        row.pop("mark")
        row["look"]["view"]["frames"]=[]
        row["mark"]=hmac.new(self.steps.key,json.dumps(row,ensure_ascii=False,sort_keys=True).encode(),"sha256").hexdigest()[:16]
        self.steps.log.write_text(json.dumps(row),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"original evidence"):
            self.steps.looks()
        self.steps.log.write_text("",encoding="utf8")
        with self.assertRaisesRegex(ValueError,"receipt"):
            self.steps.looks()

    def test_all_23_are_exposed_before_work(self):
        states,first=self.steps.statuses()
        self.assertEqual(set(states),set(range(1,24)))
        self.assertEqual(states[1]["status"],"WORKING")
        self.assertEqual(states[2]["status"],"LOCKED")
        self.assertEqual(set(states[5]["groups"]),{f"5.{n}" for n in range(1,8)})
        self.assertIn("Step 1",first)

    def test_distinct_rows_per_view(self):
        self.steps.note(rows=[[100,300,5]],sampled=list(range(100,300,5)),view="front")
        self.steps.note(rows=[[100,300,5]],sampled=list(range(100,300,5)),view="front")
        self.steps.note(rows=[[100,300,1]],sampled=list(range(100,300)),view="left")
        self.assertEqual(self.steps.rows_read(),{"front":.2,"left":1,"back":0})

    def test_new_rows_replace_stale_runs(self):
        self.steps.note(rows=[[100,300,1]],sampled=list(range(100,300)),view="front",tools="older")
        self.assertEqual(self.steps.rows_read()["front"],0)
        self.steps.note(rows=[[100,300,5]],sampled=list(range(100,300,5)),view="front")
        self.assertEqual(self.steps.rows_read()["front"],.2)
        self.steps.note(rows=[[100,300,1]],sampled=list(range(100,300)),view="front")
        result=next(r for r in self.steps.row_evidence() if r[0]=="front")
        self.assertEqual((result[1],len(result[2])),(1,1))

    def test_v4_missing_evidence_stays_read_only(self):
        self.store(version=4)
        old=steps.Steps(self.study)
        self.assertIn("v4",old.open_step())
        with self.assertRaisesRegex(ValueError,"v4"):
            old.note(rows=[])
        self.assertFalse(old.log.exists())

    def test_current_log_always_needs_the_independent_evidence(self):
        from receipts import directory
        self.steps.note(rows=[],view="front",sampled=[])
        next(directory(self.steps.log).glob("*.json")).unlink()
        with self.assertRaisesRegex(ValueError,"receipt"):
            self.steps.notes()

    def test_verified_decision_with_a_read_only_sample_database(self):
        import sqlite3
        from unittest.mock import patch
        from decisions import confirmed
        folder=self.root/".t3"/"userdata"
        folder.mkdir(parents=True)
        db=folder/"statev2.sqlite"
        con=sqlite3.connect(db)
        try:
            con.execute("CREATE TABLE orchestration_v2_projection_messages(thread_id TEXT,role TEXT,streaming INTEGER,payload_json TEXT)")
            for source,text,extra in (("user","Chọn góc trước làm chuẩn",{}),
                    ("agent","Bỏ miệng",{}),("user","Bỏ mũi",{"senderThreadId":"other"}),
                    ("user","Ví dụ, đừng chọn như sau:\nBỏ miệng",{}),
                    ("user","Bỏ mũi\nnếu tôi xác nhận lần nữa",{}),
                    ("user","Đồng ý khung K2W7M\nBỏ tai",{}),
                    ("user","Bỏ cằm",{"createdAt":"2020-01-01T00:00:00Z"})):
                entry=dict(createdBy=source,threadId="local",text=text,createdAt="2026-01-01T00:00:00Z")
                entry.update(extra)
                con.execute("INSERT INTO orchestration_v2_projection_messages VALUES(?,?,?,?)",("local","user",0,json.dumps(entry)))
            con.commit()
        finally:
            con.close()
        before=db.read_bytes()
        with patch.object(Path,"home",return_value=self.root),patch.dict(os.environ,T3CODE_THREAD_ID="local"):
            context={"request_thread":"local","started_at":1700000000}
            self.assertTrue(confirmed(context,"primary","front","Chọn góc trước làm chuẩn","Build the doll"))
            self.assertTrue(confirmed(context,"omit","ear","Bỏ tai","Build the doll"))
            self.assertTrue(confirmed(context,"accept","K2W7M","Đồng ý khung K2W7M","Build the doll"))
            self.assertFalse(confirmed(context,"primary","back","Chọn góc trước làm chuẩn","Build the doll"))
            for key,text in (("mouth","Bỏ miệng"),("nose","Bỏ mũi"),("chin","Bỏ cằm")):
                self.assertFalse(confirmed(context,"omit",key,text,"Build the doll"))
        self.assertEqual(db.read_bytes(),before)

    def test_orthographic_conflicts_require_a_named_primary(self):
        from source_agreement import choices
        from decisions import explicit
        plan=dict(clarity={"front":"ink","back":"ink"})
        pairs=[dict(axis="x",views=["front","back"],directions=[dict(view="front",over={"ink":.04}),dict(view="back",over={"ink":.01})])]
        with self.assertRaisesRegex(ValueError,"Step 2"):
            choices(pairs,plan,explicit)
        plan["primary_views"]={"x":{"view":"front","quote":"Choose the back"}}
        with self.assertRaisesRegex(ValueError,"Step 2"):
            choices(pairs,plan,explicit)
        plan["primary_views"]["x"]["quote"]="Chọn góc trước làm chuẩn"
        self.assertEqual(choices(pairs,plan,explicit),{"x":"front"})
        self.assertEqual(choices([],plan,explicit),{})

    def test_source_metadata_and_unrelated_text(self):
        import zlib
        from source_info import signal,verify_sources
        from decisions import explicit
        path=self.root/"art.png"
        def chunk(key,data):
            return len(data).to_bytes(4,"big")+key+data+b"\0"*4
        prefix=b"\x89PNG\r\n\x1a\n"
        path.write_bytes(prefix+chunk(b"tEXt",b"Description\0Rendered by a human for the test"))
        self.assertIsNone(signal(path))
        for message in (b"Description\0I compared Midjourney prints",b"Description\0--ar 3:2 --v 7"):
            path.write_bytes(prefix+chunk(b"tEXt",message))
            self.assertIsNone(signal(path))
        path.write_bytes(prefix+chunk(b"tEXt",b"Description\0a girl character sheet --ar 3:2 --v 7 Job ID: 1234-abcd"))
        self.assertEqual(signal(path),"Midjourney job parameters")
        path.write_bytes(prefix+chunk(b"zTXt",b"parameters\0\0"+zlib.compress(b"Steps: 10, Sampler: run, CFG scale: 4, Seed: 7")))
        self.assertEqual(signal(path),"generation parameters")
        sources={"front":dict(role="measurement",generator=signal(path))}
        with self.assertRaisesRegex(ValueError,"generated guides"):
            verify_sources(sources,{},explicit)
        with self.assertRaisesRegex(ValueError,"generated guides"):
            verify_sources(sources,{"source_designs":{"front":"Choose front"}},explicit)
        verify_sources(sources,{"source_designs":{"front":"Dùng góc trước làm mẫu gốc"}},explicit)
        sources["front"]["role"]="auxiliary"
        verify_sources(sources,{},explicit)

    def test_v3_cannot_be_promoted(self):
        self.store(version=3)
        old=steps.Steps(self.study)
        self.assertIn("v3",old.open_step())
        with self.assertRaisesRegex(ValueError,"v3"):
            old.note(rows=[])
        with self.assertRaisesRegex(ValueError,"v3"):
            steps.require(self.study)
        self.assertFalse(old.log.exists())

    def test_legacy_overview_has_no_write_side_effects(self):
        self.store(version=3)
        before={p:p.stat().st_mtime_ns for p in self.root.rglob("*")}
        cmd=[sys.executable,"-B",str(SCRIPTS/"steps.py"),str(self.study),"--json","--check"]
        reply=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(reply.returncode,1)
        self.assertFalse(json.loads(reply.stdout)["verified"])
        self.assertEqual(before,{p:p.stat().st_mtime_ns for p in self.root.rglob("*")})

    def test_a_forged_line_is_rejected(self):
        self.steps.log.write_text('{"stage":"head","status":"PASSED"}\n')
        with self.assertRaisesRegex(ValueError,"not written"):
            self.steps.notes()

    def test_stored_carrier_cannot_be_a_glob(self):
        for glob in ("*","Body*","Hand.?","Hand.[LR]",""):
            self.assertFalse(steps.carried(glob,["Body","Hand.L"]))
        self.assertTrue(steps.carried("Hand",["Hand.L","Hand.R"]))

    def test_required_tutorial_index_must_exist(self):
        from unittest.mock import patch
        with patch.object(steps,"PICTURES",self.study):
            with self.assertRaisesRegex(ValueError,"tutorial index"):
                steps.sheets(7,must=True)

    def test_view_conflict_requires_both_readings(self):
        for tried in (False,True):
            self.assertTrue(steps.refused("front 1 px, back 2 px",tried))
            self.assertTrue(steps.refused("front 9 px conflicts with back 16 px",tried))
        self.assertTrue(steps.refused("this is good enough",True))
        reason="conflict arms.upper_width arms.upper_width@back sleeve turns behind the elbow here"
        row=dict(view="front",source="measured",op="length",items=["Left arm"],floor=2,
                 scale=9,pct=2,target=9,a=[1,10],b=[10,10])
        board={"arms.upper_width":row,"arms.upper_width@back":dict(row,view="back",scale=16,target=16)}
        views={n:dict(view=n,unit=.01) for n in ("front","back")}
        frame=dict(pixels=[8,8,13,13],view="front")
        result=steps.measured_conflict(reason,board,views,frame=frame)
        self.assertEqual(result["arms.upper_width@back"]["px"],16)
        self.assertIsNone(steps.refused(reason,False,conflict=result))
        self.assertTrue(steps.refused(reason,False,identity=True,conflict=result))
        self.assertTrue(steps.refused(reason,True,identity=True,conflict=result))
        self.assertIsNone(steps.measured_conflict(reason,board,views,item="Right arm"))
        self.assertIsNone(steps.measured_conflict(reason,board,views,frame=dict(frame,pixels=[50,70,80,95])))
        views["back"]["unit"]=.005
        self.assertIsNone(steps.measured_conflict(reason,board,views,frame=frame))
        self.assertTrue(steps.refused("user: I approve this eye",False,identity=True))
        self.assertIsNone(steps.refused("user: I approve this eye",False,identity=True,decisions={"I approve this eye"}))

    def test_face_frames_cannot_close_with_made_up_differences(self):
        name="front.png"
        code,frame=steps.fresh_code(),steps.fresh_code()
        self.steps.note(look={name:dict(seal=steps.seal(name,code),frames=[
            dict(seal=steps.seal(name+" 1",frame),identity=True,tried=True)],items=[],tried=True)})
        for why in ("front 1 px, back 2 px","the color is still different around this eye",
                    "user: please leave it this way"):
            self.put(f"## Look {name}\ncode: {code}\n- {frame}: small color difference here -> stays: {why}\n")
            self.assertTrue(self.steps.looked()["refused"])
            self.assertFalse(self.steps.looked()["stays"])

    def test_measurement_citation_is_for_the_named_feature(self):
        from contract import create
        create(self.study/"plan.json",{"profile":"human","items":{"Left":{"feature":"eye","part":"skull"}}})
        self.steps.note(stage="colors",results={k:{"passed":True,"items":["Right" if k.endswith("@other") else "Left"]} for k in ("skull.width","skull.eye_width@front","skull.eye_width@other")})
        self.assertFalse(self.steps.valid_measure("Left","skull.width","checked skull.width the jaw is slim"))
        self.assertTrue(self.steps.valid_measure("Left","skull.eye_width@front","checked skull.eye_width@front upper lid is curved"))
        self.assertFalse(self.steps.valid_measure("Left","skull.eye_width@back","checked skull.eye_width@back upper lid is curved"))

        self.assertFalse(self.steps.valid_measure("Left","skull.eye_width@other","checked skull.eye_width@other upper lid is curved"))

    def test_generic_visual_review_cannot_pass(self):
        from workflow import Flow,Pending
        from contract import tools_key
        entry=dict(run=str(self.root/"assembly"),seals={},files={},tools=tools_key())
        self.put("## Reviews\n- assembly: it is all fine here -> shown, test fixture\n")
        with self.assertRaisesRegex(Pending,"measured result"):
            Flow(self.steps).visual(entry,True)

    def test_review_vocabulary_is_advisory_in_both_languages(self):
        from workflow import Flow
        from contract import tools_key
        from decisions import grounded_review
        entry=dict(run=str(self.root/"assembly"),seals={},files={},tools=tools_key())
        self.put("## Reviews\n- assembly: Blue bananas sing quietly under seven wooden clouds -> shown, test data\n")
        flow=Flow(self.steps)
        flow.visual(entry,True)
        self.assertIn("assembly",flow.warnings)
        self.assertFalse(grounded_review("Mây bay trên những cây chuối xanh",{}))
        self.assertTrue(grounded_review("Đường viền cổ tay trái hẹp hơn phần khuỷu",{}))
        self.assertTrue(grounded_review("Antennae protrude above the raised shell",{"items":{"Antennae":{}}}))

    def test_all_view_paths_required_for_a_single_eye(self):
        plan={"profile":"human","items":{"Eye":{"part":"head","feature":"eye","mode":"mesh",
              "views":{"front":["lower","upper"],"side":["arc"],"back":{"hidden":"covered by the skull"}}}}}
        def entry(v,*lines):
            return dict(source="traced",view=v,items=["Eye"],passed=True,paths={n:{} for n in lines})
        results={"head.trace@1-1":entry("front","lower","upper")}
        valid=lambda:self.steps.valid_measure("Eye","head.trace@1-1","checked head.trace@1-1 both curved lids follow the original",plan,results)
        self.assertFalse(valid())
        results["head.trace@2-1"]=entry("side","arc")
        self.assertTrue(valid())
        results["head.trace@1-1"]=entry("front","lower")
        self.assertFalse(valid())
        results["head.trace@1-1"]=entry("front","lower","upper")
        results["head.trace@2-1"]["awaiting_assembly"]=5
        self.assertFalse(valid())

    def test_occlusion_explanation_is_only_for_covered_parts(self):
        from contract import create
        create(self.study/"plan.json",{"items":{"Crown":{"mode":"hidden","views":{"front":{"hidden":"covered by the cap"}}},
                                               "Eye":{"mode":"mesh","views":{"front":["upper"]}}}})
        report="hidden upper skull fits under the rounded brown cap"
        self.assertTrue(self.steps.valid_hidden("Crown",report))
        self.assertFalse(self.steps.valid_hidden("Eye",report))
        self.assertFalse(self.steps.valid_hidden("Crown","hidden under cap"))

    def test_confirmations_are_per_image(self):
        self.ran("sample")
        record=self.steps.notes()[-1]
        self.put("## Runs\n- sample: HHHKK\n")
        self.assertEqual(self.steps.not_opened(record),["turned.png"])
        self.put("## Runs\n- sample: HHHKK KKKHH\n")
        self.assertFalse(self.steps.not_opened(record))

    def test_duplicate_run_folder_names_are_rejected(self):
        self.ran("sample")
        with self.assertRaisesRegex(ValueError,"uniquely"):
            self.steps.new_run(self.root/"another"/"SAMPLE")

    def test_overlay_alone_cannot_approve_a_unit(self):
        self.steps.note(overlay=["Eye","Body"],run="overlay",seals={})
        from workflow import Flow
        with self.assertRaisesRegex(ValueError,"stage_check"):
            Flow(self.steps).cycle("head")

    def test_pending_revision_revokes_acceptance(self):
        self.steps.note(stage="prop",geometry={"prop":"one"},cameras={"front":"a"})
        self.steps.note(begin="prop")
        from workflow import Flow
        with self.assertRaisesRegex(ValueError,"active revision"):
            Flow(self.steps).cycle("prop")

    def test_unchanged_named_item_does_not_save_stale_files(self):
        from workflow import safe
        from contract import files
        path=self.root/"Hat.blend"
        path.write_bytes(b"first revision")
        record={"files":files([path])}
        safe(record)
        path.write_bytes(b"second revision")
        with self.assertRaisesRegex(ValueError,"Changed"):
            safe(record)

    def test_same_outline_does_not_count_as_a_repair(self):
        for i in range(2):
            self.steps.note(outline={"front":.9},geometry={"head":str(i)},key="a",cameras={"front":"a"})
        self.assertFalse(self.steps.outline_tried("front",.9))
        self.assertFalse(self.steps.outline_tried("front",.8))
        self.assertTrue(self.steps.outline_tried("front",.91))

    def test_front_axis_only_changes_the_front_projection(self):
        from contract import source_keys
        path=self.root/"views.json"
        (self.root/"image.png").write_bytes(b"unchanged reference content")
        views=[dict(name=v,view=v,sheet=dict(axis_x=40,top_y=20),image="image.png") for v in ("front","back")]
        path.write_text(json.dumps(views))
        first=source_keys(path)
        pixels=source_keys(path,pixels_only=True)
        views[0]["sheet"]["axis_x"]+=4
        path.write_text(json.dumps(views))
        second=source_keys(path)
        self.assertEqual(pixels,source_keys(path,pixels_only=True))
        self.assertEqual(first["back"],second["back"])
        self.assertNotEqual(first["front"],second["front"])
        views[0]["sheet"]["top_y"]+=3
        path.write_text(json.dumps(views))
        self.assertNotEqual(pixels,source_keys(path,pixels_only=True))

    def test_existing_file_alone_cannot_prove_finish(self):
        from finish import final_states,init_finish
        (self.root/"finish.md").write_text("14 -> existing.txt")
        (self.root/"existing.txt").write_text("ready")
        init_finish(self.root)
        cfg=self.root/"finish.json"
        data=json.loads(cfg.read_text())
        data["requested"]=[14]
        cfg.write_text(json.dumps(data))
        state=final_states(self.root)
        self.assertEqual(state[14]["status"],"FAILED")
        self.assertEqual(state[23]["status"],"LOCKED")


from contract import initial_plan,validate_scope,validate_inventory,part_dependencies,ownership
from metrology import compare_value,validate_board,ref_bounds,templates,catalog


class Contract(unittest.TestCase):
    def setUp(self):
        self.plan=initial_plan(["front"])
        self.plan.update(profile="nonhuman",basis="An angular one-eyed machine with a pedestal",
                         nonhuman_evidence="A flat rectangular display replaces the human head",
                         parts={"display":"head","stand":"body"},clarity={"front":"ink"},
                         absent={g:"The rigid mechanical assembly has no such part" for g in ("face","hair","clothes","accessories")},
                         items={k:{"group":group,"part":k,"mode":"mesh","feature":k,"views":{"front":[k]}}
                                for k,group in (("display","head"),("stand","body"))},silhouette={"front":["rim"]})
        self.views={"front":{"view":"front","unit":.01,"ground_y":200,"curves":{
            k:dict(group=group,item=k,pixels=[[10,y],[90,y],[90,y+80],[10,y+80],[10,y]],origin="original")
            for k,group,y in (("display","head",20),("stand","body",100))}}}
        self.table,self.obs=templates(self.plan)
        for k in self.obs:
            count,box=ref_bounds(self.plan,self.views,k,"front")
            self.obs[k]=dict(count={"front":count},bounds={"front":box},shape=k+" has right angled corners",
                            relief="flat raised front surface",hidden="only one side visible",asymmetry="two equal widths",
                            turn="look at the rear",surface="machined aluminum with paint")
        for key,r in self.table.items():
            k,prop=key.split(".")
            y=20 if k=="display" else 100
            if prop=="depth":
                r.update(source="unknown",why="No side view of the pedestal")
            else:
                r.update(source="measured",lines=[k],view="front",a=[10,y],b=[10,y+80] if prop=="height" else [90,y])
        self.fig={"front":{"px":[10,20,90,180]}}

    def board(self):
        return validate_board(self.plan,self.views,self.fig,self.table,self.obs)

    def inventory(self):
        return validate_inventory(self.plan,["display","stand"],self.fig)

    def test_pin_must_match_the_item_and_visible_view(self):
        from contract import visibility_pins
        from metrology import pin_on_traces
        item=dict(mode="mesh",feature="eye",group="face",views={"front":["lid"],"back":{"hidden":"skull"}})
        for val in ({},{"front":[[1]]},{"front":[[10,12]],"back":[[10,12]]}):
            with self.assertRaisesRegex(ValueError,"visible_at"):
                visibility_pins("Eye",{**item,"visible_at":val})
        a=dict(closed=True,pixels=[[0,0],[12,0],[12,12],[0,12],[0,0]])
        b=dict(closed=True,pixels=[[30,0],[42,0],[42,12],[30,12],[30,0]])
        self.assertTrue(pin_on_traces([6,6],[a,b],1))
        self.assertTrue(pin_on_traces([36,6],[a,b],1))
        self.assertFalse(pin_on_traces([21,6],[a,b],1))
        self.assertFalse(pin_on_traces([6,88],[a,b],1))
        self.assertTrue(pin_on_traces([6,6],[dict(closed=False,pixels=[[0,0],[12,0],[12,12]])],1))

    def test_unseen_cannot_be_a_stock_phrase_on_a_visible_part(self):
        from metrology import unobserved
        fields=("stand.height","stand.width")
        out={k:dict(part="stand",name=k.split(".")[1],source="unknown") for k in fields}
        table={k:dict(why="The sleeve edge hides this shoulder landmark") for k in fields}
        with self.assertRaisesRegex(ValueError,"visible item"):
            unobserved(self.plan,self.views,self.fig,table,out)
        for row in table.values():
            row.update(view="front",item="display",unseen="covered")
        with self.assertRaisesRegex(ValueError,"same generic reason"):
            unobserved(self.plan,self.views,self.fig,table,out)

    def test_missing_human_regions_need_visible_neighbors(self):
        from contract import confirmed_absence
        self.plan["absent"]["hands"]="The artist drew nothing at all"
        self.assertFalse(confirmed_absence(self.plan,"hands",self.views))
        self.plan["absence_views"]={"hands":{"front":dict(item="stand",observed="Both rounded wrist ends stop at the cuff")}}
        self.assertTrue(confirmed_absence(self.plan,"hands",self.views))
        self.assertFalse(confirmed_absence(self.plan,"hands",["front","back"]))

    def test_matching_hand_requires_the_other_side_or_real_evidence(self):
        from contract import paired_inventory
        hand={"feature":"hand","part":"palms","mode":"mesh","views":{"front":["mitten"]}}
        wrist={"feature":"wrist","part":"sleeve","mode":"mesh","views":{"front":["right"]}}
        plan=dict(profile="human",items={"Bàn tay trái":hand,"Wrist.R":wrist},parts={"palms":"hands","sleeve":"arms"},absent={})
        with self.assertRaisesRegex(ValueError,"right_hand"):
            paired_inventory(plan,self.fig)
        plan["items"]["Glove.R"]={**hand,"mode":"hidden","views":{"front":{"hidden":"behind the red bag"}}}
        paired_inventory(plan,self.fig)
        del plan["items"]["Glove.R"]
        plan["absent"]["right_hand"]="The right arm ends at an open cuff"
        plan["absence_views"]={"right_hand":{"front":{"item":"Wrist.R","observed":"The right wrist ends at a smooth cap"}}}
        paired_inventory(plan,self.fig)
        plan["items"]["Wrist.R"]["side"]="left"
        with self.assertRaisesRegex(ValueError,"right_hand"):
            paired_inventory(plan,self.fig)

    def test_body_role_does_not_hide_pairs_of_humanoid_appendages(self):
        from contract import validate_inventory
        import copy
        plan=copy.deepcopy(self.plan)
        plan["absent"].pop("face",None)
        for name in ("eye","nose","jaw","chin"):
            plan["items"][name]=dict(part="display",group="face",feature=name,mode="mesh",views={"front":[name]})
        plan["items"]["eye"]["visible_at"]={"front":[[40,60]]}
        for index,feature in enumerate(("peg","peg","knob","knob","post","post")):
            name="member"+str(index)
            plan["items"][name]=dict(part="stand",group="body",feature=feature,mode="mesh",views={"front":[name]})
        with self.assertRaisesRegex(ValueError,"humanoid"):
            validate_inventory(plan,list(plan["items"]),self.fig)
        # Repeated paw-like parts and a simple animal face do not settle anatomy.
        quadruped=copy.deepcopy(plan)
        quadruped["items"].pop("jaw")
        quadruped["items"].pop("chin")
        quadruped["items"]["mouth"]=dict(part="display",group="face",feature="mouth",mode="mesh",views={"front":["lip"]})
        validate_inventory(quadruped,list(quadruped["items"]),self.fig)
        for name,row in plan["items"].items():
            if name.startswith("member"):
                row["feature"]=name
        with self.assertRaisesRegex(ValueError,"humanoid"):
            validate_inventory(plan,list(plan["items"]),self.fig)
        validate_inventory(self.plan,list(self.plan["items"]),self.fig)

    def test_paired_animals_and_jointed_robot_can_have_a_face(self):
        import copy
        for lower,body in [(("nose","mouth"),("leg","leg","tail")),
                           (("jaw","nose","mouth"),("front leg","hind leg","tail")),
                           (("jaw","nose","mouth","chin"),("front leg","hind leg","paw","tail")),
                           (("jaw","nose","mouth","chin"),("wing","foot","feather","tail")),
                           (("mouth","nose"),("wing","foot")),
                           (("jaw","mouth"),("arm","hand","leg","foot"))]:
            plan=copy.deepcopy(self.plan)
            plan["absent"].pop("face")
            for feature in ("eye","iris","ear",*lower):
                plan["items"][feature]=dict(part="display",group="face",mode="mesh",feature=feature,
                                              views={"front":[feature]},visible_at={"front":[[41,51]]})
            for n,feature in enumerate(body):
                for side in ("Left","Right"):
                    name=f"{side} {feature} {n}"
                    plan["items"][name]=dict(part="stand",group="body",mode="mesh",feature=feature,views={"front":[name]})
            validate_inventory(plan,list(plan["items"]),self.fig)

    def test_unrelated_neighbor_cannot_erase_a_structural_profile(self):
        from contract import confirmed_absence
        views={"front":{"view":"front"},"left":{"view":"side_pos_x"}}
        eye=dict(part="face",feature="eye",mode="mesh",views={v:["eye"] for v in views})
        plan=dict(profile="human",items={"Eye":eye},parts={"face":"head"},absent={},absence_views={})
        for key in ("jaw","nose","chin"):
            plan["absent"][key]="The skin below this eye has no line"
            plan["absence_views"][key]={v:dict(item="Eye",observed="No separate ink line beside the eye") for v in views}
            self.assertFalse(confirmed_absence(plan,key,views))
            plan["absent"][key]="user: Omit "+key
            self.assertTrue(confirmed_absence(plan,key,views))

    def test_effective_owners_and_join_scopes(self):
        from contract import region_bindings,join_inputs,border_inputs
        from copy import deepcopy
        plan={"region_owners":{},"joins":[dict(outer="Cuff",inner="Hand",kind="opening",contact="abc",
              why="The cuff meets the wrist along the opening")]}
        views={"front":{"audit":{"regions":{"4":dict(automatic="Eye",eligible=["Eye","Iris"],item="Eye")}}}}
        auto=region_bindings(plan,views)
        plan["region_owners"]={"front":{"4":"Eye"}}
        self.assertEqual(region_bindings(plan,views),auto)
        plan["region_owners"]["front"]["4"]="Iris"
        self.assertNotEqual(region_bindings(plan,views),auto)
        plan["region_owners"]["front"]["4"]="Foot"
        with self.assertRaisesRegex(ValueError,"supported owner"):
            region_bindings(plan,views)
        revised=deepcopy(plan)
        revised["joins"][0]["why"]+=" now"
        self.assertEqual(join_inputs(plan),join_inputs(revised))
        revised["joins"][0]["contact"]="different"
        self.assertNotEqual(join_inputs(plan),join_inputs(revised))
        revised["joins"][0]["why"]="okay"
        with self.assertRaisesRegex(ValueError,"reason"):
            join_inputs(revised)
        with self.assertRaisesRegex(ValueError,"lighting"):
            border_inputs({"other_borders":{"front":{"1":{"why":"OK"}}}})
        with self.assertRaisesRegex(ValueError,"other_borders"):
            border_inputs({"other_borders":[]})
        from contract import measurement_inputs
        with self.assertRaisesRegex(ValueError,"measurements"):
            measurement_inputs([])

    def test_nonhuman_has_identity_measurements(self):
        validate_scope(self.plan)
        self.inventory()
        self.assertEqual(self.board()["display.identity"]["target"],80)

    def test_hidden_crown_has_a_separate_visible_height(self):
        self.plan.update(profile="human")
        self.plan["items"]["display"]["feature"]="jaw"
        self.plan["items"]["cap"]=dict(group="hair",part="cap",feature="hair",mode="mesh",views={"front":["cap"]})
        self.plan["items"]["skull"]=dict(group="head",part="display",feature="skull",mode="hidden",
                                         views={"front":{"hidden":"opaque cap covers the crown"}})
        self.plan["parts"]["cap"]="mass"
        self.views["front"]["curves"]["cap"]=dict(group="hair",item="cap",pixels=[[10,20],[10,5],[90,5],[90,20]],origin="original")
        self.obs["cap"]={**self.obs["stand"],"shape":"arched cap over the forehead","bounds":{"front":[10,5,90,20]}}
        self.table={k:dict(source="unknown",why="no uncovered surface in this view") for k in catalog(self.plan)}
        for k,n,a,b in (("display.width","display",[10,25],[90,25]),("display.jaw","display",[10,80],[90,80]),
                        ("stand.width","stand",[10,105],[90,105]),("stand.height","stand",[10,100],[10,180]),
                        ("cap.length","cap",[10,5],[10,20]),("cap.width","cap",[10,5],[90,5]),
                        ("whole.covered_height","cap display",[50,5],[50,100])):
            self.table[k]=dict(source="measured",view="front",lines=n.split(),a=a,b=b)
        for field in ("cheek","chin_length"):
            self.table["display."+field].update(view="front",item="display",unseen="no_landmark",
                     why=f"The straight sided mechanical jaw has no {field} marking on this surface")
        report=self.board()
        self.assertEqual(report["whole.covered_height"]["target"],95)
        self.assertNotIn("target",report["display.height"])
        self.table["display.height"]=dict(source="measured",view="front",lines=["display"],a=[10,20],b=[10,100])
        with self.assertRaisesRegex(ValueError,"covered crown"):
            self.board()

    def test_no_unmeasured_eye(self):
        self.table["display.identity"]=dict(source="unknown",why="not recorded in the measurements")
        with self.assertRaisesRegex(ValueError,"head landmarks"):
            self.board()

    def test_a_size_alone_cannot_close_a_part(self):
        self.table["stand.width"]=dict(source="unknown",why="not taken from the image")
        with self.assertRaisesRegex(ValueError,"second dimension"):
            self.board()

    def test_no_automatic_threshold_changes(self):
        self.table["display.width"]["tolerance"]=100
        with self.assertRaisesRegex(ValueError,"computed"):
            self.board()

    def test_no_proxy_landmark(self):
        self.views["front"]["curves"]["display"]["origin"]="generated"
        with self.assertRaisesRegex(ValueError,"original"):
            self.board()

    def test_both_anchors_must_match(self):
        self.table["display.height"]["b"]=[50,45]
        with self.assertRaisesRegex(ValueError,"off the named traces"):
            self.board()

    def test_every_row_accounted_for(self):
        self.table.pop("display.depth")
        with self.assertRaisesRegex(ValueError,"Missing"):
            self.board()

    def test_eight_answers_required(self):
        for key in list(self.obs["display"]):
            old=self.obs["display"].pop(key)
            with self.subTest(question=key),self.assertRaises(ValueError):
                self.board()
            self.obs["display"][key]=old

    def test_counts_and_bounds_measured(self):
        self.obs["display"]["count"]["front"]=2
        with self.assertRaisesRegex(ValueError,"count"):
            self.board()
        self.obs["display"]["count"]["front"]=1
        self.obs["display"]["bounds"]["front"][3]=30
        with self.assertRaisesRegex(ValueError,"bounds"):
            self.board()

    def test_resolution_floor_has_two_sides(self):
        r=dict(target=60,scale=60,pct=2,floor=2)
        for x in (57,63):
            self.assertFalse(compare_value(r,x)["passed"])
        for x in (58,62):
            self.assertTrue(compare_value(r,x)["passed"])
        self.assertTrue(compare_value(r,61)["resolution_limited"])
        with self.assertRaises(ValueError):
            compare_value(r,float("nan"))

    def test_local_face_comparison_on_six_slices(self):
        original=[70,68,66,63,60,57]
        for sample,want in (([78.2,75.5,72.7,69.5,66.2,62.6],False),([70.5,67.8,65.3,62.6,59.7,55.8],True)):
            result=[compare_value(dict(target=t,scale=70,floor=2,pct=2),a)["passed"] for t,a in zip(original,sample)]
            self.assertEqual(result,[want]*6)

    def test_anatomy_catalog(self):
        plan=dict(profile="human",parts={x:x for x in ("head","trunk","arms","hands","legs","feet","mass","layer")})
        rows=catalog(plan)
        for k in ("head.chin_tip","head.jaw","head.eye_opening","head.ear_to_chin","hands.hand_width","legs.knee_level","trunk.hip_depth","arms.upper_arm","feet.arch","whole.span","layer.clearance"):
            self.assertIn(k,rows)

    def test_omission_needs_quote(self):
        self.plan["items"]["stand"].update(mode="omit",why="I do not have enough time")
        with self.assertRaisesRegex(ValueError,"user:"):
            self.inventory()

    def test_no_path_for_visible_item_fails(self):
        self.plan["items"]["stand"]["views"]["front"]=[]
        with self.assertRaisesRegex(ValueError,"curve names"):
            self.inventory()

    def test_no_path_for_two_owners(self):
        self.plan["items"]["stand"]["views"]["front"]=["display"]
        with self.assertRaisesRegex(ValueError,"distinct path"):
            ownership(self.plan,"front")

    def test_silhouette_is_independent(self):
        self.plan["silhouette"]["front"]=[]
        with self.assertRaisesRegex(ValueError,"5.1"):
            ownership(self.plan,"front")

    def test_human_base_cannot_skip_anatomy(self):
        self.plan["profile"]="human"
        with self.assertRaisesRegex(ValueError,"separate trunk"):
            self.inventory()

    def test_hair_mass_precedes_fringe(self):
        self.plan["parts"]["bang"]="fringe"
        with self.assertRaisesRegex(ValueError,"hair mass"):
            self.inventory()

    def test_direct_dependencies_do_not_chain(self):
        plan={"parts":{"head":"head","torso":"trunk","hair":"mass","arm":"arms","hand":"hands","foot":"feet","prop":"prop"}}
        self.assertIn("hand",part_dependencies(plan,"prop"))
        self.assertNotIn("hand",part_dependencies(plan,"hair"))
        self.assertNotIn("head",part_dependencies(plan,"arm"))
        self.assertIn("head",part_dependencies(plan,"hair"))

    def test_finish_scope_is_explicit(self):
        for patch in (dict(requested=[1]),dict(requested=[15]),dict(requested=[22]),dict(topology="LOW"),
                      dict(rules={"quad_only":True,"triangles":{"Tip":{"faces":[0]}}})):
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                validate_scope({**self.plan,**patch})


if __name__=="__main__":
    unittest.main()
