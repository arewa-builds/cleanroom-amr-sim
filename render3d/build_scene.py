"""Blender scene builder: GMP cleanroom suite + autonomous pallet stacker AMR.

Static geometry is merged per material (fast build, fast render sync).
1 grid cell = 1.0 m.
"""
import bpy, bmesh, json, math, random, pathlib
from mathutils import Vector, Matrix

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "render3d" / "scenes.json").read_text())
GRID = DATA["grid"]
H, W = len(GRID), len(GRID[0])
WALL, GD, GC, GB, GA, MAL, PAL = range(7)
WALL_H = 3.2
rng = random.Random(4)


def reset(res=(1280, 720), samples=12):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"; c.samples = samples
    c.use_adaptive_sampling = True; c.adaptive_threshold = 0.08
    c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 3; c.diffuse_bounces = 1; c.glossy_bounces = 1
    c.transmission_bounces = 2; c.transparent_max_bounces = 4
    c.use_fast_gi = True; c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 1.0
    sc.render.use_persistent_data = True
    sc.render.threads_mode = "AUTO"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = -0.5
    world = bpy.data.worlds.new("World"); sc.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.20, 0.22, 0.25, 1); bg.inputs[1].default_value = 0.6


# ---------------------------------------------------------------- materials
def _noise_color(nt, p, c1, c2, scale, rough):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 10; nz.inputs["Roughness"].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(tc.outputs["Generated"] if False else tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = rough * 0.5; mr.inputs["To Max"].default_value = rough * 1.6
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], p.inputs["Roughness"])


def mat(name, color, rough=0.5, metal=0.0, emit=None, es=0.0, alpha=1.0, noise=None, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Alpha"].default_value = alpha
    p.inputs["Coat Weight"].default_value = coat
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1); p.inputs["Emission Strength"].default_value = es
    if noise:
        _noise_color(nt, p, color, noise[1], noise[0], rough)
    if alpha < 1:
        m.blend_method = "BLEND"
    return m


def materials():
    M = {}
    M["concrete"] = mat("concrete", (0.20, 0.21, 0.22), 0.2, noise=(2.2, (0.31, 0.31, 0.30)), coat=0.3)
    M["epoxyC"] = mat("epoxyC", (0.62, 0.68, 0.72), 0.16, noise=(5.0, (0.67, 0.72, 0.76)), coat=0.4)
    M["epoxyB"] = mat("epoxyB", (0.78, 0.82, 0.85), 0.14, noise=(5.0, (0.83, 0.86, 0.88)), coat=0.4)
    M["panel"] = mat("panel", (0.83, 0.85, 0.86), 0.35)
    M["perim"] = mat("perim", (0.32, 0.34, 0.36), 0.6, noise=(1.5, (0.56, 0.57, 0.58)))
    M["ceiling"] = mat("ceiling", (0.12, 0.13, 0.14), 0.8)
    M["fixture"] = mat("fixture", (1, 1, 1), 0.3, emit=(1.0, 0.95, 0.88), es=6)
    M["trim"] = mat("trim", (0.55, 0.58, 0.6), 0.25, 0.9)
    M["yellow"] = mat("yellow", (0.95, 0.70, 0.04), 0.45)
    M["white_paint"] = mat("white_paint", (0.92, 0.92, 0.9), 0.5)
    M["navy_paint"] = mat("navy_paint", (0.08, 0.12, 0.25), 0.5)
    M["green_floor"] = mat("green_floor", (0.10, 0.50, 0.25), 0.4)
    M["orange_floor"] = mat("orange_floor", (0.90, 0.42, 0.06), 0.4)
    M["red_paint"] = mat("red_paint", (0.70, 0.06, 0.05), 0.4)
    M["rack_blue"] = mat("rack_blue", (0.04, 0.13, 0.38), 0.35, 0.6)
    M["rack_orange"] = mat("rack_orange", (0.85, 0.30, 0.03), 0.4, 0.5)
    M["cardboard"] = mat("cardboard", (0.52, 0.37, 0.21), 0.78, noise=(9.0, (0.62, 0.46, 0.29)))
    M["wood"] = mat("wood", (0.70, 0.52, 0.30), 0.75, noise=(18.0, (0.58, 0.42, 0.24)))
    M["wrap"] = mat("wrap", (0.88, 0.92, 0.95), 0.08, alpha=0.16)
    M["steel"] = mat("steel", (0.80, 0.81, 0.82), 0.2, 1.0)
    M["glass"] = mat("glass", (0.70, 0.82, 0.88), 0.02, alpha=0.22)
    M["robot_body"] = mat("robot_body", (0.045, 0.05, 0.055), 0.38, 0.3)
    M["robot_dark"] = mat("robot_dark", (0.015, 0.015, 0.017), 0.55)
    M["rubber"] = mat("rubber", (0.01, 0.01, 0.01), 0.85)
    M["glow_blue"] = mat("glow_blue", (0.1, 0.4, 1), 0.3, emit=(0.25, 0.6, 1.0), es=30)
    M["bin_blue"] = mat("bin_blue", (0.03, 0.10, 0.42), 0.3)
    for k, c in {"st_green": (0.1, 1, 0.3), "st_red": (1, 0.06, 0.04), "st_purple": (0.65, 0.2, 1),
                 "st_amber": (1, 0.55, 0.05)}.items():
        M[k] = mat(k, c, 0.3, emit=c, es=30)
    M["isolator"] = mat("isolator", (0.78, 0.79, 0.8), 0.12, 1.0)
    M["hazard"] = mat("hazard", (0.75, 0.08, 0.06), 0.5)
    return M


