"""Turn simulation timelines into per-frame 3D states (robot pose, doors, lamps, camera)."""
import json, math, pathlib
import numpy as np

D = json.loads(pathlib.Path("render3d/scenes.json").read_text())
AL = D["airlocks"]
FPS_SIM = 2          # rendered frames per simulated second
FINE = 20            # samples per sim second for smoothing


def gauss(a, sigma):
    if sigma <= 0:
        return a
    r = int(3 * sigma); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    pad = np.pad(a, [(r, r)] + [(0, 0)] * (a.ndim - 1), mode="edge")
    if a.ndim == 1:
        return np.convolve(pad, k, mode="valid")
    return np.stack([np.convolve(pad[:, i], k, mode="valid") for i in range(a.shape[1])], 1)


def per_second(tl):
    T = tl[-1]["t"]; pos = [None] * (T + 1); st = [None] * (T + 1); ent = [None] * (T + 1)
    for f in tl:
        pos[f["t"]] = f["pos"]; st[f["t"]] = f["status"]; ent[f["t"]] = f
    for i in range(T + 1):
        if pos[i] is None:
            pos[i], st[i], ent[i] = pos[i - 1], st[i - 1], ent[i - 1]
    return np.array(pos, float), st, ent


def plan(scene, occupant_until, t0, t1, prefix):
    tl = D["scenes"][scene]
    P, ST, ENT = per_second(tl)
    T = len(P) - 1
    ft = np.arange(0, T + 1e-9, 1 / FINE)
    fp = np.stack([np.interp(ft, np.arange(T + 1), P[:, i]) for i in (0, 1)], 1)
    sp = gauss(fp, 0.45 * FINE)
    v = np.gradient(sp, axis=0)
    spd = np.hypot(v[:, 0], v[:, 1])
    hd = np.zeros(len(ft)); first = next(i for i in range(len(ft)) if spd[i] > 1e-3)
    cur = math.atan2(v[first, 1], v[first, 0])
    for i in range(len(ft)):
        if spd[i] > 2e-3:
            n = math.atan2(v[i, 1], v[i, 0])
            cur = cur + ((n - cur + math.pi) % (2 * math.pi) - math.pi)
        hd[i] = cur
    hd = gauss(hd, 0.35 * FINE)
    cam_hd = gauss(hd, 1.6 * FINE)

    def band(y):
        return 1.0 if (8.4 <= y <= 12.6 or 19.4 <= y <= 23.6) else 0.0
    bnd = gauss(np.array([band(y) for y in sp[:, 1]]), 0.8 * FINE)

    G = D["grid"]
    def is_open(px, py, margin=0.9):
        for dx in (-margin, 0, margin):
            for dy in (-margin, 0, margin):
                cx_, cy_ = int(round(px + dx)), int(round(py + dy))
                if not (0 <= cx_ < len(G[0]) and 0 <= cy_ < len(G)) or G[cy_][cx_] == 0:
                    return False
        return True
    # choose the camera side (left/right of the robot) that sits over open floor
    cside = np.zeros(len(ft)); cur_side = -1.0
    for i in range(len(ft)):
        ok = {}
        for sgn in (-1.0, 1.0):
            a_ = cam_hd[i] + math.pi + sgn * math.radians(40)
            ok[sgn] = is_open(sp[i, 0] + 5 * math.cos(a_), sp[i, 1] + 5 * math.sin(a_))
        if not ok[cur_side] and ok[-cur_side]:
            cur_side = -cur_side
        cside[i] = cur_side if (ok[cur_side] or ok[-cur_side]) else 0.0
    cside = gauss(cside, 1.0 * FINE)
    frames, door_state = [], {}
    for k, t in enumerate(np.arange(t0, t1 + 1e-9, 1 / FPS_SIM)):
        i = min(int(round(t * FINE)), len(ft) - 1)
        x, y, h = sp[i, 0], sp[i, 1], hd[i]
        s = ST[min(int(math.floor(t + 1e-9)), T)]
        occ_in = t < occupant_until
        # occupant cart
        if occ_in:
            op = (9.0, 10.0)
        elif t < occupant_until + 2:
            u = (t - occupant_until) / 2; op = (9.0, 10.0 + 3.6 * u)
        elif t < occupant_until + 5:
            u = (t - occupant_until - 2) / 3; op = (9.0 - 4.5 * u, 13.6 + 1.6 * u)
        else:
            op = (4.5, 15.2)
        if occupant_until <= 0:
            op = (0, -100)
        # doors and lamps
        doors, lamps = {}, {}
        for name, a in AL.items():
            purge_here = s == "Purge" and abs(x - a["x"]) < 0.6 and a["y0"] - 0.1 <= y <= a["y1"] + 0.1
            blocked = name == "MAL-1" and occ_in
            for side, yy in (("in", a["y0"] - 0.5), ("out", a["y1"] + 0.5)):
                want = 0.0
                if a["kind"] == 5 and not purge_here and not blocked and math.hypot(x - a["x"], y - yy) < 1.7:
                    want = 1.0
                if name == "MAL-1" and side == "out" and occupant_until > 0 and occupant_until - 0.5 <= t < occupant_until + 2.2:
                    want = 1.0
                key = f"{name}|{side}"
                prev = door_state.get(key, want)
                door_state[key] = prev + (want - prev) * 0.65
                doors[key] = round(door_state[key], 3)
            lamps[name] = "amber" if a["kind"] == 6 else ("red" if blocked else ("purple" if purge_here else "green"))
        status_col = {"Blocked": "red", "Waiting": "red", "Purge": "purple", "Rerouting": "amber"}.get(s, "green")
        # camera: raised three-quarter chase; looks straight down the corridor inside airlocks
        b = bnd[i]
        off = math.radians(40) * cside[i] * (1 - b)
        a_ = cam_hd[i] + math.pi + off
        dist = 5.0 - 1.0 * b
        cz = 4.8 + 0.6 * b
        cx, cy = x + dist * math.cos(a_), y + dist * math.sin(a_)
        cx = min(max(cx, 1.6), 45.4); cy = min(max(cy, 1.8 if cy < 8.5 else cy), 25.6)
        if 27.0 <= cx <= 44.0 and 3.4 <= cy <= 5.3:
            cy = 5.6
        tx, ty = x + 0.5 * math.cos(h), y + 0.5 * math.sin(h)
        e = ENT[min(int(math.floor(t + 1e-9)), T)]
        frames.append({"file": f"{prefix}_{k:04d}.jpg", "t": round(float(t), 2), "robot": [float(x), float(y), float(h)],
                       "status_col": status_col, "status": s, "occupant": op, "doors": doors, "lamps": lamps,
                       "cam": [cx, cy, cz], "target": [tx, ty, 0.75], "_a": a_, "_d": dist, "_z": cz,
                       "hud": {"waited": e["waited"], "log": e["log"], "blocked": e["blocked"], "path": e["path"]}})
    # second pass: lift and tighten the camera whenever it hovers over wall blocks
    def wallfrac(px, py):
        pts = [(px + dx, py + dy) for dx in (-0.8, 0, 0.8) for dy in (-0.8, 0, 0.8)]
        n = 0
        for qx, qy in pts:
            ix, iy = int(round(qx)), int(round(qy))
            n += (not (0 <= ix < len(G[0]) and 0 <= iy < len(G))) or G[iy][ix] == 0
        return n / len(pts)
    ow = gauss(np.array([wallfrac(f["cam"][0], f["cam"][1]) for f in frames]), 2.0)
    ow = np.clip(ow * 1.6, 0, 1)
    for f, w in zip(frames, ow):
        x, y, _ = f["robot"]
        d = f["_d"] - 2.0 * w
        a_ = f.pop("_a"); f.pop("_d"); z = f.pop("_z") + 2.3 * w
        cx = min(max(x + d * math.cos(a_), 1.6), 45.4); cy = min(y + d * math.sin(a_), 25.6)
        f["cam"] = [cx, cy, z]
    # third pass: keep the camera north of, and above, the free-standing Grade D rack (x 27.5-43.5, y 3.8-4.9)
    def near_rack(f):
        cx, cy, _ = f["cam"]; rx, ry, _ = f["robot"]
        return 1.0 if (25.5 <= cx <= 45.5 and cy < 6.3 and ry < 8.4) or (26.0 <= rx <= 45.0 and 5.0 <= ry < 8.4) else 0.0
    rk = np.array([near_rack(f) for f in frames])
    rk = np.array([rk[max(0, j - 6):j + 7].max() for j in range(len(rk))])   # dilate, then smooth
    rk = np.clip(gauss(rk, 2.0), 0, 1)
    for f, w in zip(frames, rk):
        if w <= 1e-3:
            continue
        cx, cy, z = f["cam"]; rx, ry, _ = f["robot"]
        cy_t = max(cy, 6.4); z_t = max(z, 6.2)
        if rx > cx - 0.5:        # pull the camera back behind the robot along the corridor
            cx_t = rx - 4.2
        else:
            cx_t = cx
        f["cam"] = [cx + (cx_t - cx) * w, cy + (cy_t - cy) * w, z + (z_t - z) * w]
    for f in frames:   # stay below the ceiling slab (underside at 7.5 m)
        f["cam"][2] = min(f["cam"][2], 7.1)
    return frames


short = plan("short", 23.0, 0, D["scenes"]["short"][-1]["t"], "short")
long_ = plan("long", 1e9, 22.0, D["scenes"]["long"][-1]["t"], "long")
pathlib.Path("render3d/frames.json").write_text(json.dumps({"short": short, "long": long_}))
print(len(short), len(long_))
