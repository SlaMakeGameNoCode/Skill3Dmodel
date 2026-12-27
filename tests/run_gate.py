"""Exercise actual Blender processes against an isolated geometric target. No user projects."""
from pathlib import Path
import sys,os,json,subprocess,shutil,re,time
TESTS=Path(__file__).resolve().parent
HERE=Path(os.environ["FIXTURES"])
SKILL=Path(os.environ.get("SKILL_DIR", TESTS.parent/"skills"/"blender-character-modeling"))
S=SKILL/"scripts"
TOOLS=TESTS
B=os.environ.get("BLENDER_BIN","blender")
root=Path(sys.argv[1]).resolve()
if not root.exists() and root.parent==HERE.resolve():
    root.mkdir(parents=True)
    (root/".character-test").touch()
else:
    root.mkdir(parents=True,exist_ok=True)
study=root/"study"
src=HERE/"calibration"
form=root/"items.md"
codes=root/"codes.jsonl"
env=dict(os.environ,SKILL=str(SKILL),CODES=str(codes),PYTHONDONTWRITEBYTECODE="1")
sys.path.insert(0,str(S))
from contract import load
from steps import Steps,seal
from metrology import ref_bounds,templates

def put(p,d):
    p.write_text(json.dumps(d,indent=2,ensure_ascii=False) if not isinstance(d,str) else d,encoding="utf8")

def execute(label,cmd,expect=True,contains=None):
    t=time.time()
    r=subprocess.run(list(map(str,cmd)),text=True,encoding="utf8",errors="replace",stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=240)
    put(root/(label+".log"),r.stdout)
    print(f"{label} code={r.returncode} {time.time()-t:.1f}s",flush=True)
    if (r.returncode==0)!=expect or (contains and contains.casefold() not in r.stdout.casefold()):
        raise AssertionError(f"{cmd}\n{r.stdout[-2200:]}")
    return r.stdout

def b(label,script,*args,model=None,expect=True,contains=None):
    cmd=[B,"--background","--factory-startup","--disable-autoexec"]
    if model:
        cmd.append(model)
    return execute(label,cmd+["--python-exit-code","1","--python",TOOLS/"known_codes.py","--python",S/(script+".py"),"--",*args],expect,contains)

def status(label,n=None,complete=False):
    data=json.loads(execute(label,[sys.executable,"-B","-X","utf8",S/"steps.py",study,"--json","--check"],expect=complete))
    print(data["next"],flush=True)
    assert len(data["steps"])==23
    if n is not None:
        assert data["next"].startswith("Step "+str(n)+":"),data["next"]
    return data

def answer(picture,hashed):
    return next(c for k,c in map(json.loads,codes.read_text(encoding="utf8").splitlines()) if k==picture and seal(k,c)==hashed)

def fill_run():
    last=Steps(study).notes("run")[-1]
    name=Path(last["run"]).name
    read=" ".join(answer(name+" "+key,h) for key,h in last["seals"].items())
    txt=form.read_text(encoding="utf8")
    # Keep trailing empty paragraphs and other review headings.
    # Automated command fixtures only, never production attestations.
    messages={"curves":"The visor and badge have separate closed boundaries on the front",
              "board":"The square badge has an equal height and width within the cover",
              "rough":"The wide head seats on a narrower straight vertical post",
              "review-shell":"The inset visor is centered under the flat top ledge",
              "review-crest":"The raised top bar ends inside the left and right edges",
              "review-post":"The rectangular stem reaches the ground without tilting",
              "review-cover":"The broad collar overhangs the stem on both sides",
              "review-badge":"The small raised square stays centered on the collar",
              "layers":"The collar wraps the post below the head without hiding the badge",
              "colors":"The red foreground remains distinct from the backing on rotation",
              "final":"The reopened view retains the upper bar and visible front markings"}
    if "- "+name+":\n" in txt.split("## Reviews\n")[1].split("\n## ")[0]:
        txt=txt.replace("- "+name+":\n","- "+name+": "+messages[name]+" -> shown, test fixture\n",1)
    txt=txt.replace("- "+name+":\n","- "+name+": "+read+"\n",1)
    put(form,txt)

