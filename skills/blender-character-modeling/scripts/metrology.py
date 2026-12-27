"""Reference measurements, their resolution limits and two-sided regional acceptance."""
import math
from contract import FLOORS, QUESTIONS, finite, names_of, valid_text

# Percentages are initial targets. Each record also carries the pixel floor, denominator and actual delta.
# name : operation, tolerance, base, blockout. "span" uses the observed length of this row.
CATALOG = {
    "head": """
height y 2 span B
width x 2 span B
depth x 2 span B
skull_width x 2 span B
skull_depth x 2 span B
forehead row 2 face
cheek row 2 face
jaw row 2 face
chin row 2 face
chin_tip level 2 face
chin_length y 2 face
ear_to_chin length 2 face
eye_spacing x 2 face
eye_width x 2 face
eye_opening y 2 face
eye_tilt slope 2 face
brow_level level 2 face
brow_arch y 2 face
nose_level level 2 face
nose_length y 2 face
nose_projection x 2 face
mouth_width x 2 face
mouth_level level 2 face
lip_projection x 2 face
neck_length y 2 span B
neck_width x 2 span B
neck_depth x 3 span B
neck_tilt slope 2 span B""",
    "trunk": """
shoulder_width x 2 span B
shoulder_level level 1 body B
shoulder_slope slope 2 span B
torso_length y 2 span B
front_curve x 3 span B
back_curve x 3 span B
chest_width row 2 span B
chest_depth row 3 span B
chest_top level 1 body B
chest_bottom level 1 body B
waist_width row 2 span B
waist_depth row 3 span B
waist_level level 1 body B
hip_width row 2 span B
hip_depth row 3 span B
hip_level level 1 body B""",
    "arms": """
upper_arm length 2 span B
forearm length 2 span B
upper_width length 2 span B
forearm_width length 2 span B""",
    "hands": "hand_length length 3 span B\nhand_width length 3 span B\ndorsal_depth length 3 span B",
    "legs": """
thigh_length length 2 span B
thigh_width length 2 span B
thigh_depth length 3 span B
knee_level level 1 body B
knee_width row 2 span B
calf_length length 2 span B
calf_peak level 1 body B
calf_width row 2 span B
calf_projection x 3 span B""",
    "feet": "foot_length x 3 span B\nfoot_width x 3 span B\nfoot_height y 3 span B\narch y 3 span",
    "body": "width x 2 span B\nheight y 2 span B\ndepth x 3 span B",
    "mass": "width x 3 span B\nlength y 3 span B\nprojection x 3 span B",
    "layer": "width x 3 span B\nlength y 3 span B\nclearance gap 3 span",
    "shoes": "width x 3 span B\nheight y 3 span B\nlength x 3 span B",
}
FEATURES = {"eye_spacing","eye_width","eye_opening","eye_tilt","brow_level","brow_arch","nose_level","nose_length",
            "nose_projection","mouth_width","mouth_level","lip_projection","ear_to_chin","jaw","chin","chin_tip",
            "forehead","cheek","chin_length"}
SIDE = {"depth","skull_depth","nose_projection","lip_projection","neck_depth","neck_tilt","front_curve","back_curve",
        "chest_depth","hip_depth","waist_depth","dorsal_depth","thigh_depth","calf_projection","foot_length","arch","projection"}
