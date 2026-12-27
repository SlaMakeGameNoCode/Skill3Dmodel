"""Source inventory and stage contract. Plain Python so the front door works outside Blender."""
import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GROUPS = ("silhouette", "head", "face", "hair", "body", "clothes", "accessories")
ROLES = {
    "head": (7, "head"), "mass": (8, "hair"), "fringe": (8, "hair"), "back": (8, "hair"), "locks": (8, "hair"),
    "trunk": (9, "body"), "arms": (9, "body"), "hands": (9, "body"), "legs": (9, "body"), "feet": (9, "body"),
    "body": (9, "body"), "layer": (10, "clothes"), "shoes": (10, "clothes"), "prop": (10, "accessories"),
}
CALIBRATION = ("clear", "ink", "soft")
FLOORS = dict(zip(CALIBRATION, (1.0, 2.0, 3.0)))
QUESTIONS = ("shape", "count", "bounds", "relief", "hidden", "asymmetry", "surface", "turn")
BLANK = re.compile(r"^(?:n/?a|none|same|ok|good|fine|nothing new|pass(?:ed)?|todo|unknown|unchanged|đạt|ổn|không|chưa biết|[.\s-]+)$", re.I)
RESERVED = {"blockout", "layers", "colors", "outline", "delivery", "whole", "curves", "board", "anatomy", "look", "delivered"}


def read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def load(path):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"{path}: repeated key {k!r}")
            out[k] = v
        return out
    return json.loads(read(path), object_pairs_hook=unique)


def create(path, data):
    with Path(path).open("x", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2, allow_nan=False)
        fp.write("\n")


def hash_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as fp:
        for block in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def files(paths):
    return {str(Path(p).resolve()): hash_file(p) for p in paths}


def changed(stamps):
    return [p for p, h in stamps.items() if not Path(p).is_file() or not Path(p).stat().st_size or hash_file(p) != h]


def tools_key():
    return digest({p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                   for p in sorted(ROOT.glob("*.py"))})


def valid_text(value, words=3):
    return isinstance(value, str) and len(set(re.findall(r"\w+", value.lower()))) >= words and not BLANK.fullmatch(value.strip())


def finite(n):
    return type(n) in (int, float) and math.isfinite(n)


def source_keys(path, *, pixels_only=False, original=None):
    from evidence_paths import view_paths
    out = {}
    for row in load(path):
        name = row.get("name", row["view"])
        if not re.fullmatch(r"[\w. -]+", name) or name in (".", "..") or name in out:
            raise ValueError(f"Each view needs a unique file-safe name, got {name!r}")
        paths=view_paths(row,original,path.parent.resolve())
        inputs = {k: hash_file(path.parent / paths[k]) for k in ("image", "sheet", "mask") if isinstance(row.get(k), str)}
        if pixels_only and row.get("view")!="other" and isinstance(row.get("sheet"),dict):
            # Translating the horizontal origin changes projections, never source rows or pixel contours.
            sheet=dict(row["sheet"])
            axis=sheet.pop("axis_x",None)
            if not finite(axis):
                raise ValueError(f"{name}: axis_x must be a finite number")
            row={**row,"sheet":sheet}
        out[name] = digest([row, inputs])
    return out


def initial_plan(figures):
    return {
        "profile": "", "basis": "", "topology": "HIGH", "requested": [], "exports": [],
        "rules": {}, "input_review": "", "clarity": {v: "clear" for v in figures},
        "absent": {}, "parts": {}, "items": {}, "silhouette": {v: [] for v in figures},
        "other_borders": {}, "region_owners": {}, "primary_views": {}, "source_designs": {}, "absence_views": {}, "joins": [],
    }


def parts_of(plan, step=None):
    return [key for key, role in plan["parts"].items() if step is None or ROLES[role][0] == step]


def names_of(plan, part):
    return [name for name, item in plan["items"].items() if item["part"] == part]


