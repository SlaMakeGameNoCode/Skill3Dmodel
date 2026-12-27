"""Finish-only Blender integration, with a LOW cage followed by game triangles and a clean re-import."""
from run_gate import *
from finish import records
from contract import hash_file

base=HERE/"mesh-cases"
def audit(n,version,name,expect=True,contains=None):
    b(name,"finish_check","--project",root,"--step",n,"--out",root/name,model=base/(version+".blend"),expect=expect,contains=contains)
    if expect:
        cfg=load(root/"finish.json")
        r=records(root)[n]
        cfg["reviews"][str(n)]={"observed":f"Fixture {n} shows crisp separate cube faces with square borders","shown":"shown, test data",
                    "codes":{key:answer(r["out"]+" "+key,c) for key,c in r["seals"].items()}}
        put(root/"finish.json",cfg)
def final(name,ok):
    return json.loads(execute(name,[sys.executable,"-B","-X","utf8",S/"steps.py",root,"--finish","--json","--check"],ok))
put(root/"empty.txt","")
put(root/"finish.md","\n".join(f"- {n}: -> empty.txt" for n in range(14,24)))
execute("init",[sys.executable,"-B",S/"steps.py",root,"--finish"])
assert not final("empty",False)["ready"]
plan=load(root/"finish.json")
plan.update(source_provenance="Existing geometric fixture supplied for finishing tests only",asked="Build production LOW and UVs and give me a GLB",basis="The geometric reference is a rigid cube with six surfaces",
            source=str(base/"quad.blend"),requested=[14,15,16,18,19,20],rules={"budget":12},exports=[str(base/"quad.glb"),str(base/"quad.stl")],
            evidence={"14":{"parts":{"Case":12}}})
put(root/"finish.json",plan)
audit(22,"quad","no-skip",False,"step 14")
audit(14,"quad","budget")
audit(15,"tri","no-tri-early",False,"triangles outside")
shutil.copyfile(base/"quad.blend",root/"low.blend")
audit(15,str((root/"low").resolve()),"master")
audit(16,"quad","cage")
audit(18,"quad","normals")
audit(19,"collapsed-uv","no-collapsed",False,"collapsed UV")
audit(19,"quad","uv")
audit(20,"tri","split")
audit(22,"tri","review")
audit(23,"tri","import")
ready=final("ready",True)
assert ready["ready"] and ready["scope"]=="finish_only" and not ready["full_character_verified"]
assert ready["unverified_steps"]==list(range(1,14))
files=records(root)[23]["audit"]["reopened"]
assert files[-1]["scope"]=="geometry only" and files[-1]["surface_fit"]["passed"]
put(root/"bad.txt","replaced")
report=root/"uv"/"audit.json"
data=report.read_bytes()
report.write_bytes(b"{}")
assert final("altered",False)["steps"]["19"]["status"]=="FAILED"
report.write_bytes(data)
assert final("restored",True)["ready"]
copy=HERE/"copied-finish"
shutil.copytree(root,copy)
command=[sys.executable,"-B",S/"steps.py",copy,"--finish","--json","--check"]
assert json.loads(execute("finish-copy",command))["ready"]
(copy/"low.blend").write_bytes(b"replaced mesh in copy only")
assert json.loads(execute("finish-copy-replaced",command,False))["steps"]["15"]["status"]=="FAILED"
assert final("finish-original-intact",True)["ready"]
print("FINISH OK")
