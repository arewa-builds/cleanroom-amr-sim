"""Composite 3D renders + HUD + Axiom Labs watermark into the final demo video.

Pipeline: raw 960x540 renders (12 fps, 6x sim speed) -> ffmpeg motion interpolation to
24 fps at 1280x720 -> PIL overlay per frame -> H.264.
"""
import json, math, pathlib, subprocess, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/r3d")
WORK = pathlib.Path("/tmp/comp"); WORK.mkdir(exist_ok=True)
OUT = ROOT / "assets" / "demo.mp4"
D = json.loads((ROOT / "render3d" / "scenes.json").read_text())
F = json.loads((ROOT / "render3d" / "frames.json").read_text())
W, H, FPS = 1280, 720, 24
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
f = lambda p, s: ImageFont.truetype(p, s)
THR, EXTRA = D["threshold"], D["extra"]
RULES = ["R1  Never enter Grade A or walls", "R2  Never use a PAL (personnel airlock)",
         "R3  Change grade only through a MAL", "R4  4 s purge dwell inside each MAL", "R5  Never enter an occupied MAL"]
GRID = np.array(D["grid"])
COL = {0: (47, 54, 64), 1: (205, 212, 220), 2: (190, 214, 232), 3: (160, 200, 228), 4: (240, 190, 185),
       5: (90, 200, 130), 6: (245, 160, 80)}


# ---------------------------------------------------------------- watermark
def watermark(img, dark=False):
    """Axiom Labs mark: triangular 'A' glyph + wordmark, bottom-right."""
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    col = (20, 33, 61, 150) if dark else (255, 255, 255, 185)
    sh = (0, 0, 0, 0) if dark else (0, 0, 0, 90)
    x1, y1 = W - 26, H - 22
    txt = "AXIOM LABS"; ft = f(BOLD, 20)
    tw = d.textlength(txt, font=ft)
    tx = x1 - tw; ty = y1 - 22
    gx = tx - 34
    tri = [(gx, ty + 22), (gx + 13, ty - 1), (gx + 26, ty + 22)]
    for off, c in (((1, 1), sh), ((0, 0), col)):
        t2 = [(a + off[0], b + off[1]) for a, b in tri]
        d.line(t2 + [t2[0]], fill=c, width=3, joint="curve")
        d.line([(gx + 7 + off[0], ty + 14 + off[1]), (gx + 19 + off[0], ty + 14 + off[1])], fill=c, width=3)
        d.text((tx + off[0], ty - 1 + off[1]), txt, font=ft, fill=c)
    d.text((tx + 1, ty + 22), "Applied physical AI", font=f(FONT, 10), fill=col)
    return Image.alpha_composite(img.convert("RGBA"), ov)


def badge(d):
    t = "SIMULATED PROOF OF CONCEPT"; ft = f(BOLD, 12); tw = d.textlength(t, font=ft)
    d.rounded_rectangle((W - tw - 40, 16, W - 18, 40), 6, fill=(123, 44, 191, 235))
    d.text((W - tw - 29, 20), t, font=ft, fill="white")


# ---------------------------------------------------------------- minimap
CELL = 6
MINI = Image.new("RGBA", (GRID.shape[1] * CELL, GRID.shape[0] * CELL))
md = ImageDraw.Draw(MINI)
for y in range(GRID.shape[0]):
    for x in range(GRID.shape[1]):
        c = COL[int(GRID[y, x])]
        md.rectangle((x * CELL, (GRID.shape[0] - 1 - y) * CELL, x * CELL + CELL - 1, (GRID.shape[0] - y) * CELL - 1), fill=c + (255,))


def mm(x, y):
    return (x * CELL + CELL / 2, (GRID.shape[0] - 1 - y) * CELL + CELL / 2)


