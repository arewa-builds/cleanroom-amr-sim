"""Render a comparison sheet of robot body designs (assets/robot_options.png)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from cleanroom_amr.facility import build_facility, WALL, GRADE_D, GRADE_C, GRADE_B, GRADE_A, MAL, PAL
from cleanroom_amr.robots import DESIGNS, RobotBody

COLORS = {WALL: "#2f3640", GRADE_D: "#e8eef5", GRADE_C: "#cfe3f1", GRADE_B: "#a9cfe9",
          GRADE_A: "#f5cdc8", MAL: "#7fd19b", PAL: "#f5a65b"}
plt.rcParams.update({"font.family": "DejaVu Sans"})
fac = build_facility()
cmap = ListedColormap([COLORS[k] for k in sorted(COLORS)])

fig = plt.figure(figsize=(16, 8.6), dpi=100)
fig.text(0.02, 0.965, "Robot body options", fontsize=22, weight="bold", color="#1f2933", va="top")
fig.text(0.02, 0.925, "Top-down view. Left: close-up. Right: actual size in the video, approaching MAL-1. Status light turns red when blocked.",
         fontsize=12, color="#52606d", va="top")
for i, (key, (title, desc, _)) in enumerate(DESIGNS.items()):
    r, c = divmod(i, 3)
    x0, y0 = 0.02 + c * 0.33, 0.48 - r * 0.42
    fig.text(x0, y0 + 0.31, title, fontsize=14, weight="bold", color="#1f2933")
    fig.text(x0, y0 + 0.285, desc, fontsize=10, color="#52606d")
    a = fig.add_axes([x0, y0, 0.15, 0.24]); a.set_xlim(-1.8, 1.8); a.set_ylim(-1.8, 1.8)
    a.set_aspect("equal"); a.axis("off")
    a.add_patch(plt.Rectangle((-1.8, -1.8), 3.6, 3.6, fc="#f7f9fb", ec="#d9e2ec"))
    RobotBody(a, key, size=1.6 if key == "tugger" else 2.4).set_pose(0.9 if key == "tugger" else 0, 0, 0)
    b = fig.add_axes([x0 + 0.155, y0, 0.15, 0.24])
    b.imshow(fac.grid, cmap=cmap, vmin=0, vmax=6, origin="lower", interpolation="nearest",
             extent=(-0.5, 47.5, -0.5, 27.5))
    b.set_xlim(2.5, 16.5); b.set_ylim(3.5, 17.5); b.set_xticks([]); b.set_yticks([])
    rb = RobotBody(b, key, size=1.8); rb.set_pose(9, 6.6, np.pi / 2)
    b.text(9.9, 10, "MAL-1", fontsize=9, color="white", weight="bold",
           bbox=dict(boxstyle="round,pad=0.2", fc="#1e8449", ec="none"))
fig.savefig("assets/robot_options.png")
print("ok")