def initial():
    for file in ("front.png","views.json"):
        shutil.copyfile(src/file,root/file)
    b("study","study_sheet","--views",root/"views.json","--height",2,"--only-sheet","--out",study)
    status("start","1")
    b("skip","trace_sheet","--study",study,"--curves",root/"none.json","--out",root/"bad-skip",expect=False,contains="Step 1")
    plan=load(study/"plan.json")
    plan.update(profile="nonhuman",basis="Rigid monitor with an upright post and a visor",nonhuman_evidence="The head is a rectangular display with one flat optic and no human jaw",input_review="Original centered front camera and full post with a flat background",clarity={"front":"ink"},
                absent={"fringe":"A single rectangular crest with no front strands","back":"The crest is one rigid bar only","locks":"No separate locks are present here"},
                parts={"shell":"head","crest":"mass","post":"body","cover":"layer","badge":"prop"},
                silhouette={"front":["edge0"]})
    groups={"Shell":("shell","head",[4,5,6,10,15]),"Sight":("shell","face",[2]),"Crest":("crest","hair",[3]),
            "Post":("post","body",[1,13,14]),"Cover":("cover","clothes",[7,8,11,12]),"Badge":("badge","accessories",[9])}
    for name,(unit,group,ids) in groups.items():
        plan["items"][name]=dict(part=unit,group=group,mode="mesh",feature=name.lower(),views={"front":["edge"+str(i) for i in ids]})
    plan["items"]["Badge"]["visible_at"]={"front":[[128,154]]}
    plan["items"]["Sight"]["visible_at"]={"front":[[128,80]]}
    put(study/"plan.json",plan)
    put(root/"paths.json",{"front":{"edge"+str(i):{"detected":i} for i in range(16)}})
    st=Steps(study)
    txt=form.read_text(encoding="utf8")
    for key,s in {"asked":"Make the colored calibration target as an editable scene","output":"one editable Blender file","keep":"all six visible rigid solids","anatomy":"The box-shaped head rests squarely on the central post","curves":"The visor is horizontally centered above the rigid lower edge","likeness":"The straight visor remains centered with square corners and a flat base"}.items():
        txt=txt.replace(f"- {key}:\n",f"- {key}: {s}\n")
    for i,(pic,h) in enumerate(st.study["close_ups"].items()):
        desc=("- The silhouette has a clear stepped profile at the cap and waistband" if pic.startswith("outline-") else
              "\n".join(f"- {k}: visible solid attached at the front or base -> {k}" for k in groups) if i==0 else "- nothing new")
        txt=txt.replace("## "+pic+"\ncode:\n",f"## {pic}\ncode: {answer(pic,h)}\n{desc}\n")
    for key,row in st.study["sheets"].items():
        txt=txt.replace(f"- {key}:\n",f"- {key}: {answer(key,row['seal'])}\n")
    put(form,txt)
    status("inventory",4.1)
    b("sparse","measure_sheet","--study",study,"--view","front","--rows","32:287:17","--out",root/"sparse")
    fill_run()
    assert status("few",4.1)["steps"]["4"]["status"]=="FAILED"
    b("dense","measure_sheet","--study",study,"--view","front","--rows","32:287:1","--out",root/"dense")
    fill_run()
    status("rows",5)
    txt=form.read_text(encoding="utf8")
    put(form,re.sub(r"- The silhouette has.*","- nothing new",txt))
    assert status("no-outline",5)["steps"]["5"]["status"]=="FAILED"
    put(form,txt)
    bad=load(root/"paths.json")
    del bad["front"]["edge9"]
    put(root/"bad-paths.json",bad)
    b("missing","trace_sheet","--study",study,"--curves",root/"bad-paths.json","--out",root/"bad-out",expect=False,contains="missing traces")
    b("curves","trace_sheet","--study",study,"--curves",root/"paths.json","--out",root/"curves")
    fill_run()
    traced=Steps(study).notes("run")[-1]
    accepted=form.read_text(encoding="utf8")
    pin="5-7-accessories-front.png"
    code=answer("curves "+pin,traced["seals"][pin])
    put(form,accepted.replace(code,""))
    groups=status("unread-accessory",5)["steps"]["5"]["groups"]
    assert groups["5.7"]["remaining"]==[pin] and groups["5.7"]["status"]=="WORKING"
    assert all(groups[f"5.{i}"]["status"]=="PASSED" for i in range(1,7))
    put(form,accepted)
    status("traced",4.2)
    views=load(root/"curves"/"curves.json")["views"]
    table,obs=templates(plan)
    for unit in obs:
        count,box=ref_bounds(plan,views,unit,"front")
        obs[unit]=dict(shape=f"{unit} is rectangular with straight sides",count={"front":count},bounds={"front":box},relief="Flat visible plane with raised front surface",hidden="Rear surface is unseen in this projection",asymmetry="Equal left and right spans",surface="Independent solid with uniform material",turn="Inspect side depth and top contacts")
    def row(k,lines,a,b):
        table[k]=dict(view="front",source="measured",a=a,b=b,lines=["edge"+str(i) for i in lines])
    row("shell.width",[5,10],[74,83],[182,83])
    row("shell.height",[4,6],[128,56],[128,120])
    row("shell.identity",[2],[94,80],[162,80])
    row("crest.width",[3],[78,44],[178,44])
    row("crest.length",[3],[78,32],[78,56])
    row("post.width",[1],[88,235],[168,235])
    row("post.height",[1,13],[88,120],[88,288])
    row("cover.width",[11,12],[78,160],[178,160])
    row("cover.length",[7,8],[128,134],[128,186])
    row("badge.width",[9],[118,154],[138,154])
    row("badge.height",[9],[128,144],[128,164])
    for k,r in table.items():
        if not r.get("source"):
            table[k]=dict(source="unknown",why="Front orthographic projection hides this depth or clearance")
    put(study/"observations.json",obs)
    put(study/"measurements.json",table)
    b("board","board_check","--study",study,"--out",root/"board")
    fill_run()
    status("measured",7.0)
    assert len(list((root/"curves").glob("*.png")))==8

