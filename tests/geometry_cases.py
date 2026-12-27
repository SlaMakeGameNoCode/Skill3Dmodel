"""Try changes that kept the same object names and used to keep a stale pass."""
import sys
import json
from pathlib import Path
import bpy
import numpy as np

skill,fixtures=map(Path,sys.argv[sys.argv.index("--")+1:])
sys.path.insert(0,str(skill/"scripts"))
from overlay import without_ink
from geometry_check import Geometry,plain_name
from mesh_policy import topology,construction,surface_samples,surface_agreement
from sheet_view import read_views
from visibility import visible,fabric_contrast
from contour_check import validate,check_pins
from profiles import evaluate_paths,appearance_edges,check_profile
from stage_check import stalled,check_rough
from contract import hash_file


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    return [o for o in bpy.context.scene.objects if o.type=="MESH" and not o.hide_render]


plan={"parts":{"shell":"head","crest":"mass","post":"body","cover":"layer","badge":"prop"}}
bindings={"units":{"shell":["Shell","Sight"],"crest":["Crest"],"post":["Post"],"cover":["Cover"],"badge":["Badge"]}}
original=fixtures/"calibration"/"full.blend"
views=read_views(fixtures/"calibration"/"views.json",2)
obj=load(original)

# A color-projection save must not inherit per-view comparison scenes. Preserve
# existing user data even when its name matches the temporary objects exactly.
from silhouette_check import render_side
def scene_inventory():
    return {kind:{o.as_pointer() for o in getattr(bpy.data,kind)}
            for kind in ("scenes","meshes","cameras","objects")}

existing=bpy.data.scenes.new("Outline")
existing.collection.objects.link(obj[0])
before=scene_inventory()
render_side(obj,views[0],fixtures/"side-test.png",shaded=True)
assert scene_inventory()==before and obj[0].name in existing.objects
try:
    render_side([],views[0],fixtures/"no-bounds.png")
except ValueError:
    assert scene_inventory()==before
else:
    raise AssertionError("Empty render returned an image")
bpy.data.scenes.remove(existing)
print("TEMPORARY SCENE CLEANUP PASS")

from types import SimpleNamespace
from marks import missing_detail
from sections import paired_sections,summarize

# A supported ink seam and a stroke on a blank surface require different evidence.
def fine_changes(src,dst):
    valid=np.ones(src.shape[:2],dtype=bool)
    v=SimpleNamespace(picture=src,mask=valid,ignored=~valid)
    return missing_detail(v,dst,~valid)

blank=np.full((48,48,3),.85,dtype=np.float32)
two=blank.copy()
two[:,24:]=[.35,.15,.12]
ink=two.copy()
ink[:,23]=.03
assert not fine_changes(ink,two)
ink[:,24]=.03
assert fine_changes(ink,two),"a two-pixel design band cannot vanish at a color boundary"
assert not fine_changes(ink,ink)
mouth=blank.copy()
mouth[24,19:29]=.06
assert fine_changes(mouth,blank)
assert not fine_changes(mouth,mouth)
from feature_pixels import visible_feature,thin_stroke,pupil_size
stroke=np.array([[16.,24.5],[32.,24.5]])
lips=blank.copy()
lips[24,16:32]=[.51,.14,.08]
long=lips.copy()
long[24,13:35]=[.51,.14,.08]
for painted in (True,False):
    _,size=visible_feature(lips,lips,stroke,"mouth",1.5,paint=painted)
    assert size["passed"] and size["actual_px"]==size["expected_px"]==16,size
    _,size=visible_feature(lips,long,stroke,"mouth",1.5,paint=painted)
    assert not size["passed"] and size["actual_px"]==22,size
    _,size=visible_feature(lips,blank,stroke,"mouth",1.5,paint=painted)
    assert not size["passed"],size
assert thin_stroke(lips,stroke) and not thin_stroke(blank,stroke)
for feature in ("lash","brow"):
    assert visible_feature(lips,lips,stroke,feature,1.5,paint=True)[1]["passed"]
    assert not visible_feature(lips,blank,stroke,feature,1.5,paint=True)[1]["passed"]
