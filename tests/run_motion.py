"""Finish-only Blender integration, with a LOW cage followed by game triangles and a clean re-import."""
from run_gate import *
from finish import records
from contract import hash_file

base=HERE/"motion"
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

execute("init",[sys.executable,"-B",S/"steps.py",root,"--finish"])
plan=load(root/"finish.json")
plan.update(source_provenance="Existing geometric fixture supplied for finishing tests only",asked="Check movement, paint the surface and open the final editable file",
            basis="A single elastic shape with a programmed bend and three poses",
            source=str(HERE/"mesh-cases"/"quad.blend"),requested=[17,21],
            evidence={"17":{"frames":[1,2,3]}})
put(root/"finish.json",plan)
audit(17,"rigid","no-turntable",False,"distinct evaluated deformations")
audit(17,"bending","motion")
audit(21,"bending","unpainted",False,"No material texture images")
audit(21,"mapped","maps")
audit(22,"mapped","review")
audit(23,"mapped","reopen")
assert final("accepted",True)["ready"]
print("MOTION AND MAPS PASS")