def minimap(trail, plan, rx, ry, col, blocked):
    m = MINI.copy(); d = ImageDraw.Draw(m)
    if blocked:
        a = D["airlocks"]["MAL-1"]
        d.rectangle((a["x"] * CELL, (GRID.shape[0] - 1 - a["y1"]) * CELL, a["x"] * CELL + CELL - 1,
                     (GRID.shape[0] - a["y0"]) * CELL - 1), fill=(220, 40, 30, 255))
    if len(plan) > 1:
        d.line([mm(*p) for p in plan], fill=(40, 110, 230, 255), width=2)
    if len(trail) > 1:
        d.line([mm(*p) for p in trail], fill=(30, 150, 70, 255), width=3)
    cx, cy = mm(rx, ry)
    d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=col, outline="white", width=2)
    return m


# ---------------------------------------------------------------- HUD
def entry_at(scene, t):
    best = None
    for e in D["scenes"][scene]:
        if e["t"] <= t + 1e-6:
            best = e
    return best


STATUS_RGB = {"green": (46, 204, 113), "red": (231, 76, 60), "purple": (155, 89, 182), "amber": (243, 156, 18)}


def hud(img, title, sub, scene, fr, trail, speed="6x"):
    base = img.convert("RGBA"); ov = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for i in range(110):  # top gradient
        d.line([(0, i), (W, i)], fill=(8, 12, 20, int(235 * (1 - i / 110) ** 0.9)))
    d.text((26, 16), title, font=f(BOLD, 26), fill="white", stroke_width=2, stroke_fill=(8, 12, 20, 200))
    d.text((27, 52), sub, font=f(FONT, 15), fill=(232, 236, 242), stroke_width=2, stroke_fill=(8, 12, 20, 220))
    badge(d)
    d.rounded_rectangle((W - 86, 48, W - 18, 70), 6, fill=(20, 28, 40, 200))
    d.text((W - 78, 51), f"{speed} speed", font=f(FONT, 12), fill=(220, 226, 235))
    # right panel
    px0, py0, px1, py1 = W - 330, 92, W - 18, 560
    d.rounded_rectangle((px0, py0, px1, py1), 12, fill=(10, 16, 26, 185))
    e = entry_at(scene, fr["t"])
    s = fr["status"]; col = STATUS_RGB[fr["status_col"]]
    y = py0 + 14
    d.text((px0 + 16, y), "STATUS", font=f(BOLD, 13), fill=(160, 175, 195)); y += 24
    d.ellipse((px0 + 16, y + 4, px0 + 28, y + 16), fill=col)
    d.text((px0 + 36, y), s.upper(), font=f(BOLD, 17), fill="white"); y += 28
    lines = [f"Sim time   {fr['t']:5.1f} s", f"Waited     {e['waited']:>3d} s"]
    if s in ("Blocked", "Waiting"):
        lines.append(f"Decision   WAIT ({e['waited']} < {THR} s)")
    elif any("REROUTE" in l for l in e["log"]):
        lines.append("Decision   REROUTED via MAL-2")
    lines.append(f"Policy     Q-learning, max wait {THR} s")
    for l in lines:
        d.text((px0 + 16, y), l, font=f(MONO, 13), fill=(225, 230, 238)); y += 20
    y += 10
    d.text((px0 + 16, y), "GMP CONSTRAINTS", font=f(BOLD, 13), fill=(160, 175, 195)); y += 22
    hot = {4} if s in ("Blocked", "Waiting") else ({3} if s == "Purge" else set())
    for i, r in enumerate(RULES):
        d.text((px0 + 16, y), r, font=f(BOLD if i in hot else FONT, 12), fill=(255, 120, 100) if i in hot else (205, 212, 222)); y += 19
    y += 10
    d.text((px0 + 16, y), "AUDIT LOG", font=f(BOLD, 13), fill=(160, 175, 195)); y += 22
    for l in e["log"][-7:]:
        l = l.replace("interlock purge", "purge").replace(", far door released", ", door released")
        d.text((px0 + 16, y), l[:43], font=f(MONO, 11), fill=(200, 210, 222)); y += 17
    # minimap
    plan = fr["hud"]["path"]
    m = minimap(trail, plan, fr["robot"][0], fr["robot"][1], col + (255,), fr["lamps"]["MAL-1"] == "red")
    mx, my = 18, H - m.size[1] - 18
    d.rounded_rectangle((mx - 8, my - 30, mx + m.size[0] + 8, my + m.size[1] + 8), 10, fill=(10, 16, 26, 185))
    d.text((mx, my - 24), "FACILITY MAP", font=f(BOLD, 12), fill=(160, 175, 195))
    out = Image.alpha_composite(base, ov)
    out.alpha_composite(m, (mx, my))
    return watermark(out)