diameter=np.asarray([6.,6.])
assert pupil_size(diameter,diameter,1.5)["passed"]
for factor in (.90,1.10):
    assert not pupil_size(diameter,diameter*factor,1.5)["passed"]
from turn_check import palette,suspicious,TEST
assert set(TEST)=={45,135,225,270,315}
skin=palette([blank.reshape(-1,3)])
assert suspicious(np.array([[.85,.85,.85],[.08,.77,.11],[.05,.04,.03]]),skin).tolist()==[False,True,True]
from texture_transfer import mappings,local_match
from finish_images import SIZE
assert mappings(dict(requested=[14,15,16],evidence={"15":{"texture_receivers":{"Lip":"Face"}}}))=={"Lip":"Face"}
mask=np.zeros((SIZE,SIZE),bool)
mask[32:35,18:46]=True
surface=np.full((SIZE,SIZE,4),.82,dtype=np.float32)
surface[...,3]=1.
baked=surface.copy()
baked[mask,:3]=[.42,.17,.11]
assert local_match(mask,mask|~mask,baked,baked)["passed"]
assert not local_match(mask,mask|~mask,baked,surface)["passed"]
assert not local_match(mask,np.zeros_like(mask),baked,baked)["passed"]
del mask,surface,baked
line=blank.copy()
line[24,19:29]=.4
assert not fine_changes(mouth,line)
spot=blank.copy()
spot[23:25,23:25]=.05
assert fine_changes(blank,spot) and fine_changes(spot,blank)
# A light glint on the dark iris is not ink between the iris and the sclera.
eye=blank.copy()
eye[15:34,15:29]=[.70,.28,.23]
eye[18:31,18:26]=[.20,.10,.10]
glint=eye.copy()
glint[22:24,25:27]=.72
assert fine_changes(glint,eye),"iris highlight was filtered as an ink seam"
def iris(r):
    y,x=np.mgrid[:48,:48]
    a=blank.copy()
    a[(x-24)**2+(y-24)**2<=r*r]=.12
    return a
for size in (.6,.8,1.3):
    assert fine_changes(iris(5),iris(size*5)),size
for y in (0,47):
    margin=blank.copy()
    margin[y,:]=.05
    assert not fine_changes(margin,blank)

# A long narrow paired contour needs cuts throughout its length. A local
# widening across several cuts matters even with zero median error overall.
flanks=[np.array([[x,5.],[x,95.]]) for x in (12.,32.)]
shaft=np.zeros((100,50),bool)
shaft[5:95,12:32]=True
def sections_of(mask):
    return summarize(paired_sections(flanks,mask,2.,axis=np.array([0.,1.])))
ok=sections_of(shaft)
assert ok["passed"] and ok["samples"]>60,ok
shaft[48,11:33]=True
assert sections_of(shaft)["passed"]
shaft[45:52,11:33]=True
bad=sections_of(shaft)
assert not bad["passed"] and bad["local_band"]>bad["band_limit"],bad

shaft[5:95,11:33]=True
uniform=sections_of(shaft)
assert not uniform["passed"] and uniform["uniform"]["delta"]==2.,uniform

from blender_review import character_objects
from finish_check import select
scene=bpy.context.scene
partial=bpy.data.collections.new("Body only")
scene.collection.children.link(partial)
for piece in obj:
    if piece.name!="Sight":
        partial.objects.link(piece)
options=SimpleNamespace(frame=None,include=None,exclude=None,collection=partial.name)
for check in [lambda:character_objects(scene,options),lambda:select(partial.name)]:
    try:
        check()
    except ValueError as error:
        assert "5/6" in str(error) and "Sight" in str(error),str(error)
    else:
        raise AssertionError("Partial source or candidate passed")
partial.objects.link(bpy.data.objects["Sight"])
assert len(character_objects(scene,options)[0])==len(select(partial.name))==6
bpy.data.objects["Sight"].hide_set(True)
try:
    select()
except ValueError as error:
    assert "5/6" in str(error) and "Sight" in str(error)
else:
    raise AssertionError("Viewport hiding bypassed render coverage")
bpy.data.objects["Sight"].hide_set(False)

def scope_reject(name,reason):
    try:
        select()
    except ValueError as error:
        assert name in str(error) and reason in str(error),error
    else:
        raise AssertionError(f"Unchecked rendered item {name} ({reason})")