def validate_scope(plan):
    if plan.get("profile") not in ("human", "nonhuman") or not valid_text(plan.get("basis"), 4):
        raise ValueError("In plan.json choose human or nonhuman and describe the visible anatomy in basis")
    if plan.get("topology") not in ("HIGH", "LOW"):
        raise ValueError("Choose HIGH or an explicitly requested direct LOW master")
    if plan["topology"] == "LOW" and not valid_text(plan.get("direct_low_request")):
        raise ValueError("Quote the direct LOW request")
    asked = plan.get("requested")
    if not isinstance(asked, list) or any(type(n) is not int or n not in range(14, 22) for n in asked) or sorted(set(asked)) != asked:
        raise ValueError("requested is a sorted list of requested steps 14–21. Steps 22 and 23 are automatic")
    if not isinstance(plan.get("exports"), list) or not all(isinstance(x, str) and x.strip() for x in plan["exports"]):
        raise ValueError("List exact export paths in exports")
    rules = plan.get("rules")
    if not isinstance(rules, dict) or set(rules) - {"joined", "integral_eyes", "quad_only", "triangles", "keep_rig", "keep_uv", "keep_morphs", "reference", "budget", "keep_mesh"}:
        raise ValueError("Unknown construction rule. See the rules table in workflow.md")
    for key in ("joined", "integral_eyes", "keep_rig", "keep_uv", "keep_morphs", "keep_mesh", "reference", "budget", "triangles"):
        if key in rules and not rules[key]:
            raise ValueError(f"Supply the exact scope or file for {key}")
    if "budget" in rules and (type(rules["budget"]) is not int or rules["budget"] < 1):
        raise ValueError("budget must be a positive triangle count")
    if "quad_only" in rules and type(rules["quad_only"]) is not bool:
        raise ValueError("quad_only must be a boolean")
    if rules.get("quad_only") and rules.get("triangles"):
        raise ValueError("quad_only takes precedence. Remove triangle exceptions")
    if 15 in asked and 16 not in asked:
        raise ValueError("A requested LOW master includes its cage check, step 16")


def visibility_pins(name, item):
    """Interior test pixels belong to depicted geometry in this view, never a hidden view."""
    pins = item.get("visible_at", {})
    visible = {v for v,paths in item["views"].items() if isinstance(paths,list)}
    if not isinstance(pins,dict) or set(pins)-visible or (pins and item["mode"]!="mesh"):
        raise ValueError(f"{name}: visible_at must name views of visible mesh features only")
    required = item["mode"]=="mesh" and (item["feature"] in ("eye","iris") or item["group"]=="accessories" or item.get("sheer"))
    for v in visible:
        points=pins.get(v,[])
        if not isinstance(points,list) or ((required or v in pins) and not points):
            raise ValueError(f"{name}/{v}: mark visible interior pixels in visible_at")
        for point in points:
            if not isinstance(point,list) or len(point)!=2 or not all(finite(x) for x in point):
                raise ValueError(f"{name}/{v}: visible_at expects a list of [u,v] pixels")
    return pins


PAIRED={"eye","iris","pupil","brow","ear","lash","arm","hand","leg","foot"}


def anatomical_side(name,item):
    side=item.get("side")
    if side is not None:
        if side not in ("left","right"):
            raise ValueError(f"{name}: side is the character's left or right")
        return side
    words=set(re.findall(r"[^\W_]+",name.casefold()))
    left=bool(words & {"left","l","trái"})
    right=bool(words & {"right","r","phải"})
    return ("left" if left else "right") if left!=right else None


def paired_inventory(plan,views):
    """A same-color hand may have no edge against the sleeve on one side."""
    for feature in sorted(PAIRED):
        group={n:r for n,r in plan["items"].items() if r["feature"]==feature}
        if not any(isinstance(paths,list) and views[v].get("view",v) in ("front","back")
                   for r in group.values() for v,paths in r["views"].items()):
            continue
        sides={anatomical_side(n,r) for n,r in group.items()}
        # Two opaque identifiers can describe two distinct counterparts. When
        # only one side is specified, identify the other before claiming a pair.
        if sides=={None} and len(group)==2:
            continue
        for side in ("left","right"):
            key=f"{side}_{feature}"
            if side not in sides and not confirmed_absence(plan,key,views):
                raise ValueError(f"{key}: map the opposite feature including its occlusion, label each side left/right, or document a genuine absence in absent and absence_views")


