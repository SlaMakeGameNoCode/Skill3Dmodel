"""Derived state for v5. No status flag in a project file grants access to a later stage."""
from collections import defaultdict
from pathlib import Path
import re

from contract import (FLOORS, ROLES, changed, digest, files, hash_file, load, names_of, parts_of,
                      part_dependencies, source_keys, tools_key, valid_text, validate_inventory, validate_scope)
from contract import border_inputs, join_inputs, measurement_inputs, region_bindings
from metrology import templates

LABELS=("Subject","Inputs","Inventory","Measurements","Contours","Identity curves","Blockout and head","Hair",
        "Body","Clothes and accessories","Outline","Color","Compare and deliver HIGH","LOW budget","Topology","Cage",
        "Deformation","Normals","UVs","Game triangles","Texture","Final views","Reopen and reimport")
ORDER=("1","2","3","4.1","5","6","4.2","7.0","7","8","9","10","11","12","13")
REVIEW="Reviews"
STRUCTURE="Structure"
IDENTITY="Identity"


class Pending(ValueError):
    pass


def need(ok, why):
    if not ok:
        raise Pending(why)


def safe(entry):
    if not entry:
        raise Pending("no evidence")
    if entry.get("errors"):
        raise ValueError(" | ".join(entry["errors"][:6]))
    stale=changed(entry.get("files",{}))
    if stale:
        raise ValueError(f"Changed or missing evidence {stale[0]}. Repeat this check")


def is_shown(text):
    return text.casefold().startswith(("shown ", "shown,", "user:")) and valid_text(text, 2)


def reasons(steps, end, include=True):
    try:
        flow=Flow(steps)
        for key in ORDER[:ORDER.index(end)+int(include)]:
            flow.check(key)
        return []
    except (KeyError,TypeError,ValueError,OSError,IndexError) as e:
        return [f"Step {locals().get('key', '1')}: {e}"]