sight=bpy.data.objects["Sight"]
if sight.material_slots and sight.material_slots[0].material:
    from overlay import Stage
    slot=sight.material_slots[0]
    old=slot.link
    override=slot.material.copy()
    slot.link="OBJECT"
    slot.material=override
    assert Stage([sight]).copies[sight.name].data.materials[0]==override
    slot.link=old
sight.hide_render=True
scope_reject(sight.name,"hidden from render")
sight.hide_render=False
mask=sight.modifiers.new("Lost face","MASK")
mask.show_viewport=False
scope_reject(sight.name,"MASK")
sight.modifiers.remove(mask)
nodes=sight.modifiers.new("Generated hair","NODES")
scope_reject(sight.name,"Geometry Nodes")
sight.modifiers.remove(nodes)
def add_visible(name,data):
    obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    return obj
curve=bpy.data.curves.new("Follow path","CURVE")
curve.dimensions='3D'
curve.splines.new("POLY").points.add(1)
staff=add_visible("Staff",curve)
assert len(select())==6
curve.bevel_depth=.01
scope_reject("Staff","CURVE")
bpy.data.objects.remove(staff,do_unlink=True)
copy=add_visible("Kit copy",None)
copy.instance_type="COLLECTION"
copy.instance_collection=partial
scope_reject(copy.name,"instance")
bpy.data.objects.remove(copy,do_unlink=True)
for kind,data in (("FONT",bpy.data.curves.new("Text","FONT")),("CURVES",bpy.data.hair_curves.new("Hair"))):
    extra=add_visible("Additional "+kind,data)
    scope_reject(extra.name,kind)
    bpy.data.objects.remove(extra,do_unlink=True)

from contour_check import check_covered_profile
def face_item(feature,paths,part="head"):
    return dict(part=part,feature=feature,mode="mesh",views={"front":paths})
covered={"profile":"human","items":{"Eye":face_item("eye",["eye"]),"Mouth":face_item("mouth",["lip"]),
    "Jaw":face_item("jaw",{"hidden":"covered by Lock"}),"Lock":face_item("lock",["hair"],"hair")}}
curves={"eye":{"pixels":[[30,30],[70,30]]},"lip":{"pixels":[[44,70],[56,70]]},
        "hair":{"pixels":[[75,0],[87,60]]}}
front=SimpleNamespace(name="front",entry={"view":"front"})
try:
    check_covered_profile(covered,front,curves,2)
except ValueError as exc:
    assert "Jaw" in str(exc)
else:
    raise AssertionError("A lock above the lips covered the entire jaw")
curves["hair"]["pixels"]=[[22,20],[77,20],[80,98],[22,98],[22,20]]
check_covered_profile(covered,front,curves,2)
obj=load(original)
geo=Geometry(obj,plan,bindings)
keys=geo.keys
assert not geo.layer_gaps()[1]
pins={"items":{"Badge":{"mode":"mesh","feature":"pin","group":"accessories","views":{"front":["pin"]},
                         "visible_at":{"front":[[128,154]]}}}}
assert not visible(pins,geo,views,{"Badge":"Badge"})[1]
assert visible(pins,geo,views,{"Badge":"Cover"})[1]
moves={**pins,"clarity":{"front":"ink"}}
pin_paths={"pin":{"closed":True,"pixels":[[118,144],[138,144],[138,164],[118,164],[118,144]]}}
check_pins(views[0],pin_paths,moves)
moves["items"]["Badge"]["visible_at"]={"front":[[90,155]]}
try:
    check_pins(views[0],pin_paths,moves)
except ValueError as e:
    assert "traced region" in str(e)
else:
    raise AssertionError("A moved pin on a different object must not reuse the old trace check")
# The hidden solid is behind the same geometry in all three cases.
fabric={"items":{"Cover":{"mode":"mesh","feature":"cloth","group":"clothes","views":{"front":["hem"]},
                           "visible_at":{"front":[[102,154]]},"sheer":{"under":"Post","visibility":"green backing visible through fabric"}}}}
labels={"Cover":"Cover","Post":"Post"}
assert not visible(fabric,geo,views,labels)[1]
through={"items":{**fabric["items"],"Post":{"mode":"mesh","feature":"skin","group":"body",
                 "views":{"front":["skin"]},"visible_at":{"front":[[102,154]]}}}}