# ---------------------------------------------------------------- 3D segments
def interp_segment(name, files, fps_in=12):
    """Upscale + motion-interpolate raw frames to 24 fps PNGs."""
    seg = WORK / name; shutil.rmtree(seg, ignore_errors=True); seg.mkdir()
    lst = WORK / f"{name}.txt"
    lst.write_text("".join(f"file '{RAW / x}'\nduration {1 / fps_in}\n" for x in files) + f"file '{RAW / files[-1]}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-vf", f"fps={fps_in},scale={W}:{H}:flags=lanczos,minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
                    str(seg / "%05d.png")], check=True)
    return sorted(seg.glob("*.png"))


def render_segment(name, frames, scene, title, sub, writer, hold=1.5):
    files = [fr["file"] for fr in frames]
    pngs = interp_segment(name, files)
    trail = []
    n = len(pngs)
    for j, p in enumerate(pngs):
        k = min(int(j * len(frames) / n), len(frames) - 1)
        fr = frames[k]
        rp = (fr["robot"][0], fr["robot"][1])
        if not trail or math.hypot(rp[0] - trail[-1][0], rp[1] - trail[-1][1]) > 0.05:
            trail.append(rp)
        img = hud(Image.open(p), title, sub, scene, fr, trail)
        writer(img)
    for _ in range(int(hold * FPS)):
        writer(img)


# ---------------------------------------------------------------- cards
def card_bg(blur=True):
    ov = Image.open(RAW / "overview.jpg").convert("RGB").resize((W, H))
    if blur:
        ov = ov.filter(ImageFilter.GaussianBlur(6))
    dark = Image.new("RGB", (W, H), (8, 12, 20))
    return Image.blend(ov, dark, 0.62)


def title_card(writer, secs=4.5):
    bg = card_bg(); d = ImageDraw.Draw(bg)
    d.text((80, 190), "Cleanroom AMR Material Transfer", font=f(BOLD, 46), fill="white")
    d.text((82, 254), "AMR (Autonomous Mobile Robot) pallet stacker for pharmaceutical manufacturing", font=f(FONT, 20), fill=(205, 215, 228))
    for i, l in enumerate(["GMP (Good Manufacturing Practice) zone-constrained A* path planning",
                           "Q-learning wait-or-reroute decisions at blocked airlocks",
                           "Independent compliance checker with an audit trail",
                           "Python simulation, Blender Cycles digital-twin render"]):
        d.ellipse((84, 333 + i * 44, 94, 343 + i * 44), fill=(46, 204, 113))
        d.text((108, 324 + i * 44), l, font=f(FONT, 19), fill=(235, 240, 246))
    img = bg.convert("RGBA"); d = ImageDraw.Draw(img); badge(d); img = watermark(img)
    for _ in range(int(secs * FPS)):
        writer(img)


