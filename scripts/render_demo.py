"""Render the demo video (assets/demo.mp4) from live simulation runs."""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Rectangle, FancyBboxPatch
from matplotlib.animation import FFMpegWriter

from cleanroom_amr.facility import (WALL, GRADE_D, GRADE_C, GRADE_B, GRADE_A, MAL, PAL)
from cleanroom_amr.planner import astar, naive_passable
from cleanroom_amr.compliance import check_path, PURGE_STEPS
from cleanroom_amr.sim import run_mission
from cleanroom_amr.experiment import setup, policy_table, mission_audit, BLOCK_AIRLOCK

FPS = 12
OUT = pathlib.Path("assets/demo.mp4")
NAVY, INK, MUTED, RED, GREEN = "#14213d", "#1f2933", "#52606d", "#c0392b", "#1e8449"
COLORS = {WALL: "#2f3640", GRADE_D: "#e8eef5", GRADE_C: "#cfe3f1", GRADE_B: "#a9cfe9",
          GRADE_A: "#f5cdc8", MAL: "#7fd19b", PAL: "#f5a65b"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})

fac, EXTRA, Q, POL = setup()
THR = POL.threshold
RESULTS = policy_table(POL, EXTRA)
AUDIT = mission_audit(fac, POL)

fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
writer = FFMpegWriter(fps=FPS, bitrate=4000)

RULES = [
    "R1  Never enter Grade A (isolator) or walls",
    "R2  Never use a PAL (Personnel Airlock)",
    "R3  Change grade only through a MAL",
    f"R4  Dwell {PURGE_STEPS} s in each MAL for interlock purge",
    "R5  Never enter an occupied MAL",
]


def frame(n=1):
    for _ in range(n):
        writer.grab_frame()


def badge(f):
    f.text(0.985, 0.975, "SIMULATED PROOF OF CONCEPT", ha="right", va="top", fontsize=9,
           color="white", weight="bold",
           bbox=dict(boxstyle="round,pad=0.35", fc="#7b2cbf", ec="none"))


def draw_map(caption, subtitle):
    fig.clf()
    badge(fig)
    fig.text(0.02, 0.955, caption, fontsize=17, weight="bold", color=INK, va="top")
    fig.text(0.02, 0.905, subtitle, fontsize=11.5, color=MUTED, va="top")
    ax = fig.add_axes([0.02, 0.04, 0.62, 0.83])
    keys = sorted(COLORS)
    cmap = ListedColormap([COLORS[k] for k in keys])
    ax.imshow(fac.grid, cmap=cmap, vmin=0, vmax=len(keys) - 1, origin="lower",
              interpolation="nearest", extent=(-0.5, fac.grid.shape[1] - 0.5, -0.5, fac.grid.shape[0] - 0.5))
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    zl = dict(fontsize=10.5, color=NAVY, weight="bold", alpha=0.75)
    ax.text(45.5, 1, "GRADE D  warehouse corridor", ha="right", **zl)
    ax.text(45.5, 13, "GRADE C  compounding / prep", ha="right", **zl)
    ax.text(42.5, 23.3, "GRADE B", ha="right", **zl)
    ax.text(32, 25.4, "GRADE A\nisolator", ha="center", va="center", fontsize=9.5, color=RED, weight="bold")
    for al in fac.airlocks.values():
        col = GREEN if al.kind == MAL else "#a04000"
        ax.text(al.x + 0.9, al.y0 + 1, al.name, fontsize=9, color="white", weight="bold", va="center",
                bbox=dict(boxstyle="round,pad=0.2", fc=col, ec="none"))
    ax.plot(*fac.start, marker="s", ms=11, color=NAVY)
    ax.text(fac.start[0] + 1, fac.start[1] - 1.6, "Start: pallet dispatch", fontsize=9, color=NAVY)
    ax.plot(*fac.goal, marker="*", ms=17, color="#f1c40f", mec=NAVY)
    ax.text(fac.goal[0] + 1.1, fac.goal[1] + 0.9, "Goal: Grade B staging", fontsize=9, color=NAVY, va="center")
    side = fig.add_axes([0.66, 0.04, 0.32, 0.83]); side.axis("off")
    side.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.02",
                                  fc="#f7f9fb", ec="#d9e2ec", transform=side.transAxes))
    return ax, side


def panel(side, rules_hit=None):
    side.text(0.05, 0.965, "GMP CONSTRAINTS (hard rules)", fontsize=10.5, weight="bold", color=INK, va="top")
    for i, r in enumerate(RULES):
        c = RED if rules_hit and i in rules_hit else MUTED
        side.text(0.05, 0.915 - i * 0.042, r, fontsize=9.3, color=c, va="top",
                  weight="bold" if rules_hit and i in rules_hit else "normal")
    side.text(0.05, 0.69, "STATUS", fontsize=10.5, weight="bold", color=INK, va="top")
    status = side.text(0.05, 0.645, "", fontsize=10.5, color=INK, va="top", family="DejaVu Sans Mono", linespacing=1.5)
    side.text(0.05, 0.43, "AUDIT LOG", fontsize=10.5, weight="bold", color=INK, va="top")
    log = side.text(0.05, 0.385, "", fontsize=8.6, color=INK, va="top", family="DejaVu Sans Mono", linespacing=1.45)
    return status, log