# ---------------------------------------------------------------- batching
class Batch:
    """Collects boxes per material and emits one mesh object per material."""
    def __init__(self):
        self.b = {}

    def box(self, m, c, s, rz=0.0, about=None):
        bm = self.b.setdefault(m.name, (m, bmesh.new()))[1]
        r = bmesh.ops.create_cube(bm, size=1)
        R = Matrix.Rotation(rz, 4, "Z")
        piv = Vector(about) if about else Vector(c)
        for v in r["verts"]:
            local = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2])) + Vector(c) - piv
            v.co = (R @ local) + piv

    def cyl(self, m, c, r, depth, seg=24, axis="Z"):
        bm = self.b.setdefault(m.name, (m, bmesh.new()))[1]
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=depth)
        rot = {"Z": Matrix.Identity(3), "X": Matrix.Rotation(math.pi / 2, 3, "Y"), "Y": Matrix.Rotation(math.pi / 2, 3, "X")}[axis]
        for v in res["verts"]:
            v.co = rot @ v.co + Vector(c)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.smooth = True

    def emit(self, prefix="static", bevel=None):
        out = []
        for name, (m, bm) in self.b.items():
            me = bpy.data.meshes.new(f"{prefix}_{name}"); bm.to_mesh(me); bm.free()
            o = bpy.data.objects.new(f"{prefix}_{name}", me); bpy.context.collection.objects.link(o)
            o.data.materials.append(m)
            if bevel and name in bevel:
                b = o.modifiers.new("bev", "BEVEL"); b.width = bevel[name]; b.segments = 2
                b.limit_method = "ANGLE"
            out.append(o)
        self.b = {}
        return out


def text(body, loc, size, m, rz=0.0, z=0.012):
    cu = bpy.data.curves.new("txt", "FONT"); cu.body = body; cu.size = size
    cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.extrude = 0.001
    o = bpy.data.objects.new("txt", cu); bpy.context.collection.objects.link(o)
    o.location = (loc[0], loc[1], z); o.rotation_euler = (0, 0, rz); o.data.materials.append(m)
    return o


def cell(x, y):
    return GRID[y][x] if (0 <= x < W and 0 <= y < H) else WALL