def overview_scene(writer):
    ov = Image.open(RAW / "overview.jpg").convert("RGB").resize((W, H))
    P = json.loads((RAW / "overview.json").read_text())
    viol = D["naive_violations"]
    naive, comp = P["naive"], P["compliant"]
    total = int(12 * FPS)
    for j in range(total):
        z = 1.0 + 0.04 * j / total
        cw, ch = W / z, H / z; x0, y0 = (W - cw) / 2, (H - ch) / 2
        base = ov.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS).convert("RGBA")
        T = lambda p: ((p[0] - x0) * z, (p[1] - y0) * z)
        o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
        for name, (lx, ly) in P["labels"].items():
            lx, ly = T((lx, ly)); c = (30, 132, 73, 230) if name.startswith("MAL") else (200, 90, 20, 230)
            tw = d.textlength(name, font=f(BOLD, 13))
            d.rounded_rectangle((lx - tw / 2 - 6, ly - 26, lx + tw / 2 + 6, ly - 6), 5, fill=c)
            d.text((lx - tw / 2, ly - 24), name, font=f(BOLD, 13), fill="white")
        t = j / FPS
        if t > 0.8:
            k = min(len(naive), int((t - 0.8) / 3.0 * len(naive)) + 1)
            pts = [T(p) for p in naive[:k]]
            for a in range(len(pts) - 1):
                if a % 2 == 0:
                    d.line([pts[a], pts[a + 1]], fill=(231, 60, 45, 255), width=6)
        if t > 4.2:
            d.rounded_rectangle((30, 110, 470, 250), 12, fill=(120, 20, 15, 220))
            d.text((48, 122), "REJECTED: naive shortest path", font=f(BOLD, 18), fill="white")
            d.text((48, 152), f"{len(naive) - 1} cells, {len(viol)} GMP violations", font=f(FONT, 15), fill=(255, 220, 215))
            for i, v in enumerate(viol):
                v = v.split(" (PAL")[0].replace("step", "Step")
                d.text((48, 180 + i * 24), "x  " + v + " (personnel only)", font=f(FONT, 14), fill="white")
        if t > 6.5:
            k = min(len(comp), int((t - 6.5) / 2.8 * len(comp)) + 1)
            d.line([T(p) for p in comp[:k]], fill=(46, 204, 113, 255), width=7, joint="curve")
        if t > 9.3:
            d.rounded_rectangle((30, 262, 470, 350), 12, fill=(18, 100, 55, 225))
            d.text((48, 274), "APPROVED: GMP-constrained A*", font=f(BOLD, 18), fill="white")
            d.text((48, 304), f"{len(comp) - 1} cells via MAL-1 and MAL-3, 0 violations", font=f(FONT, 15), fill=(220, 255, 230))
        img = Image.alpha_composite(base, o)
        g = ImageDraw.Draw(img)
        for i in range(96):
            g.line([(0, i), (W, i)], fill=(8, 12, 20, int(200 * (1 - i / 96) ** 1.3)))
        g.text((26, 16), "Scene 1: Facility digital twin and route approval", font=f(BOLD, 26), fill="white")
        g.text((27, 52), "Grade D warehouse to Grade B staging. The planner refuses shortcuts through personnel airlocks.", font=f(FONT, 15), fill=(220, 226, 235))
        badge(g)
        writer(watermark(img))


