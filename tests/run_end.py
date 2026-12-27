from run_gate import *

def final_high():
    b("reused-name","part_check","--study",study,"--out",root/"moved-look","--flat",model=src/"same-names-wide-eye.blend",expect=False,contains="different colored file")
    b("parts","part_check","--study",study,"--out",root/"parts","--flat",model=src/"full.blend")
    s=Steps(study)
    txt=form.read_text(encoding="utf8")
    for name,area in s.looks().items():
        key=f"## Look {name}\n"
        start=txt.index(key)+len(key)
        end=txt.find("## ",start)
        end=end if end!=-1 else len(txt)
        sec=txt[start:end].replace("code:\n",f"code: {answer(name,area['seal'])}\n")
        for item in area["items"]:
            reply="good straight loops with distinct rectangular corners" if area["wire"] else "same"
            if item=="stains, gaps and the rest": reply=f"clear the visible panel edges remain separate in {name}"
            if item=="Sight": reply="checked shell.identity the raised rectangular optic stays centered"
            if item=="Shell": reply="checked shell.width the outer monitor stays centered over the column"
            sec=sec.replace(f"- {item}:\n",f"- {item}: {reply}\n")
        if area["frames"]:
            raise AssertionError(f"Review unexpected frame {name} {area['frames']}")
        txt=txt[:start]+sec+txt[end:]
    put(form,txt)
    assert not Steps(study).looked()["refused"]
    put(form,txt.replace("stains, gaps and the rest: clear the visible panel edges remain separate in ","stains, gaps and the rest: same "))
    assert Steps(study).looked()["refused"]
    put(form,txt)
    status("looked",13)
    b("deliver","deliver","--study",study,"--out",root/"final","--save",root/"asset.blend","--explain","colors=The target is a flat reference of colored rigid components",model=src/"full.blend")
    status("waiting-final-views",22)
    fill_run()
    assert status("complete",complete=True)["ready"]
    path=root/"asset.blend"
    raw=path.read_bytes()
    path.write_bytes(raw+b"altered")
    status("stale-delivery",13)
    path.write_bytes(raw)
    data=load(root/"final"/"reopened.json")
    old=(root/"final"/"reopened.json").read_bytes()
    put(root/"final"/"reopened.json",{})
    status("wrong-reopen",23)
    (root/"final"/"reopened.json").write_bytes(old)
    assert status("restored",complete=True)["ready"]
    copy=HERE/"copied-high"
    shutil.copytree(root,copy)
    command=[sys.executable,"-B",S/"steps.py",copy/"study","--json","--check"]
    assert json.loads(execute("copied-high-ok",command))["ready"]
    (copy/"asset.blend").write_bytes(raw+b"replaced")
    assert json.loads(execute("copied-high-altered",command,False))["steps"]["13"]["status"]=="FAILED"
    assert status("original-intact",complete=True)["ready"]
    saved_text=form.read_bytes()
    put(form,form.read_text(encoding="utf8").replace("as an editable scene\n","as an editable scene.\n"))
    assert saved_text!=form.read_bytes()
    assert status("punctuation",complete=True)["ready"]
    form.write_bytes(saved_text)
    obs_path=study/"observations.json"
    saved_obs=obs_path.read_bytes()
    observations=load(obs_path)
    observations["shell"]["shape"]+="."
    put(obs_path,observations)
    assert status("observation-typo",complete=True)["ready"]
    observations["shell"]["bounds"]["front"][0]+=12
    put(obs_path,observations)
    status("moved-observation","4.2")
    obs_path.write_bytes(saved_obs)
    assert status("observation-restored",complete=True)["ready"]
    plan_path=study/"plan.json"
    saved_plan=plan_path.read_bytes()
    measured=study/"measurements.json"
    saved_table=measured.read_bytes()
    notes=load(measured)
    key=next(k for k,row in notes.items() if row["source"]=="unknown")
    notes[key]["why"]+=" here"
    put(measured,notes)
    assert status("note-typo",complete=True)["ready"]
    notes[key]["why"]="fine"
    put(measured,notes)
    status("no-real-reason","4.2")
    measured.write_bytes(saved_table)
    plan=load(plan_path)
    patches=load(root/"curves"/"curves.json")["views"]["front"]["audit"]["regions"]
    patch,owner=next((k,row["item"]) for k,row in patches.items() if row["item"])
    plan["region_owners"]={"front":{patch:owner}}
    put(plan_path,plan)
    assert status("same-owner",complete=True)["ready"]
    plan["region_owners"]["front"][patch]="Nonexistent"
    put(plan_path,plan)
    status("invalid-owner",5)
    plan_path.write_bytes(saved_plan)
    plan=load(plan_path)
    plan["items"]["Badge"]["visible_at"]["front"][0][0]+=1
    put(plan_path,plan)
    status("changed-pin",10)
    plan_path.write_bytes(saved_plan)
    assert status("pin-restored",complete=True)["ready"]
    plan=load(plan_path)
    plan["exports"]=["character.glb"]
    put(plan_path,plan)
    status("added-export",22)
    plan_path.write_bytes(saved_plan)
    assert status("scope-restored",complete=True)["ready"]
    view_path=root/"views.json"
    original=view_path.read_bytes()
    views=load(view_path)
    views[0]["sheet"]["axis_x"]+=4
    put(view_path,views)
    status("changed-axis","7.0")
    views[0]["sheet"]["top_y"]-=3
    put(view_path,views)
    status("changed-scale",2)
    view_path.write_bytes(original)
    assert status("restored-again",complete=True)["ready"]
    execute("revise-badge",[sys.executable,"-B",S/"steps.py",study,"--begin","badge"])
    status("active-revision",10)
    print("HIGH WORKFLOW PASS")
if __name__=="__main__":
    final_high()
