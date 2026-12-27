"""Run v5 in real Blender subprocesses. Test-only visual responses exercise the protocol on synthetic data."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

TESTS=Path(__file__).resolve().parent
SKILL=Path(os.environ.get("SKILL_DIR",TESTS.parent/"skills"/"blender-character-modeling")).resolve()
BLENDER=os.environ.get("BLENDER_BIN","blender")


def exercise(base,cases):
    env=dict(os.environ,FIXTURES=str(base),SKILL_DIR=str(SKILL),PYTHONDONTWRITEBYTECODE="1")
    def execute(cmd):
        subprocess.run(list(map(str,cmd)),env=env,check=True,timeout=900)
    def fixture(file,*args,source=None):
        cmd=[BLENDER,"--background","--factory-startup","--disable-autoexec","--python-exit-code","1"]
        if source:
            cmd.append(source)
        execute(cmd+["--python",TESTS/file,"--",*args])
    def run(case):
        execute([sys.executable,"-B","-X","utf8",TESTS/(case+".py"),base/case])
    if "motion" in cases or "finish" in cases or "geometry" in cases:
        fixture("mesh_cases.py",base/"mesh-cases")
    if "motion" in cases:
        fixture("motion_scene.py",base/"motion",source=base/"mesh-cases"/"quad.blend")
        run("run_motion")
    if "finish" in cases:
        run("run_finish")
    if "high" in cases or "geometry" in cases:
        fixture("calibration_scene.py",SKILL/"scripts",base/"calibration")
    if "geometry" in cases:
        fixture("variants.py",base/"variants",source=base/"calibration"/"full.blend")
        fixture("geometry_cases.py",SKILL,base)
    if "high" in cases:
        run("full_flow")
    print("Blender workflow passed",sorted(cases),flush=True)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,help="Keep all test inputs and evidence in a fresh directory")
    p.add_argument("--case",action="append",choices=["motion","finish","geometry","high"])
    args=p.parse_args()
    cases=args.case or ("motion","finish","geometry","high")
    if args.out:
        args.out.mkdir(parents=True)
        exercise(args.out.resolve(),cases)
    else:
        with tempfile.TemporaryDirectory(prefix="character-gates-") as tmp:
            exercise(Path(tmp),cases)