def play_mission(caption, subtitle, timeline, policy_note=""):
    ax, side = draw_map(caption, subtitle)
    status, log = panel(side)
    plan_ln, = ax.plot([], [], ls="--", lw=2, color=NAVY, alpha=0.55)
    trail_ln, = ax.plot([], [], lw=3, color=GREEN)
    robot = ax.scatter([], [], s=230, c=NAVY, edgecolors="white", linewidths=2, zorder=5)
    al = fac.airlocks[BLOCK_AIRLOCK]
    block = Rectangle((al.x - 0.5, al.y0 - 0.5), 1, 3, fc=RED, ec=RED, alpha=0.0, zorder=4)
    ax.add_patch(block)
    btxt = ax.text(al.x - 1.3, al.y0 + 1, "", fontsize=9.5, color=RED, weight="bold", ha="right", va="center")
    trail = []
    for f in timeline:
        if not trail or trail[-1] != f["pos"]:
            trail.append(f["pos"])
        if f["path"]:
            plan_ln.set_data([p[0] for p in f["path"]], [p[1] for p in f["path"]])
        trail_ln.set_data([p[0] for p in trail], [p[1] for p in trail])
        robot.set_offsets([f["pos"]])
        robot.set_color(RED if f["status"] in ("Blocked", "Waiting") else ("#7b2cbf" if f["status"] == "Purge" else NAVY))
        robot.set_edgecolor("white")
        active = bool(f["blocked"])
        block.set_alpha(0.75 if active else 0.0)
        btxt.set_text("OCCUPIED" if active else "")
        dec = ""
        if f["status"] in ("Blocked", "Waiting"):
            dec = f"\nDecision : WAIT ({f['waited']} s < {THR} s)" if f["waited"] < THR else ""
        if f["status"] == "Rerouting":
            dec = "\nDecision : REROUTE via MAL-2"
        status.set_text(f"Time     : {f['t']:>3} s\nState    : {f['status']}\nWaited   : {f['waited']} s{dec}"
                        + (f"\n{policy_note}" if policy_note else ""))
        log.set_text("\n".join(f["log"][-9:]))
        frame(3 if f["status"] == "Rerouting" else 1)
    frame(int(FPS * 2.5))


def card(title, lines, sub=None, secs=5):
    fig.clf(); badge(fig)
    fig.text(0.07, 0.72, title, fontsize=30, weight="bold", color=INK)
    if sub:
        fig.text(0.07, 0.64, sub, fontsize=15, color=MUTED)
    for i, l in enumerate(lines):
        fig.text(0.07, 0.52 - i * 0.065, l, fontsize=14.5, color=INK)
    frame(int(FPS * secs))