assert not visible(through,geo,views,labels)[1]
assert visible({"items":{"Post":through["items"]["Post"]}},geo,views,labels)[1]
cloth=bpy.data.objects["Cover"]
original_mat=cloth.data.materials[0]
backing_mat=bpy.data.objects["Post"].data.materials[0]
for shade,clear in (("opaque",0),("partial",.7),("clear",1)):
    if clear:
        mat=original_mat.copy()
        tree=mat.node_tree
        output=next(n for n in tree.nodes if n.type=="OUTPUT_MATERIAL")
        emission=output.inputs["Surface"].links[0].from_socket
        mix=tree.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value=clear
        tree.links.new(emission,mix.inputs[1])
        tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],output.inputs["Surface"])
        cloth.data.materials[0]=mat
        bpy.context.view_layer.update()
    contrast,problems=fabric_contrast(fabric,geo,views,labels,fixtures)
    value=next(iter(contrast.values()))["visible_contrast"]
    print("FABRIC",shade,value,problems,flush=True)
    assert bpy.data.objects["Post"].data.materials[0]==backing_mat
    if not clear:
        assert problems and value==0
    elif clear==1:
        assert not problems and value>.97
    else:
        assert not problems and .05<value<.95
cloth.data.materials[0]=original_mat
bpy.context.view_layer.update()
# A declared print needs evidence in an actual render. Plain flat material must fail.
paint=dict(profile="nonhuman",parts={"cover":"layer"},clarity={"front":"ink"},
           items={"Stripe":dict(part="cover",feature="stripe",mode="paint",group="clothes",views={"front":["stripe"]})})
ref={"front":{"curves":{"stripe":dict(pixels=[[93,160],[163,160]],item="Stripe")}}}
# A neighboring fabric region ends on the stripe. It has no geometry
# crease there. Require both the declared print and a real rendered edge.
paint["items"]["Cloth"]=dict(part="cover",feature="cloth",mode="mesh",group="clothes",views={"front":["hem"]})
ref["front"]["curves"]["hem"]=dict(pixels=[[96,160],[160,160]],item="Cloth")
only={"units":{"cover":["Cover"]}}
def painted_stripe(expect_shared=False):
    g=Geometry([cloth],paint,only)
    edges=appearance_edges(g,views,fixtures)
    rows,problems=evaluate_paths(paint,g,views,ref,{"Stripe":"texture"},only,"colors",edges)
    if expect_shared:
        assert rows["cover.trace@1-2"]["passed"] and not problems,problems
        plain={**paint,"items":{"Cloth":paint["items"]["Cloth"]}}
        alone,errors=evaluate_paths(plain,g,views,ref,{"Cloth":"Cover"},only,"colors",edges)
        assert errors and not alone["cover.trace@1-1"]["passed"]
    return rows["cover.trace@1-1"]["passed"],problems
