"""Overhead facility shot + projected 2D coordinates for path overlays."""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from build_scene import build_all, DATA
out = pathlib.Path(sys.argv[sys.argv.index("--") + 1])
S = build_all(res=(1280, 720), samples=24)
for o in S["ceiling"]:
    o.hide_render = True
sx, sy = DATA["start"]
S["robot"].location = (sx, sy, 0); S["robot"].rotation_euler = (0, 0, 3.1416)
cam = S["cam"]; cam.data.lens = 22
cam.location = (23.5, -13.5, 28); d = Vector((23.5, 12.0, 0)) - cam.location
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
sc = bpy.context.scene
sc.render.filepath = str(out / "overview.jpg"); bpy.ops.render.render(write_still=True)
def proj(pts, z=0.05):
    r = []
    for x, y in pts:
        v = world_to_camera_view(sc, cam, Vector((x, y, z)))
        r.append([v.x * 1280, (1 - v.y) * 720])
    return r
J = json.loads((pathlib.Path(__file__).parent / "scenes.json").read_text())
reroute = [f["pos"] for f in J["scenes"]["long"]]
labels = {k: proj([(a["x"], (a["y0"] + a["y1"]) / 2)], 3.4)[0] for k, a in DATA["airlocks"].items()}
(out / "overview.json").write_text(json.dumps({"naive": proj(J["naive"]), "compliant": proj(J["compliant"]),
    "reroute": proj(reroute), "labels": labels, "start": proj([J["start"]])[0], "goal": proj([J["goal"]])[0]}))
print("OVERVIEW DONE")