SIMPLE_HEAD = "width x 2 span B\nheight y 2 span B\ndepth x 2 span B\nidentity length 2 face"
EXTRA = "width x 3 span\nheight y 3 span"
OPS = ("x","y","level","row","gap","length","slope")
FEATURE_MEASURES = {
    "skull":{"height","width","depth","skull_width","skull_depth","forehead"},
    "jaw":{"jaw","ear_to_chin","cheek"}, "chin":{"chin","chin_length","chin_tip","ear_to_chin"},
    "neck":{"neck_length","neck_width","neck_depth","neck_tilt"},
    "eye":{"eye_spacing","eye_width","eye_opening","eye_tilt"},
    "iris":{"eye_spacing","eye_width","eye_opening","eye_tilt"},
    "brow":{"brow_arch","brow_level"}, "nose":{"nose_length","nose_level","nose_projection"},
    "mouth":{"mouth_width","mouth_level","lip_projection"}, "ear":{"ear_to_chin"},
}
# A visible part needs a size and a second constraint. Occluded anatomy is recorded separately.
DIMENSIONS = {
    "trunk": ({"shoulder_width","chest_width","waist_width","hip_width","chest_depth","waist_depth","hip_depth"},
              {"torso_length","shoulder_level","waist_level","hip_level","chest_top","chest_bottom"}),
    "arms": ({"upper_arm","forearm"},{"upper_width","forearm_width"}),
    "hands": ({"hand_length"},{"hand_width","dorsal_depth"}),
    "legs": ({"thigh_length","calf_length","knee_level"},{"thigh_width","thigh_depth","knee_width","calf_width"}),
    "feet": ({"foot_length","foot_width"},{"foot_height"}),
    "shoes": ({"width","length"},{"height"}),
    "body": ({"width","depth"},{"height"}), "mass": ({"width","projection"},{"length"}),
    "layer": ({"width"},{"length"}),
    "prop": ({"width"},{"height"}),
}
for _role in ("fringe","back","locks"):
    DIMENSIONS[_role]=DIMENSIONS["prop"]


def catalog(plan):
    fields = {}
    for unit, role in plan["parts"].items():
        text = SIMPLE_HEAD if role == "head" and plan["profile"] == "nonhuman" else CATALOG.get(role, EXTRA)
        for spec in text.strip().splitlines():
            name, op, percent, base, *rough = spec.split()
            fields[unit + "." + name] = dict(part=unit, name=name, op=op, pct=float(percent), base=base, rough=bool(rough))
    if plan["profile"] == "human":
        fields["whole.span"] = dict(part="whole", name="span", op="x", pct=2., base="span", rough=True)
        # A visible cap-to-chin height can constrain a covered head, never the hidden skull.
        if any(role in ("mass","layer") for role in plan["parts"].values()):
            fields["whole.covered_height"]=dict(part="whole",name="covered_height",op="y",pct=2.,base="span",rough=True)
    return fields


def templates(plan):
    table = {k: {"source":"", "view":"", "lines":[], "a":[], "b":[], "why":""} for k in catalog(plan)}
    answers = {unit: {k: {} if k in ("bounds","count") else "" for k in QUESTIONS} for unit in plan["parts"]}
    return table, answers


def distance_to_line(pt, path):
    best = math.inf
    for a,b in zip(path,path[1:]):
        dx,dy = b[0]-a[0], b[1]-a[1]
        t = min(1., max(0., ((pt[0]-a[0])*dx+(pt[1]-a[1])*dy)/max(1e-12, dx*dx+dy*dy)))
        best = min(best, math.hypot(pt[0]-a[0]-t*dx, pt[1]-a[1]-t*dy))
    return best


def pin_on_traces(point, paths, floor):
    """Closed contours delimit separate islands. For open strokes use the observed extent."""
    x,y=point
    opened=[]
    for path in paths:
        coords=path["pixels"]
        if distance_to_line(point,coords)<=floor:
            return True
        if not path.get("closed"):
            opened.extend(coords)
            continue
        inside=False
        for (ax,ay),(bx,by) in zip(coords,coords[1:]+coords[:1]):
            if (ay>y)!=(by>y) and x < ax+(bx-ax)*(y-ay)/(by-ay):
                inside=not inside
        if inside:
            return True
    if not opened:
        return False
    u,v=zip(*opened)
    return min(u)-floor<=x<=max(u)+floor and min(v)-floor<=y<=max(v)+floor


def value(op, a, b, ground):
    dx,dy = b[0]-a[0], b[1]-a[1]
    if op in ("x","row","gap"):
        return abs(dx)
    if op == "y":
        return abs(dy)
    if op == "level":
        return ground-a[1]
    if op == "slope":
        # Signed rise in pixels. Keep the angle as a separate, readable quantity.
        return dy if dx >= 0 else -dy
    return math.hypot(dx,dy)


def ref_bounds(plan, curves, part, view):
    items = names_of(plan, part)
    names = [n for n in items if isinstance(plan["items"][n]["views"][view], list)]
    points = [xy for name in names for path in plan["items"][name]["views"][view] for xy in curves[view]["curves"][path]["pixels"]]
    if not points:
        return 0, None
    x,y = zip(*points)
    return len(names), [min(x),min(y),max(x),max(y)]


