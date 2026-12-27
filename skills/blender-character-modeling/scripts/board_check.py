"""Turn traced image anchors into a measurement board and coded visual evidence before 3D."""
import argparse
import sys
from pathlib import Path

import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import create, hash_file, load
from line_art import draw, enlarged
from marks import coded
from measure_sheet import write
from metrology import validate_board
from profiles import profile_index
from sheet_view import open_study
from steps import Steps, seal
from workflow import Flow, reasons


def dimension(image,xy,op,color):
    """Show the measured axis, with fine extension lines to the traced endpoints."""
    a,b=xy
    if op in ("x","row","gap","y"):
        along=int(op=="y")
        across=1-along
        axis=xy.copy()
        axis[:,across]=xy[:,across].mean()
        tick=np.zeros(2)
        tick[across]=4
        for source,end in zip(xy,axis):
            if np.linalg.norm(source-end)>1:
                draw(image,np.array([source,end]),np.array(color)*.55+.38)
            draw(image,np.array([end-tick,end+tick]),color,2)
        draw(image,axis,color,2)
        return axis[0]
    if op=="level":
        draw(image,np.array([a-[9,0],a+[9,0]]),color,2)
        draw(image,np.array([a-[0,4],a+[0,4]]),color,2)
        return a
    draw(image,xy,color,2)
    return a


def label(image,text,pos,color,used):
    h,w=image.shape[:2]
    width,height=8*len(text)+5,15
    for radius in (4,21,38,55,72,89):
        for dx,dy in ((1,1),(-1,-1),(-1,1),(1,-1),(0,-1),(0,1),(-1,0),(1,0)):
            x=int(np.clip(pos[0]+radius*dx-(width if dx<0 else 0),0,max(0,w-width)))
            y=int(np.clip(pos[1]+radius*dy-(height if dy<0 else 0),0,max(0,h-height)))
            if not any(l<x+width and x<r and t<y+height and y<b for l,t,r,b in used):
                used.append((x,y,x+width,y+height))
                if radius>4:
                    draw(image,np.array([pos,[x+width/2,y+height/2]]),color)
                image[y:y+height,x:x+width]=1.
                write(image,text,x+3,y+2,2,color)
                return
    write(image,text,x+3,y+2,2,color)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not bpy.app.background:
        p.error("Use a fresh background process")
    s=Steps(args.study)
    s.new_run(args.out)
    if waiting:=reasons(s,"6"):
        raise ValueError(waiting[0])
    f=Flow(s)
    views,study=open_study(s.folder)
    curves=load(Path(f.latest["curves"]["run"])/"curves.json")["views"]
    table=validate_board(f.plan,curves,study["figures"],load(s.folder/"measurements.json"),load(s.folder/"observations.json"))
    args.out.mkdir(parents=True)
    seals={}
    path=args.out/"board.json"
    create(path,table)
    index=profile_index(f.plan,curves)
    create(args.out/"profiles.json",index)
    rows=["# Source measurements","","| # | Measure | View | Source | Pixels | Basis |","| --- | --- | --- | --- | --- | --- |"]
    for i,(key,r) in enumerate(table.items(),1):
        basis=r.get("why") or ", ".join(r["lines"])
        px=r.get("target",r.get("estimate_px"))
        rows.append(f"| {i} | {key} | {r['view']} | {r['source']} | {round(px,3) if px is not None else '—'} | {basis} |")
    for view in views:
        z=int(np.clip(round(1350/max(view.mask.shape)),1,8))
        base=enlarged(view.picture[...,:3],z)*.54+.4
        labels,used=[],[]
        for i,(key,r) in enumerate(table.items(),1):
            if r["view"]!=view.name or "target" not in r:
                continue
            xy=(np.array([r["a"],r["b"]])-view.box[:2])*z
            color=(.05,.22,.78) if i%2 else (.87,.09,.21)
            labels.append((str(i),dimension(base,xy,r["op"],color),color))
        for number,pos,color in labels:
            label(base,number,pos,color,used)
        name=view.name+".png"
        seals[name]=seal(f"{args.out.name} {name}",coded(base,args.out/name))
    rows.extend(["","## Direct checks of every visible trace","","| Key | Item | View | Paths and measured extent in pixels |","| --- | --- | --- | --- |"])
    for key,entry in index.items():
        lines=[]
        for n in entry["paths"]:
            xy=np.asarray(curves[entry["view"]]["curves"][n]["pixels"])
            width,height=np.ptp(xy,axis=0)
            lines.append(f"{n} ({width:.2f} × {height:.2f})")
        rows.append(f"| {key} | {entry['item']} | {entry['view']} | {', '.join(lines)} |")
    (args.out/"board.md").write_text("\n".join(rows)+"\n",encoding="utf-8")
    s.record_run(args.out,seals,[path,args.out/"board.md",args.out/"profiles.json"],board=str(path.resolve()),table_hash=hash_file(path),key=f.measurement_key())
    print(f"Compare each indexed line with {args.out/'board.md'}. Check the limits of the source")
    print(s.closing())


if __name__=="__main__":
    main()