class Flow:
    def __init__(self,steps):
        import steps as api
        self.api,self.s=api,steps
        self.folder=steps.folder
        self.sections=api.read_items(steps.items)
        self.plan=load(self.folder/"plan.json") if (self.folder/"plan.json").is_file() else {}
        self.records=steps.notes()
        self.latest={}
        self.scene={}
        self.pending=set()
        for entry in self.records:
            if "begin" in entry:
                self.pending.add(entry["begin"])
            for k in ("head","outline","look","delivered","curves","board"):
                if k in entry:
                    self.latest["anatomy" if k=="head" else k]=entry
            if "stage" in entry:
                self.latest[entry["stage"]]=entry
                self.pending.discard(entry["stage"])
            if "geometry" in entry and entry.get("stage")!="blockout":
                self.scene={"geometry":{**self.scene.get("geometry",{}),**entry["geometry"]},"cameras":entry["cameras"]}
        self.state={}
        self.viewkeys=steps.study.get("sources",{})
        self._calibration=None
        self.toolkey=tools_key()
        self._verified=set()
        self._trace_views=None
        self.warnings={}

    def verify(self,record):
        if id(record) in self._verified:
            return
        safe(record)
        if record.get("tools")!=self.toolkey:
            raise ValueError("Tool version changed. Re-run the check with the current scripts")
        self._verified.add(id(record))

    def reference_key(self):
        # Only facts that change pixel paths or their group assignments revoke the traces.
        plan=self.plan
        mapped={k:(v.get("group"),v.get("views")) for k,v in plan.get("items",{}).items()}
        return digest([self.viewkeys,self.s.study["height"],plan.get("clarity"),plan.get("profile"),
                       plan.get("silhouette"),mapped,border_inputs(plan)])

    def trace_views(self):
        if self._trace_views is None:
            self._trace_views=load(Path(self.latest["curves"]["run"])/"curves.json")["views"]
        return self._trace_views

    def owners(self):
        return region_bindings(self.plan,self.trace_views())

    def assembly_key(self):
        # Moving an inspection pin, changing a contact, or naming a new layer join
        # requires a fresh assembly check, never another contour review.
        return digest([self.model_key(),self.plan.get("contacts"),join_inputs(self.plan),self.owners(),
                       {name:(e.get("visible_at"),e.get("sheer")) for name,e in self.plan["items"].items()}])

    def measurement_key(self):
        semantics=[(name,e.get("part"),e.get("feature"),e.get("mode")) for name,e in self.plan["items"].items()]
        return digest([self.reference_key(),list(self.plan["parts"].items()),semantics,
                       self.latest["curves"]["trace_hash"],measurement_inputs(load(self.folder/"measurements.json")),
                       self.observed_geometry(),self.plan.get("primary_views")])

    def observed_geometry(self):
        # Wording is revalidated on each check. Only counts and boxes affect geometry.
        answers=load(self.folder/"observations.json")
        return {k:[row.get("bounds"),row.get("count")] for k,row in answers.items()}

    def model_key(self):
        return digest([self.measurement_key(),self.latest["board"]["table_hash"],self.latest["blockout"]["geometry"]])

    def visual(self,entry,show=False):
        self.verify(entry)
        retained=entry.get("retained_from")
        if retained:
            earlier=next((p for p in self.records if p.get("run")==retained),None)
            if earlier is None or earlier.get("stage")!=entry["stage"] or self.records.index(earlier)>=self.records.index(entry):
                raise ValueError("Missing earlier camera evidence. Re-run all views")
            self.visual(earlier,show)
        if self.s.not_opened(entry):
            raise Pending(self.s.to_open(entry))
        run=Path(entry["run"]).name
        rows=self.sections.get(REVIEW,{}).get("items",[])
        answered={self.api.name_of(t):(t.partition(":")[2].strip(),m) for t,m in rows}
        said,shown=answered.get(run,("",""))
        from decisions import grounded_review,observation,review_signature
        need(observation(said),f"Under Reviews describe the measured result, actual shape and the turned view of {run}")
        if show:
            need(is_shown(shown),f"Embed {entry['run']} pictures in chat now. Record -> shown, no answer yet or -> user: their reply under Reviews")
        signature=review_signature(said,self.plan,answered)
        if any(review_signature(t,self.plan,answered)==signature for key,(t,_) in answered.items() if key!=run and t.strip()):
            raise ValueError(f"Describe this particular view for {run}. Substituting a part name in a stock review is not evidence")
        if not grounded_review(said,self.plan):
            self.warnings[run]=f"{run}: wording check inconclusive. Verify the observation against the actual pictures"

    def task(self):
        need(not self.s.answers("Task",self.api.ASKED,1)[1],f"Write the request, output and preservation requirements under Task in {self.s.items}")
        need(self.plan.get("profile"),f"Complete profile, basis and requested outputs in {self.folder/'plan.json'}")
        validate_scope(self.plan)

    def inputs(self):
        if self.s.study.get("version")!=self.api.VERSION:
            raise ValueError("Legacy study. See workflow.md, migration")
        if not all(self.s.study.get(k) for k in ("receipts","comparison","provenance")):
            raise ValueError("Missing original source evidence for this study. Run study_sheet.py in a fresh folder")
        from evidence_paths import local_files
        for p in changed(local_files(self.s.study["evidence"],self.s.study.get("project_root"),self.s.items.parent)):
            raise ValueError(f"Study evidence changed: {p}. Refresh into a new directory")
        keys=source_keys(self.s.views,pixels_only="calibration" in self.s.study,original=self.s.study.get("project_root"))
        bad={k for k in keys.keys()|self.viewkeys.keys() if keys.get(k)!=self.viewkeys.get(k)}
        if bad:
            raise ValueError(f"Source, calibration or mask changed in {sorted(bad)}. Refresh these views in a new study")
        if set(self.plan.get("clarity",{}))!=set(self.s.study["figures"]) or any(v not in FLOORS for v in self.plan["clarity"].values()):
            raise ValueError("Choose clear, ink or soft for each view")
        if self.s.study.get("provenance"):
            from source_info import verify_sources
            verify_sources(load(self.folder/self.s.study["provenance"]),self.plan,self.s.approved)
        if self.s.study.get("comparison"):
            from source_agreement import choices
            pairs=load(self.folder/self.s.study["comparison"])
            if choices(pairs,self.plan,self.s.approved) and self.calibration()!=self.s.study["calibration"]:
                raise ValueError("Registration changed after a primary view decision. Refresh the source comparison before using any local allowance")
        need(valid_text(self.plan.get("input_review"),5),"In input_review confirm the source, crop, pose, camera, scale and any missing or auxiliary pictures")

    def listed_items(self):
        return [self.api.name_of(t) for data in self.s.seen().values() for t,_ in data["items"] if not self.api.repeats(t)]

    def inventory(self):
        for pic,own in self.s.study["close_ups"].items():
            if pic.startswith("outline-"):
                continue
            section=self.sections.get(pic,{})
            need(section.get("items") and section.get("code"),f"Open {self.folder/pic} and record the code and items")
            if self.api.seal(pic,section["code"])!=own:
                raise ValueError(f"Incorrect code for {pic}")
            for text,_ in section["items"]:
                if not self.api.repeats(text) and not valid_text(text.partition(":")[2]):
                    raise ValueError(f"{pic}: describe each item's attachment and what lies beneath it")
        names=self.listed_items()
        need(names and self.plan.get("items"),"List the actual items. Use steps.py STUDY --templates to prepare their map")
        validate_inventory(self.plan,names,self.s.study["figures"])
        claims=[(k,why) for k,why in self.plan["absent"].items() if isinstance(why,str) and why.casefold().startswith("user:")]
        claims.extend((n,i["why"]) for n,i in self.plan["items"].items() if i["mode"]=="omit")
        for label,claim in claims:
            quote=claim.partition(":")[2].strip()
            if not self.s.approved("omit",label,quote):
                from decisions import example
                raise ValueError(f"{label}: the request is not permission to skip a feature. Restore it or cite a separate verified reply naming this omission, e.g. {example('omit',label)}")
        for own in self.s.seen().values():
            for text,made in own["items"]:
                if self.api.repeats(text):
                    continue
                item=self.plan["items"][self.api.name_of(text)]
                if made.startswith("left out") and (item["mode"]!="omit" or made.partition(":")[2].strip()!=item["why"]):
                    raise ValueError(f"Unapproved omission of {self.api.name_of(text)}")
                if made=="texture" and item["mode"]!="paint":
                    raise ValueError(f"Cannot silently change {self.api.name_of(text)} to paint")

    def rows(self):
        for v,share,rows in self.s.row_evidence(self.records,self.toolkey):
            lo,hi=self.s.study["figures"][v]["px"][1::2]
            need(rows,f"Read every row of {v} with measure_sheet.py --rows {lo}:{hi-1}:1 --split 0.12")
            if share<.8:
                raise ValueError(f"{v}: only {share:.1%} distinct rows sampled. Need 80% per view. Use --rows {lo}:{hi-1}:1")
            for entry in rows:
                if entry["source"]!=self.viewkeys[v]:
                    raise ValueError(f"{v}: rows were measured on another view")
                self.verify(entry)
                if self.s.not_opened(entry):
                    raise Pending(self.s.to_open(entry))

    def contour_pictures(self):
        from contract import GROUPS
        result={}
        inventory=self.plan.get("items",{})
        if not isinstance(inventory,dict):
            inventory={}
        for i,group in enumerate(GROUPS,1):
            shown=[view for view in self.s.study["figures"] if group=="silhouette" or any(
                isinstance(item,dict) and item.get("group")==group and isinstance(item.get("views",{}),dict)
                and isinstance(item["views"].get(view),list)
                for item in inventory.values())]
            result[group]=[f"5-{i}-{group}-{view}.png" for view in shown]
        return result

    def contour_states(self,state):
        details={}
        absent=self.plan.get("absent",{})
        last=self.latest.get("curves",{})
        have=last.get("seals",{})
        current=state in ("PASSED","WORKING") and bool(have) and last.get("reference")==self.reference_key()
        unread=set(self.s.not_opened(last)) if current else set()
        for i,(group,pics) in enumerate(self.contour_pictures().items(),1):
            remaining=[p for p in pics if p not in have or p in unread] if current else pics
            checked="PASSED" if current and not remaining else state
            details[f"5.{i}"]=dict(name=group,status=checked,applicable=bool(pics),pictures=pics,remaining=remaining,
                                    absent=None if pics or not isinstance(absent,dict) else absent.get(group))
        return details

    def contours(self):
        for pic,sealed in self.s.study["close_ups"].items():
            if pic.startswith("outline-"):
                own=self.sections.get(pic,{})
                need(own.get("items") and own.get("code"),f"Open {pic}. Record its code and a specific contour observation")
                if self.api.seal(pic,own["code"])!=sealed or any(self.api.repeats(t) or not valid_text(t,4) for t,_ in own["items"]):
                    raise ValueError(f"{pic}: code and specific contour observation required. 'nothing new' is invalid")
        need("curves" in self.latest,"Render groups 5.1–5.7 using trace_sheet.py --curves paths.json. Then show the combined picture")
        last=self.latest["curves"]
        if last.get("errors"):
            raise ValueError(last["errors"][0])
        if last.get("reference")!=self.reference_key():
            raise ValueError("The inventory or source changed since tracing. Run trace_sheet.py again")
        expected={n for names in self.contour_pictures().values() for n in names}
        expected.update("combined-"+v+".png" for v in self.s.study["figures"])
        missing=expected-last["seals"].keys()
        if missing:
            raise ValueError(f"Missing contour pictures for visible groups or combined views: {sorted(missing)}")
        self.visual(last,True)
        self.owners()

    def identity_curves(self):
        data=self.latest["curves"]
        if not data.get("identity"):
            raise ValueError("The identity paths have no visible facial or nonhuman head landmarks")
        need(valid_text(self.s.said(IDENTITY).get("curves"),5),"Under Identity / curves describe the actual jaw, chin, eye, lip or creature landmarks from 5.3")

    def board(self):
        need("board" in self.latest,"Complete measurements.json and observations.json from steps.py STUDY --templates and run board_check.py")
        last=self.latest["board"]
        if last.get("key")!=self.measurement_key():
            raise ValueError("Board inputs changed. Re-run board_check.py")
        from metrology import validate_board
        validate_board(self.plan,self.trace_views(),self.s.study["figures"],
                       load(self.folder/"measurements.json"),load(self.folder/"observations.json"))
        self.visual(last)

    def calibration(self):
        if self._calibration is None:
            self._calibration=source_keys(self.s.views,original=self.s.study.get("project_root"))
        return self._calibration

    def calibrated(self,entry):
        old=entry.get("calibration",self.s.study.get("calibration",{}))
        changed=[v for v,stamp in self.calibration().items() if stamp!=old.get(v)]
        if changed:
            raise ValueError(f"{entry['stage']}: reproject the changed camera views {changed}. The original pixel traces are retained")

    def blockout(self):
        entry=self.latest.get("blockout")
        need(entry,"Save a rough full body, then run stage_check.py --stage blockout --bindings rough.json")
        if entry.get("key")!=self.measurement_key():
            raise ValueError("References changed after the blockout. Repeat the rough fit")
        self.calibrated(entry)
        self.visual(entry,True)

    def structure(self):
        human=self.plan["profile"]=="human"
        need(not self.s.before_sheets("Step 7",7),str(self.s.before_sheets("Step 7",7)))
        if human:
            need("anatomy" in self.latest,"Run head_check.py on the bald head. A nonhuman note cannot bypass human anatomy")
            entry=self.latest["anatomy"]
            self.verify(entry)
            if entry.get("key")!=self.model_key():
                raise ValueError("Anatomy check belongs to another blockout or source")
            code,bare=self.s.answers("Bald head",self.api.LOOKS)
            need(self.api.seal("head",code)==entry["seal"] and not bare and is_shown(self.s.said("Bald head").get("user","")),
                 f"Compare {entry['picture']} at 20, 40 and 60 degrees, show it and complete Bald head")
        else:
            need(valid_text(self.s.said(STRUCTURE).get("anatomy"),6),"Under Structure / anatomy describe this creature's volume, eye seats, jaw and neck attachment")

    def carriers(self,unit):
        inventory={self.api.name_of(text):label for own in self.s.seen().values() for text,label in own["items"]
                   if not self.api.repeats(text)}
        return {item:inventory.get(item,"") for item in names_of(self.plan,unit)}

    def cycle(self,unit,geometry=None,cameras=None):
        entry=self.latest.get(unit)
        need(unit not in self.pending,f"Finish the active revision for {unit} with stage_check.py --stage {unit}")
        need(entry,f"Run stage_check.py --stage {unit} on its own saved revision, then inspect every picture")
        if entry["key"]!=self.model_key():
            raise ValueError(f"{unit}: changed study, measurements or blockout")
        if entry["carriers"]!=self.carriers(unit):
            raise ValueError(f"{unit}: the named carriers changed. Recheck the actual objects")
        self.calibrated(entry)
        now=geometry if geometry is not None else self.scene.get("geometry",{})
        camera=cameras if cameras is not None else self.scene.get("cameras",{})
        stale=[k for k in part_dependencies(self.plan,unit) if entry["geometry"].get(k)!=now.get(k)]
        views=[k for k,stamp in entry["cameras"].items() if stamp!=camera.get(k)]
        if stale or views:
            raise ValueError(f"{unit}: changed geometry {sorted(stale)} or cameras {views}. Recheck this unit")
        if self.plan["parts"][unit]=="head":
            self.structure()
            if self.plan["profile"]=="human" and entry["anatomy"]!=self.latest["anatomy"]["shape"]:
                raise ValueError("Head changed since the structure check. Recheck anatomy and identity")
            need(valid_text(self.s.said(IDENTITY).get("likeness"),6),"Under Identity / likeness review the expression, eye opening, brow arch, cheeks, jaw and chin against the original")
        self.visual(entry,self.plan["parts"][unit] in ("head","mass"))

    def ready_for_unit(self,unit,live=None,cameras=None):
        if unit not in self.plan["parts"]:
            raise ValueError(f"{unit}: choose a single id from plan.json / parts")
        number=ROLES[self.plan["parts"][unit]][0]
        waiting=self.s.before_sheets(f"Step {number}",number)
        if waiting:
            raise Pending(waiting[0])
        prior=[]
        for n in range(7,11):
            for part in parts_of(self.plan,n):
                if part==unit:
                    return prior
                self.cycle(part,live,cameras)
                prior.append(part)
        raise ValueError(unit)

    def begin(self,unit):
        if waiting:=reasons(self.s,"7.0"):
            raise ValueError(waiting[0])
        prior=self.ready_for_unit(unit)
        # The immutable cursor binds this review to the part and the source observed before construction.
        self.s.note(begin=unit,key=self.model_key(),prior=prior)
        print(f"Active part: {unit}. Build just this region. Read {self.api.BUNDLED/'pictures.md'} and reopen its close-ups, traces and measures")

    def active(self,unit):
        record=next((e for e in reversed(self.records) if "begin" in e or "stage" in e),{})
        need(record.get("begin")==unit and record.get("key")==self.model_key(),
             f"Review the reference, tutorial, paths and measurements, then run steps.py STUDY --begin {unit} before building")

    def part_step(self,n):
        units=parts_of(self.plan,n)
        if units:
            sheets=self.s.before_sheets(f"Step {n}",n)
            need(not sheets,sheets[0] if sheets else "")
        for unit in units:
            self.cycle(unit)
        if n==10:
            need("layers" in self.latest,"Run stage_check.py --stage layers on the complete model")
            self.check_whole(self.latest["layers"])
            self.visual(self.latest["layers"],True)
            mapped=self.s.parts_open(self.latest["layers"]["objects"])
            if mapped:
                raise ValueError(mapped[0])

    def check_whole(self,entry):
        self.verify(entry)
        if entry.get("assembly")!=self.assembly_key():
            raise ValueError("Visibility, patch owners, garment joins or contacts changed. Recheck the assembled model")
        if entry["key"]!=self.model_key() or entry["geometry"]!=self.scene["geometry"] or entry["cameras"]!=self.scene["cameras"] or entry["cameras"]!=self.latest["blockout"]["cameras"]:
            raise ValueError("Geometry, references or camera changed. Recheck the affected units and whole-figure fit")

    def outline(self):
        need("outline" in self.latest,"Run outline_check.py on this revision and show its comparison")
        last=self.latest["outline"]
        self.check_whole(last)
        code,bare=self.s.answers("Outline",[*last["outline"],"user"])
        need(self.api.seal("outline",code)==last["seal"] and not bare and is_shown(self.s.said("Outline").get("user","")),
             f"Inspect {last['picture']}, show it and answer for each view and user under Outline")
        for text,made in self.sections.get("Leftovers",{}).get("items",[]):
            if not made or (made.lower().startswith("defer") and not text.lower().startswith("cosmetic")):
                raise ValueError(f"Resolve this critical issue and recheck: {text}")

    def colors(self):
        need("colors" in self.latest,"Run stage_check.py --stage colors on the colored build before part_check.py")
        entry=self.latest["colors"]
        self.check_whole(entry)
        self.visual(entry)

    def high(self):
        need("look" in self.latest,"Run part_check.py on the colored build")
        self.verify(self.latest["look"])
        if self.latest["look"]["sha256"]!=self.latest["colors"]["sha256"]:
            raise ValueError("Run part_check.py on the exact colored file")
        problems=self.s.before_handover()
        need(not problems,problems[0] if problems else "")
        need("delivered" in self.latest,"Run deliver.py to check the mesh, copy, and reopen HIGH")
        self.verify(self.latest["delivered"])
        if not self.s.passed() or self.latest["delivered"].get("look_key")!=self.s.look_key():
            raise ValueError("Delivery, reviewed pictures or decisions changed. Re-run delivery")

    def check(self,key):
        if key in ("7","8","9","10"):
            self.part_step(int(key))
        else:
            {"1":self.task,"2":self.inputs,"3":self.inventory,"4.1":self.rows,"5":self.contours,"6":self.identity_curves,
             "4.2":self.board,"7.0":self.blockout,"11":self.outline,"12":self.colors,"13":self.high}[key]()

    def statuses(self):
        locked=None
        details={}
        warnings={}
        for key in ORDER:
            if locked:
                details[key]=("LOCKED","needs "+locked)
                continue
            self.warnings.clear()
            try:
                self.check(key)
                details[key]=("PASSED","")
            except (ValueError,KeyError,OSError,TypeError,IndexError) as exc:
                details[key]=("WORKING" if isinstance(exc,Pending) else "FAILED",str(exc))
                locked=key
            if self.warnings:
                warnings.setdefault(int(key.split(".")[0]),{}).update(self.warnings)
        states={}
        for n in range(1,14):
            relevant=[(k,*details[k]) for k in ORDER if int(k.split(".")[0])==n]
            key,state,reason=next((r for r in relevant if r[1]!="PASSED"),relevant[-1])
            states[n]=dict(step=n,label=LABELS[n-1],status=state,reason=reason,active=key,applicable=True)
            if n in warnings:
                states[n]["warnings"]=list(warnings[n].values())
            if len(relevant)>1:
                states[n]["checks"]={k:s for k,s,_ in relevant}
            if n==5:
                states[n]["groups"]=self.contour_states(state)
            if n in (8,10) and not locked and not parts_of(self.plan,n):
                states[n]["reason"]="No matching design items. Absence documented, required fit checks retained"
        first=next((k for k in ORDER if details[k][0] in ("WORKING","FAILED")),None)
        from finish import final_states
        final=final_states(self.s.items.parent, self.s,locked)
        states.update(final)
        if first:
            return states,f"Step {first}: {details[first][1]}"
        waiting=next((r for r in final.values() if r["applicable"] and r["status"]!="PASSED"),None)
        return states,(f"Step {waiting['step']}: {waiting['reason']}" if waiting else None)