def check_observations(plan, views, answers):
    seen = {}
    for part in plan["parts"]:
        obs = answers.get(part, {})
        if not isinstance(obs, dict):
            raise ValueError(f"{part}: answer the eight questions")
        texts = []
        for k in QUESTIONS:
            if k in ("bounds","count"):
                if not isinstance(obs.get(k),dict) or set(obs[k]) != set(views):
                    raise ValueError(f"{part}.{k}: supply a value per view")
            else:
                if not valid_text(obs.get(k)):
                    raise ValueError(f"{part}.{k}: describe the visible evidence, including what changes on rotation")
                texts.append(obs[k].strip().casefold())
        if len(set(texts)) != len(texts) or tuple(texts) in seen:
            raise ValueError(f"{part}: replace repeated stock answers with observations of this region")
        seen[tuple(texts)] = part
        for v in views:
            count, bounds = ref_bounds(plan, views, part, v)
            if type(obs["count"][v]) is not int or obs["count"][v] != count:
                raise ValueError(f"{part}/{v}: count the distinct visible items again and reconcile with the inventory")
            given = obs["bounds"][v]
            if bounds is None:
                if given is not None:
                    raise ValueError(f"{part}/{v}: hidden means a null box")
            elif not isinstance(given,list) or len(given)!=4 or not all(finite(n) for n in given) or max(abs(a-b) for a,b in zip(bounds,given)) > max(2, FLOORS[plan["clarity"][v]]):
                raise ValueError(f"{part}/{v}: observed bounds do not match the traced extrema (source pixels)")


def visible_dimensions(plan,views,figures,out):
    """Do not exchange the visible front of an item for a width from its side.
    A missing joint landmark can prevent a named length, never a cross-section check.
    """
    if plan.get("profile")!="human":
        return
    for part,role in plan["parts"].items():
        for view,row in views.items():
            if figures[view].get("check_only"):
                continue
            visible=[(n,i) for n,i in plan["items"].items() if i["part"]==part and isinstance(i["views"][view],list)]
            if not visible:
                continue
            features={i["feature"] for _,i in visible}
            front=row["view"]=="front"
            side=row["view"].startswith("side")
            measured={v["name"] for v in out.values() if v.get("view")==view and v["part"]==part and "target" in v}
            required=set()
            if front:
                required.update({"arms":{"upper_width"},"legs":{"thigh_width","calf_width"},
                                 "hands":{"hand_width"},"feet":{"foot_width","foot_height"},
                                 "layer":{"width","length"},"mass":{"width"},"shoes":{"width","height"},
                                 "prop":{"width","height"},"locks":{"width","height"},"fringe":{"width","height"},
                                 "back":{"width","height"}}.get(role,set()))
                if role=="head":
                    if {"chin","mouth"}<=features:
                        required.add("chin_length")
                    if "neck" in features:
                        required.add("neck_length")
            if side:
                required.update({"arms":{"upper_width"},"hands":{"dorsal_depth"},"legs":{"thigh_depth"},
                                 "mass":{"projection"},"shoes":{"length"}}.get(role,set()))
                if role=="head":
                    if "nose" in features:
                        required.update(("nose_length","nose_projection"))
                    if "neck" in features:
                        required.add("neck_tilt")
            # Only require resolvable measurements. An isolated short tip does not
            # establish both dimensions of the rest of a covered object.
            for field in sorted(required-measured):
                candidates=[i for _,i in visible if role!="head" or i["feature"]==field.split("_")[0]]
                if not candidates:
                    continue
                points=[p for i in candidates for n in i["views"][view] for p in row["curves"][n]["pixels"]]
                limits=[max(axis)-min(axis) for axis in zip(*points)]
                dim=1 if field in ("height","length","neck_length","neck_tilt","nose_length") else 0
                if max(limits)<3*FLOORS[plan["clarity"][view]] or limits[dim]<2:
                    continue
                if role=="legs" and not any(i["feature"] in ("leg","calf","thigh") for i in candidates):
                    continue
                raise ValueError(f"{part}.{field}: exposed boundaries on {view} need a direct measurement in that view, not a missing-landmark note")