def structural_profile(key,views):
    return key in ("chin","jaw") or key=="nose" and any(
        row.get("view",v).startswith("side") for v,row in views.items())


def humanoid_frame(parts,items):
    """Require converging facial and skeletal evidence. Symmetry is species-neutral."""
    active={n:i for n,i in items.items() if i["mode"]!="omit"}
    face=set()
    limbs=set()
    legs=wings=paws=count=0
    for name,item in active.items():
        feature=item["feature"].casefold()
        words=set(re.findall(r"[^\W_]+",name.casefold()))|{feature}
        if item["group"]=="body" and item["mode"]=="mesh":
            count+=1
            limbs.update(words)
            legs+=bool(words & {"leg","foreleg","hindleg"})
            paws+=bool(words & {"paw","hoof","talon"})
            wings+=bool(words & {"wing","flipper","fin"})
        elif item["group"] in ("head","face"):
            face.update(words)
    # A display with a hinged jaw, a snout with irises or two pairs of paws
    # each lack at least one independent cue. A full human lower face and
    # several articulated regions still count when collapsed into one body.
    profile={"chin","jaw","nose","eye"}<=face
    hand_and_foot=bool(limbs & {"hand","finger"}) and bool(limbs & {"leg","foot"})
    regions=len(set(parts.values()) & {"trunk","arms","hands","legs","feet"})
    # A traced set of four legs or paired animal appendages can coexist
    # with a drawn chin and nose. A single tail or a different label for
    # the subject cannot cancel evidence of human hands and feet.
    animal_layout=legs>=4 or paws>=2 or wings>=2
    if profile and (count>=6 and not animal_layout or hand_and_foot or regions>=3):
        return True
    facial_detail={"eye","mouth","nose"}<=face and bool(face & {"chin","brow","lash"})
    return facial_detail and (hand_and_foot or regions>=3)


def covering_items(items,item,view):
    reason=item["views"][view]["hidden"].casefold()
    return [n for n,j in items.items() if j["part"]!=item["part"] and j["mode"]=="mesh"
            and isinstance(j["views"][view],list)
            and re.search(r"(?<!\w)"+re.escape(n.casefold())+r"(?!\w)",reason)]


def confirmed_absence(plan,key,views):
    reason=plan["absent"].get(key,"")
    if isinstance(reason,str) and reason.casefold().startswith("user:"):
        from decisions import explicit
        return explicit("omit",key,reason.partition(":")[2])
    # The outer face remains measurable even without a separate ink line.
    # A nearby eye or neck cannot prove the lower face or side profile absent.
    if plan.get("profile")=="human" and structural_profile(key,views):
        return False
    if not valid_text(reason,4):
        return False
    evidence=plan.get("absence_views",{}).get(key,{})
    if not isinstance(evidence,dict) or set(evidence)!=set(views):
        return False
    # Tie each claim to a visible neighboring feature in the actual source.
    for view,record in evidence.items():
        if not isinstance(record,dict) or not valid_text(record.get("observed"),5):
            return False
        neighbor=plan["items"].get(record.get("item"),{})
        if not isinstance(neighbor.get("views",{}).get(view),list):
            return False
        if plan.get("profile")=="human":
            role=plan["parts"].get(neighbor.get("part"))
            regions={"mouth":{"head"},"nose":{"head"},"brow":{"head"},"eye":{"head"},"ear":{"head"},
                     "chin":{"head"},"jaw":{"head"},"skull":{"head"},"neck":{"head","trunk"},
                     "hands":{"arms","hands"},"finger":{"hands"},"feet":{"legs","shoes"},"legs":{"trunk","feet"},
                     "arms":{"trunk","hands"}}
            side,_,feature=key.partition("_")
            name=key
            if side in ("left","right") and feature in PAIRED:
                name=feature
                regions.update({"arm":{"trunk","arms"},"hand":{"arms","hands"},"leg":{"trunk","legs"},
                                "foot":{"legs","feet","shoes"},"iris":{"head"},"pupil":{"head"},"lash":{"head"}})
                if anatomical_side(record["item"],neighbor) not in (None,side):
                    return False
            if name in regions and role not in regions[name]:
                return False
            if name==neighbor.get("feature") or neighbor.get("mode")=="omit":
                return False
    return True