def make_bindings(unit):
    order=["shell","crest","post","cover","badge"]
    names={"shell":["Shell","Sight"],"crest":["Crest"],"post":["Post"],"cover":["Cover"],"badge":["Badge"]}
    measures={"shell.width":"Shell","shell.height":"Shell"}
    if unit=="blockout":
        names["shell"]=["Shell"]
        names.pop("badge")
    else:
        measures["shell.identity"]=dict(a=dict(on="Sight",pick="left"),b=dict(on="Sight",pick="right"))
        if unit in order:
            names={k:v for k,v in names.items() if order.index(k)<=order.index(unit)}
    return dict(units=names,measure=measures)

def run_stage(unit,model,label,fail=None):
    binding=root/(label+"-input.json")
    put(binding,make_bindings(unit))
    extra=["--flat","Graphic calibration solids have intentionally flat reference colors"] if unit=="colors" else []
    b(label,"stage_check","--study",study,"--stage",unit,"--bindings",binding,"--out",root/label,*extra,model=src/(model+".blend"),expect=not fail,contains=fail)
    if not fail:
        fill_run()

def rounds():
    run_stage("blockout","rough-wide-head","rough-wrong","shell.width")
    assert status("confirmed-error",7.0)["steps"]["7"]["status"]=="FAILED"
    run_stage("blockout","rough","rough")
    status("rough-done",7)
    execute("premature",[sys.executable,"-B",S/"steps.py",study,"--begin","crest"],False,"shell")
    for unit,model in [("shell","head"),("crest","hair"),("post","body"),("cover","layer"),("badge","full")]:
        execute("begin-"+unit,[sys.executable,"-B",S/"steps.py",study,"--begin",unit])
        run_stage(unit,model,"review-"+unit)
    run_stage("layers","full","layers")
    status("body-done",11)
    b("outline","outline_check","--study",study,"--out",root/"outline",model=src/"full.blend")
    st=Steps(study)
    code=answer("outline",st.notes("outline")[-1]["seal"])
    txt=form.read_text(encoding="utf8")
    txt=txt.replace("## Outline\ncode:\n- front:\n- user:",f"## Outline\ncode: {code}\n- front: the rigid corners align at all marked heights\n- user: shown, test fixture")
    put(form,txt)
    status("outline-done",12)
    run_stage("colors","full","colors")
    status("colors-done",13)

if __name__=="__main__":
    initial()
    rounds()
