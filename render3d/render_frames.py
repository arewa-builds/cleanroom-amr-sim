"""Render planned frames. Usage: blender -b -P render3d/render_frames.py -- OUTDIR [preview] [only=a,b]"""
import sys, json, math, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from build_scene import build_all, DATA

argv = sys.argv[sys.argv.index("--") + 1:]
out = pathlib.Path(argv[0]); out.mkdir(parents=True, exist_ok=True)
preview = "preview" in argv
only = next((a.split("=", 1)[1].split(",") for a in argv if a.startswith("only=")), None)
F = json.loads((pathlib.Path(__file__).parent / "frames.json").read_text())
S = build_all(res=(480, 270) if preview else (960, 540), samples=4 if preview else 12)
M = S["M"]; cam = S["cam"]
LAMP = {"green": M["st_green"], "red": M["st_red"], "purple": M["st_purple"], "amber": M["st_amber"]}


def apply(f):
    x, y, h = f["robot"]
    S["robot"].location = (x, y, 0); S["robot"].rotation_euler = (0, 0, h)
    S["status"].data.materials[0] = LAMP[f["status_col"]]
    S["occupant"].location = (f["occupant"][0], f["occupant"][1], 0)
    for key, frac in f["doors"].items():
        name, side = key.split("|")
        a = DATA["airlocks"][name]
        for root, sx in S["doors"][(name, side)]:
            root.location.x = a["x"] + sx * (0.26 + 0.5 * frac)
    for name, col in f["lamps"].items():
        for l in S["lamps"][name]:
            l.data.materials[0] = LAMP[col]
    cam.location = f["cam"]
    d = Vector(f["target"]) - Vector(f["cam"]); cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


jobs = [f for seq in ("short", "long") for f in F[seq]]
if only:
    jobs = [f for f in jobs if f["file"] in only]
for f in jobs:
    dst = out / f["file"]
    if dst.exists():
        continue
    apply(f)
    t = time.time()
    bpy.context.scene.render.filepath = str(dst)
    bpy.ops.render.render(write_still=True)
    print(f"DONE {f['file']} {time.time() - t:.1f}s", flush=True)