# ---------------------------------------------------------------- facility
def build_static(M, occupied):
    B = Batch()
    zone_mat = {GD: M["concrete"], GC: M["epoxyC"], GB: M["epoxyB"], GA: M["epoxyB"], MAL: M["epoxyC"], PAL: M["epoxyC"]}
    al_cells = {(a["x"], y): a for a in DATA["airlocks"].values() for y in range(a["y0"], a["y1"] + 1)}
    # floors: one box per row-run per zone
    for y in range(H):
        x = 0
        while x < W:
            z = GRID[y][x]; x0 = x
            while x < W and GRID[y][x] == z:
                x += 1
            if z != WALL:
                B.box(zone_mat[z], ((x0 + x - 1) / 2, y, -0.02), (x - x0, 1, 0.04))
    B.box(M["concrete"], (W / 2 - .5, -3, -0.02), (W + 8, 5, 0.04))  # apron south of grid
    # walls: solid cell blocks; neighbours of airlocks are trimmed to widen the airlock to 1.9 m
    for y in range(H):
        for x in range(W):
            if GRID[y][x] != WALL:
                continue
            x0, x1 = x - 0.5, x + 0.5
            if (x + 1, y) in al_cells:
                x1 -= 0.45
            if (x - 1, y) in al_cells:
                x0 += 0.45
            perim = x in (0, W - 1) or y == H - 1
            m, h = (M["perim"], 7.5) if perim else (M["panel"], WALL_H)
            B.box(m, ((x0 + x1) / 2, y, h / 2), (x1 - x0, 1, h))
    # south perimeter wall (behind the camera at dispatch; keeps reflections plausible)
    B.box(M["perim"], (W / 2 - .5, -5.6, 3.75), (W + 8, 0.3, 7.5))
    for xx in (-4.4, W + 3.4):
        B.box(M["perim"], (xx, -2.5, 3.75), (0.3, 6.5, 7.5))
    # kick plates on cleanroom walls
    for y in (8.5, 11.5, 12.5, 19.5, 20.5, 22.5):
        B.box(M["trim"], (W / 2 - .5, y + (0.02 if y % 1 == .5 and y in (8.5, 19.5) else -0.02), 0.12), (W - 2, 0.03, 0.24))
    # airlock floor colour, PAL hatch, headers
    for name, a in DATA["airlocks"].items():
        x, yc, L = a["x"], (a["y0"] + a["y1"]) / 2, a["y1"] - a["y0"] + 1
        B.box(M["green_floor"] if a["kind"] == MAL else M["orange_floor"], (x, yc, 0.003), (1.85, L, 0.006))
        if a["kind"] == PAL:
            for i in range(5):
                B.box(M["robot_dark"], (x, a["y0"] - 0.5 + 0.6 * i + 0.3, 0.007), (1.75, 0.13, 0.006))
        for yy in (a["y0"] - 0.5, a["y1"] + 0.5):
            B.box(M["trim"], (x, yy, 2.45), (1.3, 0.22, 0.28))
            for sx in (-1, 1):
                B.box(M["trim"], (x + sx * 0.56, yy, 1.15), (0.06, 0.16, 2.3))
    # Grade D: racks
    def rack(x0, y0, length, depth=1.1, levels=3):
        bays = max(1, int(length // 2.7)); bw = length / bays
        for b in range(bays + 1):
            for dy in (0, depth):
                B.box(M["rack_blue"], (x0 + b * bw, y0 + dy, 2.75), (0.09, 0.09, 5.5))
            B.box(M["rack_blue"], (x0 + b * bw, y0 + depth / 2, 0.6), (0.05, depth, 0.05))
        for lv in range(levels):
            z = 0.12 + lv * 1.7
            for dy in (0, depth):
                B.box(M["rack_orange"], (x0 + length / 2, y0 + dy, z + 0.08), (length, 0.06, 0.12))
            for b in range(bays):
                for k in range(2):
                    if rng.random() < 0.15:
                        continue
                    cx = x0 + b * bw + bw * (0.27 + 0.46 * k)
                    pallet(B, M, (cx, y0 + depth / 2, z + 0.14), math.pi / 2, h=rng.choice([0.6, 0.9, 1.2]),
                           wrap=rng.random() < 0.4)
    rack(1.0, -0.2, 13.5); rack(25.5, -0.2, 21.0); rack(27.5, 3.8, 16.0, levels=3)
    # floor clutter (kept off robot routes)
    def free(x, y, mrg=1.3):
        return all(abs(px - x) > mrg or abs(py - y) > mrg for px, py in occupied)
    for (x, y, r) in ((15.0, 2.2, 0.08), (16.6, 2.3, -0.04), (44.6, 7.0, 1.57), (3.0, 6.2, 1.5), (24.6, 7.1, 0.2)):
        if free(x, y, 1.0):
            pallet(B, M, (x, y, 0), r, h=rng.choice([0.6, 0.9, 1.2]), wrap=True)
    B.cyl(M["bin_blue"], (12.2, 6.9, 0.5), 0.3, 1.0)
    B.cyl(M["red_paint"], (12.8, 7.5, 0.36), 0.09, 0.72)
    for bx in (6.8, 11.2, 37.8, 42.2):   # bollards at MAL approaches
        B.cyl(M["yellow"], (bx, 7.6, 0.55), 0.08, 1.1)
    for (x0, x1, y) in ((1.2, 46.8, 8.35), (1.2, 46.8, 1.55)):
        B.box(M["yellow"], ((x0 + x1) / 2, y, 0.004), (x1 - x0, 0.1, 0.006))
    sx, sy = DATA["start"]
    for dx, dy, L, hz in ((0, -0.8, 1.8, 1), (0, 0.8, 1.8, 1), (-0.9, 0, 1.7, 0), (0.9, 0, 1.7, 0)):
        B.box(M["yellow"], (sx + dx, sy + dy, 0.005), (L, 0.08, 0.006) if hz else (0.08, L, 0.006))
    # Grade C equipment
    for (x, y) in ((16, 16.5), (22, 16.5), (28, 16.5), (34, 16.5)):
        if free(x, y, 1.6):
            B.box(M["steel"], (x, y, 0.9), (2.2, 0.8, 0.04))
            for dx in (-1, 1):
                for dy in (-1, 1):
                    B.box(M["steel"], (x + dx * 1.0, y + dy * 0.33, 0.45), (0.04, 0.04, 0.9))
            B.box(M["steel"], (x, y, 0.25), (2.0, 0.7, 0.02))
    for (x, y) in ((44.0, 16.6), (44.0, 13.9)):
        if free(x, y, 1.2):
            B.cyl(M["steel"], (x, y, 1.35), 0.85, 1.9, seg=48)
            B.cyl(M["steel"], (x, y, 2.4), 0.55, 0.2, seg=48)
            for a in range(3):
                ang = a * 2.094
                B.cyl(M["steel"], (x + 0.7 * math.cos(ang), y + 0.7 * math.sin(ang), 0.2), 0.05, 0.4)
    # Grade A isolator
    xs = [x for y in range(H) for x in range(W) if GRID[y][x] == GA]
    ys = [y for y in range(H) for x in range(W) if GRID[y][x] == GA]
    ax0, ax1, ay0, ay1 = min(xs) - .5, max(xs) + .5, min(ys) - .5, max(ys) + .5
    acx, acy = (ax0 + ax1) / 2, (ay0 + ay1) / 2
    B.box(M["isolator"], (acx, acy, 0.45), (ax1 - ax0 - 0.2, ay1 - ay0 - 0.2, 0.9))
    B.box(M["glass"], (acx, acy, 1.45), (ax1 - ax0 - 0.4, ay1 - ay0 - 0.4, 1.1))
    B.box(M["isolator"], (acx, acy, 2.1), (ax1 - ax0 - 0.2, ay1 - ay0 - 0.2, 0.2))
    for i in range(4):
        B.cyl(M["robot_dark"], (ax0 + 1.6 + i * 2.0, ay0 + 0.18, 1.35), 0.13, 0.06, axis="Y")
    B.box(M["hazard"], (acx, ay0 - 0.35, 0.005), (ax1 - ax0, 0.25, 0.006))
    gx, gy = DATA["goal"]
    for dx, dy, L, hz in ((0, -0.9, 2.0, 1), (0, 0.9, 2.0, 1), (-1.0, 0, 1.9, 0), (1.0, 0, 1.9, 0)):
        B.box(M["yellow"], (gx + dx, gy + dy, 0.005), (L, 0.08, 0.006) if hz else (0.08, L, 0.006))
    # Ceiling over warehouse + fixtures
    ceil = Batch()
    ceil.box(M["ceiling"], (W / 2 - .5, H / 2 - 3, 7.6), (W + 8, H + 8, 0.2))
    for x in range(3, 47, 6):
        for y in (-1.5, 2.5, 6.0, 15.0, 25.0):
            ceil.box(M["fixture"], (x, y, 7.45), (2.2, 0.35, 0.06))
    B.emit("static", bevel={"cardboard": 0.008, "wood": 0.004})
    ceiling = ceil.emit("ceiling")
    # labels
    for name, a in DATA["airlocks"].items():
        text(name, (a["x"], a["y0"] - 1.6), 0.5, M["white_paint"])
        if a["kind"] == PAL:
            text("PERSONNEL ONLY", (a["x"], a["y0"] - 2.15), 0.26, M["orange_floor"])
    text("DISPATCH", (sx, sy - 1.3), 0.3, M["yellow"])
    text("GRADE D  WAREHOUSE", (33, 6.4), 0.6, M["white_paint"])
    text("GRADE C  COMPOUNDING", (28, 13.4), 0.55, M["navy_paint"])
    text("GRADE B  FILL-FINISH", (12, 23.6), 0.42, M["navy_paint"])
    text("GRADE A ISOLATOR  NO ENTRY", (acx, ay0 - 0.75), 0.28, M["red_paint"])
    text("STAGING", (gx, gy - 1.3), 0.3, M["navy_paint"])
    return ceiling


def pallet(B, M, c, rz=0.0, h=0.9, wrap=False, load=True):
    """Euro pallet (1.2 x 0.8 m) with cartons, rotated rz about its centre."""
    cx, cy, cz = c
    def P(m, dx, dy, dz, s):
        B.box(m, (cx + dx, cy + dy, cz + dz), s, rz, about=(cx, cy, cz))
    for i in range(5):
        P(M["wood"], -0.6 + 0.075 + i * 0.2625, 0, 0.133, (0.145, 0.8, 0.022))
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            P(M["wood"], i * 0.5, j * 0.32, 0.072, (0.145, 0.145, 0.1))
        P(M["wood"], i * 0.5, 0, 0.011, (0.145, 0.8, 0.022))
    if not load:
        return
    layers = max(1, int(round(h / 0.3)))
    for lz in range(layers):
        for i in range(3):
            for j in range(2):
                jx, jy = rng.uniform(-0.01, 0.01), rng.uniform(-0.01, 0.01)
                P(M["cardboard"], -0.4 + i * 0.4 + jx, -0.2 + j * 0.4 + jy, 0.144 + 0.15 + lz * 0.3, (0.385, 0.385, 0.29))
    if wrap:
        P(M["wrap"], 0, 0, 0.144 + layers * 0.15, (1.22, 0.82, layers * 0.3 + 0.015))


# ---------------------------------------------------------------- dynamic objects
def build_robot(M):
    """Autonomous pallet stacker. Local frame: forks point +x, origin at robot centre."""
    B = Batch()
    bx = -0.55
    B.box(M["robot_body"], (bx, 0, 0.74), (0.6, 0.82, 1.32))
    B.box(M["robot_dark"], (bx, 0, 1.42), (0.54, 0.76, 0.06))
    B.box(M["robot_dark"], (bx, 0, 0.09), (0.64, 0.86, 0.14))
    B.box(M["glow_blue"], (bx, 0, 0.025), (0.58, 0.78, 0.02))
    B.box(M["glow_blue"], (bx - 0.305, 0, 0.12), (0.01, 0.6, 0.03))
    B.box(M["st_amber"], (bx + 0.2, 0.3, 1.46), (0.08, 0.1, 0.04))
    B.box(M["robot_dark"], (bx - 0.30, 0, 0.75), (0.02, 0.5, 0.5))      # rear service panel
    for sy in (-0.25, 0.25):
        B.box(M["robot_body"], (-0.18, sy, 1.2), (0.1, 0.09, 2.3))
    B.box(M["robot_body"], (-0.18, 0, 2.38), (0.18, 0.64, 0.12))
    B.cyl(M["robot_dark"], (-0.18, 0, 2.5), 0.07, 0.12)
    B.box(M["robot_body"], (-0.17, 0, 0.36), (0.2, 0.72, 0.62))
    B.box(M["robot_dark"], (-0.06, 0, 0.5), (0.04, 0.66, 0.5))
    for sy in (-0.24, 0.24):
        B.box(M["robot_body"], (0.5, sy, 0.07), (1.15, 0.17, 0.06))
        B.cyl(M["rubber"], (1.0, sy, 0.035), 0.035, 0.12, axis="Y")
    pallet(B, M, (0.5, 0, 0.1), 0.0, h=0.9, wrap=True)
    parts = B.emit("robot", bevel={"robot_body": 0.02, "cardboard": 0.008})
    root = bpy.data.objects.new("robot", None); bpy.context.collection.objects.link(root)
    for p in parts:
        p.parent = root
    # status bar is its own object so its material can be swapped per frame
    me = bpy.data.meshes.new("r_status"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.4 + bx, v.co.y * 0.07, v.co.z * 0.05 + 1.48))
    bm.to_mesh(me); bm.free()
    st = bpy.data.objects.new("r_status", me); bpy.context.collection.objects.link(st)
    st.data.materials.append(M["st_green"]); st.parent = root
    bpy.ops.object.light_add(type="POINT", location=(bx, 0, 0.06)); gl = bpy.context.active_object
    gl.data.energy = 30; gl.data.color = (0.3, 0.6, 1.0); gl.data.shadow_soft_size = 0.5; gl.parent = root
    return root, st


def build_occupant(M):
    B = Batch()
    B.box(M["steel"], (0, 0, 0.2), (0.7, 1.0, 0.1))
    B.box(M["bin_blue"], (0, -0.2, 0.5), (0.45, 0.4, 0.5))
    B.box(M["red_paint"], (0, 0.24, 0.45), (0.45, 0.36, 0.4))
    B.box(M["steel"], (0, -0.52, 0.8), (0.6, 0.04, 1.0))
    B.box(M["yellow"], (0.37, 0, 0.95), (0.02, 0.5, 0.5))
    for dx in (-0.3, 0.3):
        for dy in (-0.42, 0.42):
            B.cyl(M["rubber"], (dx, dy, 0.07), 0.07, 0.05, axis="X")
    parts = B.emit("occ")
    root = bpy.data.objects.new("occupant", None); bpy.context.collection.objects.link(root)
    for p in parts:
        p.parent = root
    root.location = (0, -100, 0)
    return root


def build_doors(M):
    doors, lamps = {}, {}
    for name, a in DATA["airlocks"].items():
        for side, yy in (("in", a["y0"] - 0.5), ("out", a["y1"] + 0.5)):
            panels = []
            for sx in (-1, 1):
                B = Batch()
                B.box(M["glass"], (0, 0, 1.12), (0.52, 0.04, 2.2))
                B.box(M["trim"], (0, 0, 2.2), (0.52, 0.06, 0.05)); B.box(M["trim"], (0, 0, 0.04), (0.52, 0.06, 0.08))
                B.box(M["trim"], (sx * 0.25, 0, 1.12), (0.03, 0.06, 2.2))
                objs = B.emit(f"door_{name}_{side}_{sx}")
                root = bpy.data.objects.new(f"door_{name}_{side}_{sx}", None); bpy.context.collection.objects.link(root)
                for o in objs:
                    o.parent = root
                root.location = (a["x"] + sx * 0.26, yy, 0)
                panels.append((root, sx))
            doors[(name, side)] = panels
            me = bpy.data.meshes.new("lamp"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
            off = -0.12 if side == "in" else 0.12
            for v in bm.verts:
                v.co = Vector((a["x"] + v.co.x * 1.0, yy + off + v.co.y * 0.03, 2.45 + v.co.z * 0.09))
            bm.to_mesh(me); bm.free()
            lamp = bpy.data.objects.new(f"lamp_{name}_{side}", me); bpy.context.collection.objects.link(lamp)
            lamp.data.materials.append(M["st_green"] if a["kind"] == MAL else M["st_amber"])
            lamps.setdefault(name, []).append(lamp)
    return doors, lamps


def build_lights():
    for x in range(3, 47, 6):
        for y in (2.5,):
            bpy.ops.object.light_add(type="AREA", location=(x, y, 7.3))
            l = bpy.context.active_object; l.data.shape = "RECTANGLE"
            l.data.size, l.data.size_y = 2.2, 9.0; l.data.energy = 650; l.data.color = (1.0, 0.95, 0.88)
    for x in range(6, 47, 10):
        for y in (16, 25):
            bpy.ops.object.light_add(type="AREA", location=(x, y, 6.8))
            l = bpy.context.active_object; l.data.shape = "RECTANGLE"
            l.data.size, l.data.size_y = 6.0, 3.0 if y == 25 else 5.0; l.data.energy = 600
            l.data.color = (0.95, 0.98, 1.0)


def build_all(res=(960, 540), samples=12):
    reset(res, samples)
    M = materials()
    occupied = {tuple(f["pos"]) for s in DATA["scenes"].values() for f in s}
    ceiling = build_static(M, occupied)
    doors, lamps = build_doors(M)
    build_lights()
    robot, status = build_robot(M)
    occ = build_occupant(M)
    cd = bpy.data.cameras.new("cam"); cd.lens = 24; cd.clip_end = 300; cd.sensor_width = 36
    cam = bpy.data.objects.new("cam", cd); bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return dict(M=M, doors=doors, lamps=lamps, robot=robot, status=status, occupant=occ, cam=cam, ceiling=ceiling)
