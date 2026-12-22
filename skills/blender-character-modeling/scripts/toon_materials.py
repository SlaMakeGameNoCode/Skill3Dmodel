import bpy

LOOK = {"color", "shade", "edge", "shine", "shine_at", "split", "flat", "gradient", "halo"}
HALO = {"color", "z", "tall", "teeth", "lean", "middle"}
LIGHT = (-0.42, 0.52, 0.74)
GLINT = (-0.22, 0.55, 0.80)


def linear(value):
    if isinstance(value, str):
        text = value.lstrip("#")
        if len(text) != 6:
            raise ValueError(f"Write a color as #rrggbb, not {value!r}")
        value = [int(text[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in value)


def plug(sockets, key):
    if isinstance(key, int):
        return sockets[key]
    return next(socket for socket in sockets if socket.enabled and socket.name == key)


class Graph:
    def __init__(self, material):
        if material.node_tree is None:
            material.use_nodes = True
        self.tree = material.node_tree
        self.tree.nodes.clear()

    def node(self, kind, *inputs, **settings):
        node = self.tree.nodes.new(kind)
        node.location = 220 * len(self.tree.nodes), 0
        for name, value in settings.items():
            setattr(node, name, value)
        for slot, value in inputs:
            self.feed(plug(node.inputs, slot), value)
        return node

    def feed(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = (*value, 1) if isinstance(value, tuple) and len(value) == 3 and socket.type == "RGBA" else value

    def math(self, operation, a, b=0.0):
        return self.node("ShaderNodeMath", (0, a), (1, b), operation=operation).outputs[0]

    def ramp(self, value, low, high, kind="LINEAR"):
        node = self.node("ShaderNodeMapRange", interpolation_type=kind)
        for slot, amount in (("Value", value), ("From Min", low), ("From Max", high), ("To Min", 0.0), ("To Max", 1.0)):
            self.feed(plug(node.inputs, slot), amount)
        return plug(node.outputs, "Result")

    def step(self, value, low, high):
        return self.ramp(value, low, high, "SMOOTHSTEP")

    def mix(self, factor, a, b, blend="MIX"):
        node = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for slot, value in (("Factor", factor), ("A", a), ("B", b)):
            self.feed(plug(node.inputs, slot), value)
        return plug(node.outputs, "Result")

    def lit(self, direction, normal, facing):
        x, y, z = direction
        total = self.math("ADD", self.math("MULTIPLY", normal[0], x), self.math("MULTIPLY", normal[1], y))
        return self.math("ADD", total, self.math("MULTIPLY", facing, z))

    def finish(self, color, shader=None):
        glow = self.node("ShaderNodeEmission", (0, color)).outputs[0]
        self.node("ShaderNodeOutputMaterial", (0, shader(glow) if shader else glow))


def halo(graph, position, look, name):
    extra = set(look) - HALO
    if extra or not {"color", "z", "tall"} <= set(look):
        raise ValueError(f"Material {name}: a halo needs color, z and tall, and takes only {sorted(HALO)}")
    axes = graph.node("ShaderNodeSeparateXYZ", (0, position)).outputs
    x, y = look.get("middle", (0.0, 0.0))
    angle = graph.math("ARCTAN2", graph.math("SUBTRACT", axes[0], x), graph.math("SUBTRACT", y, axes[1]))
    tall = float(look["tall"])
    wave = 0.0
    for count, share in ((float(look.get("teeth", 23)), 0.6), (float(look.get("teeth", 23)) * 2.37, 0.4)):
        tooth = graph.math("PINGPONG", graph.math("MULTIPLY", angle, count / 3.1416), 1.0)
        wave = graph.math("ADD", wave, graph.math("MULTIPLY", tooth, share))
    own = plug(graph.node("ShaderNodeObjectInfo").outputs, "Random")
    level = graph.math("ADD", graph.math("MULTIPLY", axes[1], float(look.get("lean", 0.0))), float(look["z"]))
    level = graph.math("ADD", level, graph.math("MULTIPLY", graph.math("SUBTRACT", own, 0.5), tall))
    off = graph.math("SUBTRACT", axes[2], level)
    top = graph.math("ADD", off, graph.math("MULTIPLY", wave, -0.5 * tall))
    low = graph.math("ADD", off, graph.math("MULTIPLY", wave, 1.1 * tall))
    inside = graph.math("MULTIPLY", graph.step(low, 0.0, 0.15 * tall), graph.math("SUBTRACT", 1.0, graph.step(top, 0.0, 0.15 * tall)))
    gaps = graph.math("PINGPONG", graph.math("ADD", graph.math("MULTIPLY", angle, float(look.get("teeth", 23)) / 11), own), 1.0)
    return graph.math("MULTIPLY", inside, graph.step(gaps, 0.22, 0.4))


def toon(name, look):
    extra = set(look) - LOOK
    if extra or not ("color" in look or "gradient" in look):
        raise ValueError(f"Material {name}: give a color or a gradient, and only {sorted(LOOK)}. Unknown: {sorted(extra)}")
    material = bpy.data.materials.new(name)
    graph = Graph(material)
    geometry = graph.node("ShaderNodeNewGeometry")
    stops = look.get("gradient")
    if stops:
        stops = sorted((float(z), linear(c)) for z, c in stops)
        low, high = stops[0][0], stops[-1][0]
        height = graph.node("ShaderNodeSeparateXYZ", (0, geometry.outputs["Position"])).outputs[2]
        ramp = graph.node("ShaderNodeValToRGB", (0, graph.ramp(height, low, high)))
        marks = ramp.color_ramp.elements
        while len(marks) < len(stops):
            marks.new(0.5)
        for mark, (z, c) in zip(marks, stops):
            mark.position, mark.color = (z - low) / (high - low), (*c, 1)
        color, plain = ramp.outputs[0], stops[len(stops) // 2][1]
    else:
        color = plain = linear(look["color"])
    material.diffuse_color = (*plain, 1)
    if not look.get("flat"):
        view = graph.node("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
        graph.feed(plug(view.inputs, "Vector"), geometry.outputs["Normal"])
        normal = graph.node("ShaderNodeSeparateXYZ", (0, view.outputs["Vector"])).outputs
        turned = graph.node("ShaderNodeLayerWeight", (0, 0.5)).outputs["Facing"]
        facing = graph.math("SUBTRACT", 1.0, turned)
        if "shade" in look:
            low, high = look.get("split", (0.30, 0.52))
            shade = linear(look["shade"])
            if stops:
                ratio = tuple(s / max(c, 1e-4) for s, c in zip(shade, plain))
                shade = graph.mix(1.0, color, ratio, "MULTIPLY")
            color = graph.mix(graph.step(graph.lit(LIGHT, normal, facing), low, high), shade, color)
        if "shine" in look:
            at = float(look.get("shine_at", 0.93))
            color = graph.mix(graph.step(graph.lit(GLINT, normal, facing), at, min(at + 0.05, 1.0)), color, linear(look["shine"]))
        if "halo" in look:
            ring = halo(graph, geometry.outputs["Position"], look["halo"], name)
            ring = graph.math("MULTIPLY", ring, graph.step(facing, 0.25, 0.6))
            color = graph.mix(ring, color, linear(look["halo"]["color"]))
        if "edge" in look:
            color = graph.mix(graph.math("MULTIPLY", graph.step(turned, 0.62, 0.95), 0.75), color, linear(look["edge"]))
    graph.finish(color)
    return material


def ink(color):
    material = bpy.data.materials.new("Outline")
    graph = Graph(material)
    back = graph.node("ShaderNodeNewGeometry").outputs["Backfacing"]
    bare = plug(graph.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="bare").outputs, "Factor")
    back = graph.math("MAXIMUM", back, graph.math("GREATER_THAN", bare, 0.4))
    clear = graph.node("ShaderNodeBsdfTransparent").outputs[0]
    graph.finish(linear(color), lambda glow: graph.node("ShaderNodeMixShader", (0, back), (1, glow), (2, clear)).outputs[0])
    material.diffuse_color = (*linear(color), 1)
    material.use_backface_culling = True
    return material


def draw_outline(obj, material, width):
    obj.data.materials.append(material)
    shell = obj.modifiers.new("Outline", "SOLIDIFY")
    shell.thickness = width
    shell.offset = 1
    shell.use_flip_normals = True
    shell.use_rim = False
    shell.material_offset = len(obj.data.materials) - 1