def unobserved(plan,views,figures,table,out):
    """A missing field on a visible form needs local evidence. Preserve genuinely unobservable axes."""
    reasons={}
    hands={n for n,i in plan["items"].items() if plan["parts"][i["part"]]=="hands"}
    paired={v for v in views if views[v]["view"] in ("front","back") and
            sum(isinstance(plan["items"][n]["views"][v],list) for n in hands)>=2}
    if paired and plan["profile"]=="human":
        if not any(r["name"]=="span" and r.get("view") in paired and "target" in r for r in out.values()):
            raise ValueError("whole.span: both hands are visible. Measure the outer span on that view")
    for key,r in out.items():
        if "target" in r:
            continue
        part,name=r["part"],r["name"]
        visible=[v for v in views if part=="whole" or ref_bounds(plan,views,part,v)[0]]
        if name in SIDE|{"clearance"}:
            visible=[v for v in visible if views[v]["view"].startswith("side") or figures[v].get("perspective")]
        if not visible or (name=="span" and not paired):
            continue
        if part!="whole" and plan["parts"][part]=="head":
            required={f for f,keys in FEATURE_MEASURES.items() if name in keys}
            if name=="ear_to_chin":
                required={"ear"}
            if required and not any(i["part"]==part and i["feature"] in required and
                    any(isinstance(i["views"][v],list) for v in visible) for i in plan["items"].values()):
                continue
        if any(k!=key and k.split("@")[0]==key and "target" in alt for k,alt in out.items()):
            continue
        raw=table[key]
        v,near,kind=raw.get("view"),raw.get("item"),raw.get("unseen")
        local=plan["items"].get(near,{})
        if (v not in visible or not isinstance(local.get("views",{}).get(v),list) or
                kind not in {"covered","no_landmark","subpixel"} or not valid_text(raw["why"],6)):
            raise ValueError(f"{key}: name the view, visible item, unseen (covered, no_landmark, subpixel) and a specific reason")
        if kind!="covered" and part!="whole" and local.get("part")!=part:
            raise ValueError(f"{key}: identify the local surface with the missing landmark")
        note=" ".join(raw["why"].casefold().split())
        if note in reasons:
            raise ValueError(f"{key}: same generic reason as {reasons[note]}. Explain this particular measurement")
        reasons[note]=key
        r.update(item=near,unseen=kind)