def validate_inventory(plan, names, views):
    parts, items, absent = (plan.get(k) for k in ("parts", "items", "absent"))
    if not all(isinstance(d, dict) for d in (parts, items, absent)) or not parts:
        raise ValueError("List each major part, its items and the absent groups in plan.json")
    if not names or set(names) != set(items):
        raise ValueError(f"Reconcile plan.json with the close-ups. Missing {sorted(set(names)-set(items))}, extra {sorted(set(items)-set(names))}")
    for key, role in parts.items():
        if not re.fullmatch(r"[A-Za-z][\w.-]*", key) or key in RESERVED or role not in ROLES:
            raise ValueError(f"Invalid part id or role {key!r} / {role!r}")
    if list(parts.values()).count("head") != 1:
        raise ValueError("Declare one head unit for the structure and identity checks")
    human = plan["profile"] == "human"
    if human and "body" in parts.values():
        raise ValueError("Give a human separate trunk, arms, hands, legs and feet")
    if not parts_of(plan, 9):
        raise ValueError("Define the base form separately from its clothing")
    if human:
        for role in ("trunk", "arms", "hands", "legs", "feet"):
            if role not in parts.values() and not confirmed_absence(plan,role,views):
                raise ValueError(f"List the {role}, or record absence_views at the visible neighboring part on each view")
        if "trunk" not in parts.values():
            raise ValueError("A human full figure requires a trunk")
    if parts_of(plan, 8):
        if parts[parts_of(plan, 8)[0]] != "mass":
            raise ValueError("Check the hair mass before fringe, back hair and locks")
        for role in ("fringe", "back", "locks"):
            if role not in parts.values() and not valid_text(absent.get(role)):
                raise ValueError(f"Give {role} its own hair cycle or document the absence")
    used, occupied = set(), set()
    by_role={key:i for i,key in enumerate(parts)}
    for key,others in plan.get("contacts",{}).items():
        if key not in parts or not isinstance(others,list) or any(o not in parts or (ROLES[parts[o]][0],by_role[o]) >= (ROLES[parts[key]][0],by_role[key]) for o in others):
            raise ValueError(f"{key}: contacts must name earlier units only. Check later occluders with layers")
    for name, item in items.items():
        if not isinstance(item, dict) or item.get("part") not in parts:
            raise ValueError(f"{name}: assign a named part")
        part, group, mode = (item.get(k) for k in ("part", "group", "mode"))
        role = parts[part]
        if group != ROLES[role][1] and not (role == "head" and group == "face"):
            raise ValueError(f"{name}: {group} does not belong in {part}")
        if mode not in ("mesh", "paint", "hidden", "omit"):
            raise ValueError(f"{name}: choose mesh, paint, hidden or omit")
        if mode != "mesh" and not valid_text(item.get("why")):
            raise ValueError(f"{name}: explain the paint, occluder or user omission")
        if mode == "omit" and not item["why"].lower().startswith("user:"):
            raise ValueError(f"{name}: omit only with user: and their words")
        if mode == "mesh" or mode == "hidden":
            occupied.add(part)
        if not valid_text(item.get("feature"), 1):
            raise ValueError(f"{name}: name the feature (jaw, eye, finger, layer, ...)")
        if mode != "omit":
            used.add(group)
        if item.get("sheer"):
            under=item["sheer"].get("under") if isinstance(item["sheer"],dict) else None
            if role!="layer" or mode!="mesh" or under not in items or items[under].get("mode") not in ("mesh","hidden"):
                raise ValueError(f"{name}: a sheer layer needs distinct geometry for the underlying item")
            if items[under].get("part")==part:
                raise ValueError(f"{name}: a sheer layer cannot cover itself")
        if set(item.get("views", {})) != set(views):
            raise ValueError(f"{name}: map each measured view to its paths or its occluder")
        for view, paths in item["views"].items():
            if isinstance(paths, list) and paths and all(isinstance(p, str) and p.strip() for p in paths):
                if mode in ("hidden", "omit"):
                    raise ValueError(f"{name}: a visible feature cannot be entirely hidden")
            elif not isinstance(paths, dict) or not valid_text(paths.get("hidden")):
                raise ValueError(f"{name}/{view}: list curve names or describe exactly what hides the item")
        if human:
            feature_group={"skull":"head","jaw":"head","chin":"head","neck":"head",
                           "eye":"face","iris":"face","brow":"face","mouth":"face","nose":"face","ear":"face","finger":"body"}
            if feature_group.get(item["feature"],group)!=group or (item["feature"]=="finger" and role!="hands"):
                raise ValueError(f"{name}: put {item['feature']} on its anatomical region")
        visibility_pins(name,item)
        if mode in ("mesh", "paint") and not any(isinstance(x, list) for x in item["views"].values()):
            raise ValueError(f"{name}: visible geometry and painted marks need a traced boundary")
    if set(parts) != occupied:
        raise ValueError(f"No geometric carrier for {sorted(set(parts)-occupied)}. Group paint with its carrier")
    for group in GROUPS[1:]:
        if group not in used and not valid_text(absent.get(group), 4):
            raise ValueError(f"5.{GROUPS.index(group)+1}: no {group}. Describe the visual evidence in absent")
    if not {"head","body"} <= used or (human and "face" not in used):
        raise ValueError("Base form, head and human identity cannot be dropped")
    if human:
        feats = {i["feature"] for i in items.values() if i["mode"] != "omit"}
        for f in ("skull", "jaw", "chin", "neck", "eye", "brow", "nose", "mouth", "ear", "finger"):
            if structural_profile(f,views):
                features=[(n,i) for n,i in items.items() if i["feature"]==f and i["mode"]!="omit"]
                for v,row in views.items():
                    angle=row.get("view",v)
                    if angle=="back" or (f=="nose" and not angle.startswith("side")):
                        continue
                    if any(isinstance(i["views"][v],list) for _,i in features):
                        continue
                    for name,i in features:
                        if not covering_items(items,i,v):
                            raise ValueError(f"{name}/{v}: trace the continuous profile or name the visible covering item in hidden")
            if f not in feats and not confirmed_absence(plan,f,views):
                if structural_profile(f,views):
                    raise ValueError(f"Trace the {f} along the face profile even without an ink line, document its actual covering, or cite a verified user decision to omit it")
                raise ValueError(f"Map each visible {f} or use hidden for covered anatomy. For real omissions supply absent and absence_views or the explicit user decision")
        paired_inventory(plan,views)
    if not human and humanoid_frame(parts,items):
        raise ValueError("A humanoid face with articulated limbs needs the human regional checks, even on a stylized character")
    if not human and not valid_text(plan.get("nonhuman_evidence"), 5):
        raise ValueError("Describe the observable nonhuman structural differences in nonhuman_evidence")