with writer.saving(fig, str(OUT), dpi=100):
    # Title
    card("Cleanroom AMR Material Transfer",
         ["GMP zone-constrained A* path planning",
          "Q-learning wait-or-reroute decisions at blocked airlocks",
          "Independent compliance checker with an audit trail",
          "Python, NumPy, Matplotlib  |  ROS2 / Nav2 port planned"],
         sub="AMR (Autonomous Mobile Robot) for pharmaceutical manufacturing", secs=5)

    # Scene 1: nominal
    play_mission("Scene 1: Nominal transfer",
                 "Grade D to Grade B through MAL-1 and MAL-3, with purge dwell inside each MAL (Material Airlock)",
                 run_mission(fac))

    # Scene 2: shortcut refused
    naive = astar(fac, fac.start, fac.goal, passable=naive_passable)
    comp = astar(fac, fac.start, fac.goal)
    viol = check_path(fac, naive)
    ax, side = draw_map("Scene 2: Unsafe shortcut refused",
                        f"Shortest path ({len(naive)-1} cells) cuts through personnel airlocks. The checker rejects it.")
    status, log = panel(side, rules_hit={1})
    rl, = ax.plot([], [], ls="--", lw=3, color=RED)
    gl, = ax.plot([], [], lw=3, color=GREEN)
    for i in range(1, len(naive) + 1):
        rl.set_data([p[0] for p in naive[:i]], [p[1] for p in naive[:i]])
        status.set_text(f"Planner  : naive shortest path\nLength   : {i-1} cells")
        frame(1)
    status.set_text(f"Planner  : naive shortest path\nLength   : {len(naive)-1} cells\nVerdict  : REJECTED ({len(viol)} violations)")
    log.set_text("\n".join(["REJECT naive route"] + [v.replace(" (PAL (Personnel Airlock))", "").replace(", forbidden for material robot", "\n  forbidden for material") for v in viol]))
    frame(FPS * 3)
    for i in range(1, len(comp) + 1):
        gl.set_data([p[0] for p in comp[:i]], [p[1] for p in comp[:i]])
        frame(1)
    status.set_text(f"Planner  : GMP-constrained A*\nLength   : {len(comp)-1} cells (+{len(comp)-len(naive)})\nVerdict  : APPROVED (0 violations)")
    log.set_text(log.get_text() + "\n\nAPPROVE compliant route\n  MAL-1 -> MAL-3, 0 violations")
    frame(FPS * 4)

    # Scene 3: short blockage, policy waits
    play_mission("Scene 3: MAL-1 briefly occupied (6 s)",
                 f"The learned policy waits. Rerouting via MAL-2 would cost +{EXTRA} s.",
                 run_mission(fac, POL, BLOCK_AIRLOCK, 6), policy_note=f"Policy   : wait up to {THR} s")

    # Scene 4: long blockage, policy reroutes
    play_mission("Scene 4: MAL-1 occupied long-term (120 s)",
                 f"The duration is unknown to the robot. After {THR} s the Q-learning policy reroutes via MAL-2.",
                 run_mission(fac, POL, BLOCK_AIRLOCK, 120), policy_note=f"Policy   : wait up to {THR} s")

    # Results
    fig.clf(); badge(fig)
    fig.text(0.04, 0.93, "Results (simulation, reproducible: scripts/evaluate.py)", fontsize=19, weight="bold", color=INK)
    ax1 = fig.add_axes([0.06, 0.14, 0.42, 0.66])
    names = ["Always wait", "Reroute immediately", "Q-learning policy", "Oracle (knows duration)"]
    means = [RESULTS[n]["mean"] for n in names]
    p95 = [RESULTS[n]["p95"] for n in names]
    x = np.arange(len(names))
    ax1.bar(x - 0.2, means, 0.4, color=["#9aa5b1", "#9aa5b1", GREEN, "#cbd2d9"], label="Mean delay")
    ax1.bar(x + 0.2, p95, 0.4, color=["#52606d", "#52606d", "#145a32", "#9aa5b1"], label="95th percentile")
    for i, (m, p) in enumerate(zip(means, p95)):
        ax1.text(i - 0.2, m + 2, f"{m:.1f}", ha="center", fontsize=10)
        ax1.text(i + 0.2, p + 2, f"{p:.0f}", ha="center", fontsize=10)
    ax1.set_xticks(x); ax1.set_xticklabels(["Always\nwait", "Reroute\nimmediately", "Q-learning\npolicy", "Oracle\n(upper bound)"])
    ax1.set_ylabel("Delay vs. unblocked mission (s)")
    ax1.set_title("Blocked-airlock delay, 5,000 sampled blockages", fontsize=12)
    ax1.legend(frameon=False); ax1.spines[["top", "right"]].set_visible(False)
    qm, aw, rn = RESULTS["Q-learning policy"]["mean"], RESULTS["Always wait"]["mean"], RESULTS["Reroute immediately"]["mean"]
    t = fig.add_axes([0.54, 0.12, 0.43, 0.7]); t.axis("off")
    rows = [
        f"{(1 - qm/aw)*100:.0f}% lower mean delay than always waiting",
        f"{(1 - qm/rn)*100:.0f}% lower mean delay than rerouting immediately",
        f"{(1 - RESULTS['Q-learning policy']['p95']/RESULTS['Always wait']['p95'])*100:.0f}% lower 95th-percentile delay than always waiting",
        f"Within {qm - RESULTS['Oracle (knows duration)']['mean']:.1f} s of an oracle that knows the duration",
        f"Learned threshold: wait {THR} s, matches brute-force optimum",
        f"Compliance audit: {AUDIT['runs']} full missions, {AUDIT['violations']} violations",
        "",
        "Assumptions: 1 cell = 0.5 m, 1 step = 1 s, blockage model",
        "50% short (3-10 s) / 50% long (60-150 s). Illustrative, not site data.",
    ]
    for i, r in enumerate(rows):
        t.text(0, 0.95 - i * 0.1, r, fontsize=13 if i < 6 else 11, color=INK if i < 6 else MUTED,
               weight="bold" if i < 2 else "normal", va="top")
    frame(FPS * 8)

    card("Next phase", [
        "Port planner to ROS2 (Robot Operating System 2) Nav2 with keepout filter masks",
        "Gazebo / Isaac Sim digital twin with door interlock signals",
        "Replace the blockage model with logged MES (Manufacturing Execution System) data",
        "Validate on a TurtleBot 4 in a taped-out mock suite",
        "21 CFR Part 11 style signed audit records",
    ], sub="Scope: simulated proof of concept. Not validated for GMP use.", secs=6)

print("wrote", OUT)
