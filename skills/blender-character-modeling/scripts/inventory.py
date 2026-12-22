import json

GROUPS = ("face", "hair", "body", "clothes", "accessories")
FEATURES = {
    "face": ("skull", "eye", "iris", "lash", "brow", "nose", "mouth", "ear"),
    "hair": ("hair",),
    "body": ("hand",),
}
KEYS = {"name", "outlines", "on", "assumed", "painted", "color_at"}
TWIN = " mirrored"


def facing(side):
    return "side" if side.startswith("side") else "front"


class Inventory:
    def __init__(self, data, views):
        self.data, self.views = data, views
        self.items, self.group_of, self.owners = {}, {}, {}
        wrong = [f"unknown key {key!r}, use {GROUPS} and absent" for key in set(data) - {*GROUPS, "absent"}]
        absent = {str(k).lower(): v for k, v in data.get("absent", {}).items()}
        for order, group in enumerate(GROUPS):
            items = data.get(group, [])
            if not items and not absent.get(group):
                wrong.append(f'{group}: list its items, or say in "absent" why the character has none')
            for item in items:
                wrong += self.take(item, group, order)
            names = [str(item.get("name", "")).lower() for item in items]
            for feature in FEATURES.get(group, ()) if items else ():
                if not any(feature in name for name in names) and not absent.get(feature):
                    wrong.append(f'{group}: no item is named after the {feature}. Add it, or say in "absent" why it is not there')
        if wrong:
            raise ValueError("The inventory is not complete:\n- " + "\n- ".join(wrong))

    def take(self, item, group, order):
        name = item.get("name")
        if not isinstance(name, str) or not name or name in self.items:
            return [f"{group}: every item needs its own name, check {name!r}"]
        wrong = []
        if set(item) - KEYS:
            wrong.append(f"{name}: unknown keys {sorted(set(item) - KEYS)}. Allowed: {sorted(KEYS)}")
        outlines = item.get("outlines", {})
        lost = set(outlines) - set(self.views)
        if lost or not all(isinstance(v, list) and v for v in outlines.values()):
            return [*wrong, f"{name}: outlines maps a view to the curves drawn in it. Views: {sorted(self.views)}"]
        seen = {facing(self.views[view]) for view in outlines}
        if not outlines and not item.get("assumed"):
            wrong.append(f'{name}: name its outlines, or say in "assumed" why no view shows it')
        elif len(seen) == 1 and not (item.get("on") or item.get("assumed") or item.get("painted")):
            wrong.append(f'{name}: one direction cannot place it. Outline it in a side view as well, or name the item it lies on in "on"')
        if item.get("on") is not None and item["on"] not in self.items:
            wrong.append(f"{name}: {item['on']!r} has to be listed before what lies on it")
        place = item.get("color_at")
        if outlines and (not isinstance(place, list) or len(place) != 3 or place[0] not in self.views):
            wrong.append(f"{name}: color_at gives a view and an [across, z] spot on its plain color, as [view, across, z]")
        self.items[name] = item
        self.group_of[name] = order
        for view, curves in outlines.items():
            for curve in curves:
                self.owners.setdefault(f"{view}/{curve}", []).append(name)
        return wrong

    def adopt(self, drawn):
        for line in drawn:
            if line not in self.owners and line.removesuffix(TWIN) in self.owners:
                self.owners[line] = self.owners[line.removesuffix(TWIN)]

    def group_of_line(self, line):
        return min(self.group_of[name] for name in self.owners[line])

    def progress(self, drawn):
        rows = []
        for order, group in enumerate(GROUPS):
            wanted = [line for line in self.owners if self.group_of_line(line) == order]
            rows.append((group, wanted, [line for line in wanted if line not in drawn]))
        return rows

    def check_order(self, drawn):
        self.adopt(drawn)
        loose = sorted(set(drawn) - set(self.owners))
        if loose:
            raise ValueError(f"No item of the inventory owns these curves: {loose}. Add them to an item")
        rows = self.progress(drawn)
        for order, (group, _, missing) in enumerate(rows):
            later = [line for line in drawn if self.group_of_line(line) > order]
            if missing and later:
                raise ValueError(
                    f"Finish the outlines of the {group} first. Still missing: {missing}. "
                    f"These belong to a later group: {sorted(later)[:8]}"
                )
        return rows

    def solid(self):
        return [name for name, item in self.items.items() if not item.get("painted")]


def read_inventory(path, views):
    with path.open(encoding="utf-8") as fp:
        return Inventory(json.load(fp), views)