def measurement_inputs(table):
    """Hash every semantic input. validate_board still checks all explanations."""
    if not isinstance(table,dict):
        raise ValueError("measurements.json must map measurement keys to rows")
    return {key:({k:v for k,v in row.items() if k!="why"}
                 if isinstance(row,dict) and row.get("source") in ("unknown","inferred") else row)
            for key,row in table.items()}


def checked_joins(plan):
    joins={}
    if not isinstance(plan.get("joins",[]),list):
        raise ValueError("joins must list the reviewed contacts")
    for record in plan.get("joins",[]):
        if not isinstance(record,dict) or not valid_text(record.get("why"),6) or record.get("kind") not in ("opening","attachment","lining"):
            raise ValueError("Declare the exact approved join, kind and reason at this location")
        pair=(record.get("outer"),record.get("inner"))
        if (not all(isinstance(n,str) and n.strip() for n in pair) or pair in joins or
                pair[0]==pair[1] or not record.get("contact")):
            raise ValueError("Each join needs one distinct garment/underlayer pair and a contact signature")
        joins[pair]=record
    return joins


def join_inputs(plan):
    return [{k:v for k,v in row.items() if k!="why"} for _,row in sorted(checked_joins(plan).items())]


def border_inputs(plan):
    out={}
    explicit=plan.get("other_borders",{})
    if not isinstance(explicit,dict):
        raise ValueError("other_borders must map view names to the reviewed lighting changes")
    for view,borders in explicit.items():
        if not isinstance(borders,dict):
            raise ValueError(f"{view}: other_borders must map each lighting edge to a note")
        out[view]={}
        for key,row in borders.items():
            if not isinstance(row,dict) or not valid_text(row.get("why"),6):
                raise ValueError(f"{view}/{key}: explain why the open edge is a lighting change")
            out[view][key]={k:v for k,v in row.items() if k!="why"}
    return out