assert not painted_stripe()[0]
material=original_mat.copy()
tree=material.node_tree
emit=next(n for n in tree.nodes if n.type=="EMISSION")
coords=tree.nodes.new("ShaderNodeTexCoord")
split=tree.nodes.new("ShaderNodeSeparateXYZ")
test=tree.nodes.new("ShaderNodeMath")
test.operation="GREATER_THAN"
test.inputs[1].default_value=.5
tree.links.new(coords.outputs["Generated"],split.inputs[0])
tree.links.new(split.outputs["Z"],test.inputs[0])
tree.links.new(test.outputs[0],emit.inputs["Color"])
cloth.data.materials[0]=material
bpy.context.view_layer.update()
assert painted_stripe(True)[0]
# A dense two-dimensional weave supplies nearby edges everywhere, but
# supplies no directional support for a single distinct painted stripe.
grid=tree.nodes.new("ShaderNodeTexChecker")
grid.inputs["Scale"].default_value=47.
tree.links.new(coords.outputs["Generated"],grid.inputs["Vector"])
tree.links.new(grid.outputs["Color"],emit.inputs["Color"])
bpy.context.view_layer.update()
assert not painted_stripe()[0],"checkerboard substituted for a stripe"
# A long sequence of checks can fool a test at one fixed offset. Exercise
# different phases and scales. A stripe on patterned cloth must still pass.
from surface_checks import directional_evidence
yy,xx=np.mgrid[:90,:170]
path=np.array([[12.,44.],[156.,44.]])
for width in (2,4,6,9,14,18):
    for phase in (0,1):
        grid=((xx+phase)//width+(yy-44)//width)%2
        woven=np.repeat((.15+.20*grid)[:,:,None],3,axis=2)
        assert not directional_evidence(woven,path),(width,phase)
        woven[44:53,:]=(.93,.74,.40)
        assert directional_evidence(woven,path),(width,phase)
cloth.data.materials[0]=original_mat
bpy.context.view_layer.update()

# Check the entire stroke. One good point never closes a path. A long local
# gap must also fail even if the total coverage passes the percentage.
coords=np.array([[5.,10.],[195.,10.]])
edge=np.zeros((20,200),bool)
edge[10,100]=True
assert not check_profile(coords,edge,False,1,.02)["passed"]
edge[10,:]=True
assert check_profile(coords,edge,False,1,.02)["passed"]
edge[10,82:116]=False
interrupted=check_profile(coords,edge,False,1,.02)
assert not interrupted["passed"] and interrupted["peak_miss_px"]>interrupted["hard_limit"],interrupted
edge[10,:]=True
edge[10,96:104]=False
small_gap=check_profile(coords,edge,False,1,.02)
assert small_gap["coverage"]>=.95 and not small_gap["passed"],small_gap
print("PAINT AND PROFILE CHECKS PASS")
for poly in ("*","Shell*","Badge?"):
    try:
        plain_name(poly)
    except ValueError:
        continue
    raise AssertionError(poly)
for path,want in (("moved-head","shell"),("moved-badge","badge"),("longer-body","post"),
                  ("moved-one-eye-vertex","shell"),("cover-through-post","cover"),
                  ("only-color",None),("changed-uv",None)):
    objects=load(fixtures/"variants"/(path+".blend"))
    test=Geometry(objects,plan,bindings)
    changed={u for u in keys if keys[u]!=test.keys[u]}
    assert changed==({want} if want else set()),(path,changed)
    if path=="cover-through-post":
        assert test.layer_gaps()[1],test.layer_gaps()
    print("DIRECT CHANGES",path,sorted(changed))

# A shared skin may use two different vertex sets, never two names for the same set.
objects=load(original)
head=bpy.data.objects["Shell"]
verts=list(range(len(head.data.vertices)))
mid=len(verts)//2
assert mid>=3
for name,ids in (("First",verts[:mid]),("Alias",verts[:mid]),("Other",verts[mid:]),("Gap",verts[mid+1:])):
    head.vertex_groups.new(name=name).add(ids,1.,"REPLACE")
bpy.context.view_layer.update()
partials={"parts":{"head":"head","neck":"body"}}
shared=Geometry([head],partials,{"units":{"head":["Shell@First"],"neck":["Shell@Other"]}})
assert shared.belongs("head","Shell@First")
assert not shared.belongs("head","Shell@Other")
assert not shared.belongs("head","Shell")
for first,other in (("Shell@First","Shell@Alias"),("Shell","Shell@Other"),("Shell@First","Shell@Gap")):
    try:
        Geometry([head],partials,{"units":{"head":[first],"neck":[other]}})
    except ValueError as e:
        assert "distinct regions" in str(e) or "unassigned vertices" in str(e)
    else:
        raise AssertionError(f"Invalid vertex selection {first} / {other}")
human=dict(profile="human",parts={"head":"head"})
rough=Geometry([head],human,{"units":{"head":["Shell"]}})
try:
    check_rough(human,rough,{"blocks":{"skull":"Shell@First","jaw":"Shell@Alias","neck":"Shell@Other"}})
except ValueError as e:
    assert "duplicate rough volume" in str(e)
else:
    raise AssertionError("A renamed block cannot stand in for both the skull and jaw")
# A width promised for the whole object cannot point at a convenient subset.
rough.plan["items"]={"Skull":{"feature":"skull","mode":"mesh"}}
rough.measures["head.width"]=["Shell@First"]
width,offset=rough.measure("head.width",dict(part="head",op="x",a=[74,80],b=[182,80]),views[0])
assert abs(width-108)<1.e-4 and offset<1.e-4

# Two legs can be islands of a single skin. Do not measure the air between them.
bpy.ops.object.select_all(action="DESELECT")
for x in (82,174):
    bpy.ops.mesh.primitive_cube_add(size=1,location=((x-128)/128,0,(288-200)/128))
    limb=bpy.context.object
    limb.dimensions=(16/128,12/128,80/128)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if x==82:
        left=limb
left.select_set(True)
bpy.ops.object.join()
limb=bpy.context.object
limb.name="Legs"
bpy.context.view_layer.update()
legs=Geometry([limb],{"parts":{"legs":"legs"}},{"units":{"legs":["Legs"]}})
for x in (82,174):
    width,offset=legs.cross_width(views[0],["Legs"],[x-8,200],[x+8,200])
    assert abs(width-16)<1.e-4 and offset<1.e-4,(x,width,offset)
try:
    legs.cross_width(views[0],["Legs"],[120,200],[136,200])
except ValueError as e:
    assert "no assigned mesh" in str(e)
else:
    raise AssertionError("The gap between two legs cannot certify leg thickness")
print("REGIONS AND ROUGH VOLUMES PASS")

files=fixtures/"mesh-cases"
objects=load(files/"quad.blend")
assert not topology(objects,"HIGH",{})
cube=surface_samples(objects)
assert surface_agreement(cube,cube)["passed"]
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1.)
ball=surface_samples([bpy.context.object])
assert not surface_agreement(ball,cube)["passed"]
from low_poly import balanced_ring_scale
def cylinder(sides,radius):
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides,radius=radius,depth=6.,end_fill_type="TRIFAN")
    return surface_samples([bpy.context.object])