def validate_board(plan, views, figures, table, observations):
    check_observations(plan, views, observations)
    specs = catalog(plan)
    missing = sorted(set(specs)-table.keys())
    if missing:
        raise ValueError(f"Missing measurements, first {missing[:5]}")
    head = next(p for p,r in plan["parts"].items() if r=="head")
    # Extra slices e.g. cheek@270 inherit the exact policy of the parent measurement.
    out = {}
    for key, row in table.items():
        root = key.split("@",1)[0]
        if root not in specs or not isinstance(row,dict):
            raise ValueError(f"{key}: use a catalog key, optionally followed by @side or @slice")
        spec = specs[root]
        part, name, op = spec["part"], spec["name"], spec["op"]
        source, view = row.get("source"), row.get("view")
        if "value" in row or "target" in row or "percent" in row or "tolerance" in row:
            raise ValueError(f"{key}: targets and thresholds are computed")
        if source in ("unknown", "inferred"):
            if not valid_text(row.get("why"), 4):
                raise ValueError(f"{key}: state the exact occlusion or unobserved axis")
            if source=="inferred" and (not finite(row.get("estimate_px")) or view not in views or not valid_text(row.get("basis"),2)):
                raise ValueError(f"{key}: an inference needs a view, estimate_px and its basis")
            if row.get("a") or row.get("b") or row.get("lines"):
                raise ValueError(f"{key}: do not label visible anchors unknown")
            out[key] = {**spec,"source":source,"why":row["why"],"view":view,"estimate_px":row.get("estimate_px"),"basis":row.get("basis")}
            continue
        if source not in ("measured","derived") or view not in views:
            raise ValueError(f"{key}: name a measured view or document the occlusion")
        specview = views[view]
        if name in SIDE and not specview["view"].startswith("side") and not figures[view].get("perspective"):
            raise ValueError(f"{key}: a front view cannot establish depth")
        if specview.get("origin","original") != "original":
            raise ValueError(f"{key}: a proxy cannot replace visible evidence")
        linked = row.get("lines",[])
        if not linked or any(n not in specview["curves"] for n in linked):
            raise ValueError(f"{key}: link real named paths of {view}")
        curves = [specview["curves"][n] for n in linked]
        if part != "whole" and not any(c["item"] in names_of(plan,part) for c in curves):
            raise ValueError(f"{key}: no trace of its own part")
        if part!="whole" and any(c["group"]=="silhouette" for c in curves):
            raise ValueError(f"{key}: measure the part against its own traced paths")
        if any(c.get("origin")!="original" for c in curves):
            raise ValueError(f"{key}: visible anchors must be on the original")
        if part==head and plan["profile"]=="human":
            features={plan["items"][c["item"]]["feature"] for c in curves}
            expected={f for f,keys in FEATURE_MEASURES.items() if name in keys}
            if name=="ear_to_chin":
                expected={"ear"}
            if expected and not features.intersection(expected) and name not in {"width","height","depth","forehead","cheek"}:
                raise ValueError(f"{key}: link the matching visible landmark from {sorted(expected)}")
        a,b = row.get("a"),row.get("b")
        floor=FLOORS[plan["clarity"][view]]
        matched=set()
        for pt in (a,b):
            if not isinstance(pt,list) or len(pt)!=2 or not all(finite(x) for x in pt):
                raise ValueError(f"{key}: provide two absolute pixel anchors")
            hits={n for n,c in zip(linked,curves) if distance_to_line(pt,c["pixels"])<=floor+0.55}
            if not hits:
                raise ValueError(f"{key}: {pt} is off the named traces")
            matched.update(hits)
        if set(linked)-matched:
            raise ValueError(f"{key}: unrelated paths {sorted(set(linked)-matched)}. Link only the two anchors")
        if name=="covered_height":
            upper,lower=sorted((a,b),key=lambda p:p[1])
            def matches(point,roles,features=None):
                for c in curves:
                    item=plan["items"].get(c["item"])
                    if item and plan["parts"][item["part"]] in roles and (not features or item["feature"] in features):
                        if distance_to_line(point,c["pixels"])<=floor+.55:
                            return True
                return False
            if not matches(upper,{"mass","layer"}) or not matches(lower,{"head"},{"chin","jaw"}):
                raise ValueError(f"{key}: use the visible top of the covering and the bottom of the chin")
            if abs(upper[1]-min(y for c in curves for x,y in c["pixels"]))>floor+.55 or abs(lower[1]-max(y for c in curves for x,y in c["pixels"]))>floor+.55:
                raise ValueError(f"{key}: use the top and bottom extrema of the selected traces")
        if name=="ear_to_chin" and not features.intersection({"chin","jaw"}):
            raise ValueError(f"{key}: anchor both ear and chin")
        if part!="whole" and op not in ("gap","level","length","slope") and any(c["item"] not in names_of(plan,part) for c in curves):
            raise ValueError(f"{key}: both ends must use this region's boundaries")
        if op=="row" and abs(a[1]-b[1])>floor:
            raise ValueError(f"{key}: a row has a single image height")
        if math.dist(a,b)<1.0:
            raise ValueError(f"{key}: distinct anchors required")
        ground = specview["ground_y"]
        target=value(op,a,b,ground)
        if op not in ("slope","level","gap") and target<1:
            raise ValueError(f"{key}: zero or subpixel target is unmeasurable")
        wide = figures[view]["px"]
        scale = wide[3]-wide[1] if spec["base"]=="body" else abs(target)
        if spec["base"]=="face":
            box=ref_bounds(plan,views,head,view)[1]
            if not box:
                raise ValueError(f"{key}: no visible head in {view}")
            scale = min(box[2]-box[0],box[3]-box[1])
        elif op=="slope":
            scale=math.dist(a,b)
        if source=="derived":
            refs=row.get("from",[])
            if not isinstance(refs,list) or len(refs)<2 or any(table.get(ref,{}).get("source")!="measured" for ref in refs) or len({table[ref]["view"] for ref in refs})<2:
                raise ValueError(f"{key}: a cross-view derivation requires two direct measurements on different views")
            if any(figures[table[ref]["view"]].get("perspective") for ref in refs) or figures[view].get("perspective"):
                raise ValueError(f"{key}: compare projected measurements per camera, never merge their scales")
            if any(ref.split("@")[0]!=root for ref in refs):
                raise ValueError(f"{key}: cross-view estimates need comparable dimensions")
        out[key]={**spec,"source":source,"view":view,"a":a,"b":b,"lines":linked,"items":sorted({c["item"] for c in curves}),"target":target,"scale":scale,"floor":floor,
                  "ground":ground,"from":row.get("from",[]),"projected":bool(figures[view].get("perspective")),
                  "angle_deg":math.degrees(math.atan2(target,abs(b[0]-a[0]))) if op=="slope" else None}
    for key,r in out.items():
        if r["source"]=="derived":
            estimates=[out[n]["target"]*views[out[n]["view"]]["unit"]/views[r["view"]]["unit"] for n in r["from"]]
            if max(abs(t-r["target"]) for t in estimates)>r["floor"]+0.01*r["scale"]:
                raise ValueError(f"{key}: the measured views disagree. Recheck calibration or keep them separate")
            r["target"]=sum(estimates)/len(estimates)
    for unit, role in plan["parts"].items():
        visible = [v for v in views if ref_bounds(plan,views,unit,v)[0]]
        measured = [r for r in out.values() if r["part"]==unit and "target" in r]
        if visible and not measured:
            raise ValueError(f"{unit}: a visible region cannot be entirely inferred or unknown")
        for v in visible:
            if not figures[v].get("check_only") and not any(r["view"]==v for r in measured):
                raise ValueError(f"{unit}: add a measurement on {v}, e.g. @"+v)
        seen={r["name"] for r in measured}
        if visible:
            for options in DIMENSIONS.get(role,()):
                if not seen.intersection(options):
                    raise ValueError(f"{unit}: add a second dimension or a visible section from {sorted(options)}")
        if role=="head":
            required={"height","width"}
            if plan["profile"]=="nonhuman":
                required.add("identity")
            else:
                traits={plan["items"][n]["feature"] for n in names_of(plan,unit) if plan["items"][n]["mode"] in ("paint","mesh")}
                if "skull" not in traits and "whole.covered_height" in specs:
                    if "height" in seen:
                        raise ValueError(f"{unit}: a covered crown is not a measured bare head. Use whole.covered_height and record the skull as inferred or unknown")
                    if not any(r["name"]=="covered_height" and "target" in r for r in out.values()):
                        raise ValueError("Measure whole.covered_height from the covering to the chin. Keep the bare skull height unmeasured")
                    required.discard("height")
                for f,ks in {"eye":{"eye_width","eye_opening","eye_tilt"},"jaw":{"jaw"},"chin":{"chin_tip","chin"},
                             "nose":{"nose_level"},"mouth":{"mouth_width","mouth_level"},"brow":{"brow_level"},"ear":{"ear_to_chin"}}.items():
                    if f in traits:
                        required |= ks
                for feature,mandatory in (("neck",{"neck_width"}),("brow",{"brow_arch"})):
                    if feature in traits:
                        required.update(mandatory)
                if any(sum(plan["items"][n]["feature"]=="eye" and isinstance(plan["items"][n]["views"][v],list)
                           for n in names_of(plan,unit))>=2 for v in visible):
                    required.add("eye_spacing")
                if not any(r["name"] in FEATURES for r in measured):
                    raise ValueError("Anatomy never replaces a measured identity check")
            if any(views[v]["view"].startswith("side") and not figures[v].get("perspective") for v in visible):
                required.add("depth")
            absent=required-{r["name"] for r in measured}
            if absent:
                raise ValueError(f"{unit}: missing measurable head landmarks {sorted(absent)}")
        if role in ("mass","layer","trunk","body","arms","hands","legs","feet","shoes") and visible and not any(r["rough"] for r in measured):
            raise ValueError(f"{unit}: the blockout needs a regional measurement")
    visible_dimensions(plan,views,figures,out)
    unobserved(plan,views,figures,table,out)
    return out


def compare_value(row, measured):
    """Keep sub-resolution disagreement explicit. It is never advertised as verified to the percentage."""
    if not finite(measured):
        raise ValueError("Non-finite projection")
    goal=abs(row["scale"])*row["pct"]/100.
    limit=max(goal,row["floor"])
    error=abs(measured-row["target"])
    return dict(expected=round(row["target"],5), actual=round(measured,5), error=round(error,5), limit=round(limit,5),
                target_px=round(goal,5), floor_px=row["floor"], resolution_limited=goal<row["floor"], passed=error<=limit+1e-6)