def region_bindings(plan,views):
    """Resolve corrections against the original, sealed perimeter and pin evidence."""
    assignments=plan.get("region_owners",{})
    if not isinstance(assignments,dict) or set(assignments)-set(views):
        raise ValueError("Use measured view names in region_owners")
    result={}
    for view,row in views.items():
        patches=row.get("audit",{}).get("regions",{})
        explicit=assignments.get(view,{})
        if not isinstance(explicit,dict) or set(explicit)-set(patches):
            raise ValueError(f"{view}: use current patch ids from regions.json in region_owners")
        owners=result[view]={}
        for key,patch in patches.items():
            name=explicit.get(key,patch.get("automatic",patch["item"]))
            eligible=patch.get("eligible",[patch["item"]])
            if not name or name not in eligible:
                raise ValueError(f"{view}/{key}: choose a supported owner from {eligible} or trace the missing item")
            owners[key]=name
    return result


def ownership(plan, view):
    own = {}
    def register(name, group, item):
        if name in own:
            raise ValueError(f"{view}/{name}: choose a distinct path for each item, already assigned to {own[name][1]}")
        own[name] = (group, item)
    paths = plan.get("silhouette", {}).get(view)
    if not isinstance(paths, list) or not paths:
        raise ValueError(f"5.1 {view}: explicitly select one or more complete silhouette paths")
    for n in paths:
        register(n, "silhouette", "whole")
    for item, entry in plan["items"].items():
        names = entry["views"][view]
        if isinstance(names, list):
            for n in names:
                register(n, entry["group"], item)
    return own


def part_dependencies(plan, unit):
    """Direct fit dependencies only. The layer/outline pass covers later occluders."""
    role, parts = plan["parts"][unit], plan["parts"]
    linked = {
        "mass": {"head"}, "fringe": {"head","mass"}, "back": {"head","mass"}, "locks": {"head","mass"},
        "trunk": {"head"}, "arms": {"trunk"}, "hands": {"arms","trunk"}, "legs": {"trunk"}, "feet": {"legs"},
        "layer": {"trunk","body","arms","legs"}, "shoes": {"feet","legs","body"}, "prop": {"hands","head"},
    }.get(role, set())
    extra = plan.get("contacts", {}).get(unit, [])
    if set(extra) - parts.keys():
        raise ValueError(f"{unit}: unknown contact in plan.json")
    return {unit, *extra} | {k for k,r in parts.items() if r in linked}