round_high=cylinder(128,1.)
for n in (8,10,12):
    plain=surface_agreement(round_high,cylinder(n,1.))
    adjusted=surface_agreement(round_high,cylinder(n,balanced_ring_scale(n)))
    assert adjusted["passed"],(n,adjusted)
    if n==8:
        assert not plain["passed"],plain
    print("Ring",n,"p95 before/after",plain["source_to_model"]["p95"],adjusted["source_to_model"]["p95"])
objects=load(files/"quad.blend")
assert not construction(objects,{"joined":["Case"]},files)
assert construction(objects,{"integral_eyes":{"mesh":"Case","groups":["Left","Right"]}},files)
assert topology(objects,"GAME",{})
assert topology(load(files/"fan.blend"),"HIGH",{})
tr=load(files/"tri.blend")
rules={"triangles":{"Case":{"faces":list(range(12)),"why":"rigid display corners outside flexing areas"}}}
assert not topology(tr,"GAME",{})
assert topology(tr,"HIGH",rules)
assert topology(tr,"LOW",{**rules,"quad_only":True})
assert topology(tr,"LOW",{"budget":12})
assert not topology(tr,"LOW",rules)
assert topology(tr,"LOW",{**rules,"budget":10})
rig=load(files/"rig.blend")
rule={"source":"rig.blend","sha256":hash_file(files/"rig.blend"),"objects":["Case"]}
assert not construction(rig,{"keep_rig":rule},files)
rig[0].vertex_groups[0].add([0],.5,"REPLACE")
assert construction(rig,{"keep_rig":rule},files)
print("TOPOLOGY AND PRESERVATION PASS")
view=views[0]
sample={"items":{},"silhouette":{"front":["edge"]},"clarity":{"front":"ink"}}
for bad in ({"snap":"none"},{"snap":"ink","origin":"generated"}):
    try:
        validate(view,{"edge":bad},sample)
    except ValueError as e:
        assert "unsnapped/proxy" in str(e),str(e)
    else:
        raise AssertionError("An unmeasured or auxiliary edge received credit")

def measurement(error):
    return {"spot":{"passed":False,"error":error}}

first=[dict(stage="head",results=measurement(n)) for n in (4,5)]
assert stalled(first,"head",measurement(5))==["spot"]
assert not stalled(first,"head",measurement(3))
assert not stalled(first,"hair",measurement(5))
print("GEOMETRY CHECKS PASS")