def results_card(writer, secs=9):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    R = D["results"]; A = D["audit"]
    names = ["Always wait", "Reroute immediately", "Q-learning policy", "Oracle (knows duration)"]
    fig = plt.figure(figsize=(6.2, 4.6), dpi=100, facecolor="none"); ax = fig.add_axes([0.13, 0.17, 0.84, 0.72])
    ax.set_facecolor("none")
    x = np.arange(4); m = [R[n]["mean"] for n in names]; p = [R[n]["p95"] for n in names]
    ax.bar(x - 0.2, m, 0.4, color=["#7b8794", "#7b8794", "#2ecc71", "#52606d"], label="Mean delay")
    ax.bar(x + 0.2, p, 0.4, color=["#3e4c59", "#3e4c59", "#1e8449", "#323f4b"], label="95th percentile")
    for i in range(4):
        ax.text(i - 0.2, m[i] + 2, f"{m[i]:.1f}", ha="center", color="white", fontsize=10)
        ax.text(i + 0.2, p[i] + 2, f"{p[i]:.0f}", ha="center", color="white", fontsize=10)
    ax.set_xticks(x); ax.set_xticklabels(["Always\nwait", "Reroute\nimmediately", "Q-learning\npolicy", "Oracle\n(upper bound)"], color="white")
    ax.tick_params(colors="white"); ax.set_ylabel("Delay vs. unblocked mission (s)", color="white")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#9aa5b1")
    ax.legend(frameon=False, labelcolor="white")
    ax.set_title("Blocked-airlock delay, 5,000 sampled blockages", color="white", fontsize=12)
    fig.savefig(WORK / "chart.png", transparent=True); plt.close(fig)
    bg = card_bg(); img = bg.convert("RGBA"); d = ImageDraw.Draw(img)
    d.text((40, 26), "Results", font=f(BOLD, 34), fill="white")
    d.text((42, 72), "Simulation, reproducible with scripts/evaluate.py", font=f(FONT, 16), fill=(205, 215, 228))
    img.alpha_composite(Image.open(WORK / "chart.png").convert("RGBA"), (30, 120))
    qm, aw, rn = R["Q-learning policy"]["mean"], R["Always wait"]["mean"], R["Reroute immediately"]["mean"]
    rows = [(f"{(1 - qm / aw) * 100:.0f}% lower mean delay than always waiting", 1),
            (f"{(1 - qm / rn) * 100:.0f}% lower mean delay than rerouting immediately", 1),
            (f"{(1 - R['Q-learning policy']['p95'] / R['Always wait']['p95']) * 100:.0f}% lower 95th-percentile delay than always waiting", 0),
            (f"Within {qm - R['Oracle (knows duration)']['mean']:.1f} s of an oracle that knows the duration", 0),
            (f"Learned threshold: wait {THR} s, matches brute-force optimum", 0),
            (f"Compliance audit: {A['runs']} full missions, {A['violations']} violations", 0)]
    for i, (r, b) in enumerate(rows):
        d.text((690, 150 + i * 50), r, font=f(BOLD if b else FONT, 17), fill="white")
    d.text((690, 470), "Assumptions: 1 cell = 1 m in render (0.5 m in sim), 1 step = 1 s,", font=f(FONT, 13), fill=(170, 182, 198))
    d.text((690, 490), "blockages 50% short (3-10 s), 50% long (60-150 s). Illustrative.", font=f(FONT, 13), fill=(170, 182, 198))
    badge(d); img = watermark(img)
    for _ in range(int(secs * FPS)):
        writer(img)


def next_card(writer, secs=5.5):
    bg = card_bg(); img = bg.convert("RGBA"); d = ImageDraw.Draw(img)
    d.text((80, 160), "Next phase", font=f(BOLD, 42), fill="white")
    d.text((82, 218), "Scope: simulated proof of concept. Not validated for GMP use.", font=f(FONT, 19), fill=(205, 215, 228))
    for i, l in enumerate(["Port planner to ROS2 (Robot Operating System 2) Nav2 with keepout filter masks",
                           "Isaac Sim digital twin with live door-interlock signals",
                           "Replace the blockage model with logged MES (Manufacturing Execution System) events",
                           "Validate on a physical pallet AMR in a taped-out mock suite",
                           "21 CFR (Code of Federal Regulations) Part 11 style signed audit records"]):
        d.ellipse((84, 289 + i * 44, 94, 299 + i * 44), fill=(46, 204, 113))
        d.text((108, 280 + i * 44), l, font=f(FONT, 18), fill=(235, 240, 246))
    badge(d); img = watermark(img)
    for _ in range(int(secs * FPS)):
        writer(img)


def main():
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)], stdin=subprocess.PIPE)
    def writer(img):
        enc.stdin.write(img.convert("RGB").tobytes())
    title_card(writer)
    overview_scene(writer)
    render_segment("short", F["short"], "short", "Scene 2: Transfer with a brief airlock hold",
                   "A cleaning cart occupies MAL-1 for 6 s. The policy waits, then the robot purges through MAL-1 and MAL-3.", writer)
    prefix = [fr for fr in F["short"] if 12 <= fr["t"] < 22]
    render_segment("long", prefix + F["long"], "long", "Scene 3: MAL-1 occupied long-term (120 s)",
                   f"The robot cannot see the duration. After {THR} s the Q-learning policy reroutes via MAL-2 (+{EXTRA} s).", writer)
    results_card(writer); next_card(writer)
    enc.stdin.close(); enc.wait()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
