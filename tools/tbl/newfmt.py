"""New format experiments: 'fit' (pieces snap into a hole) and 'rules' (rules change every few seconds).
Run: python3 newfmt.py fit <name> <seed> | rules <name> <seed>"""
import sys, math, random
import numpy as np, cv2
import gen
from gen import W, H, FPS, hsv, text_frame, Writer, note, DESC, TAGS, Confetti, draw_spheres, _cfs, _tail

BGC = (6, 6, 14)


def ease_out_back(t, s=1.5):
    t = min(max(t, 0.0), 1.0) - 1.0
    return 1 + t * t * ((s + 1) * t + s)


# ---------------------------------------------------------------- FIT
def tiling(G, N, rng):
    rects = [(0, 0, G, G)]
    while len(rects) < N:
        cand = [r for r in rects if r[2] > 1 or r[3] > 1]
        r = max(cand, key=lambda q: q[2] * q[3] * rng.uniform(0.7, 1.3))
        rects.remove(r)
        x, y, w, h = r
        horiz = (w > h) if w != h else rng.random() < 0.5
        if w == 1: horiz = False
        if h == 1: horiz = True
        if horiz:
            k = rng.randint(1, w - 1); rects += [(x, y, k, h), (x + k, y, w - k, h)]
        else:
            k = rng.randint(1, h - 1); rects += [(x, y, w, k), (x, y + k, w, h - k)]
    return rects


def rrect(img, x0, y0, x1, y1, col, rad=16):
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    rad = max(2, min(rad, (x1 - x0) // 2, (y1 - y0) // 2))
    cv2.rectangle(img, (x0 + rad, y0), (x1 - rad, y1), col, -1, cv2.LINE_AA)
    cv2.rectangle(img, (x0, y0 + rad), (x1, y1 - rad), col, -1, cv2.LINE_AA)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad), (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        cv2.circle(img, (cx, cy), rad, col, -1, cv2.LINE_AA)


def sim_fit(name, seed):
    rng = random.Random(seed); G = 6; CELL = 118; N = 9
    bx0 = 540 - G * CELL // 2; by0 = 1000 - G * CELL // 2
    rects = tiling(G, N, rng); order = list(range(N)); rng.shuffle(order)
    hues = [(seed * 7 + i * 20) % 180 for i in range(N)]
    SP, DUR = 1.12, 0.95
    start = {k: i * SP - 0.55 for i, k in enumerate(order)}
    arrive = {k: start[k] + DUR for k in order}
    last = max(arrive.values()); tconf = last
    side = {k: rng.choice([(-1, 0), (1, 0), (0, -1), (0, 1)]) for k in order}
    ev = []
    for i, k in enumerate(order): ev.append((arrive[k], note(min(16, 2 + i * 2), 261.63), 0.5))
    conf = Confetti(n=170, seed=seed, cx=540, cy=1000)
    meta = dict(title=f"Will It Fit? Watch {N} Pieces Fill The Perfect Gap", description=DESC.format(hook="Nine pieces, one gap. Will they all fit?"), tags=TAGS + ["perfect fit", "satisfying fit", "puzzle", "block puzzle"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None

    def board(fr, glow=0.0):
        rrect(fr, bx0 - 14, by0 - 14, bx0 + G * CELL + 14, by0 + G * CELL + 14, (70, 74, 96), 26)
        rrect(fr, bx0 - 6, by0 - 6, bx0 + G * CELL + 6, by0 + G * CELL + 6, (10, 10, 20), 20)
        for g in range(1, G):
            cv2.line(fr, (bx0 + g * CELL, by0), (bx0 + g * CELL, by0 + G * CELL), (22, 22, 40), 2, cv2.LINE_AA)
            cv2.line(fr, (bx0, by0 + g * CELL), (bx0 + G * CELL, by0 + g * CELL), (22, 22, 40), 2, cv2.LINE_AA)

    def draw_piece(fr, k, t):
        x, y, cw, ch = rects[k]; tx0 = bx0 + x * CELL; ty0 = by0 + y * CELL
        if t < start[k]: return
        u = (t - start[k]) / DUR
        e = ease_out_back(u) if u < 1 else 1.0
        dx, dy = side[k]; dist = 1350
        ox = dx * dist * (1 - e) + (rng_off[k][0] * (1 - e)); oy = dy * dist * (1 - e) + (rng_off[k][1] * (1 - e))
        sc = 1.0
        if u >= 1:
            sc = 1.0 + 0.07 * max(0.0, 1 - (t - arrive[k]) / 0.18)
        cx = tx0 + cw * CELL / 2 + ox; cy = ty0 + ch * CELL / 2 + oy
        hw = cw * CELL / 2 * sc - 4; hh = ch * CELL / 2 * sc - 4
        col = hsv(hues[k], 200, 255); dark = hsv(hues[k], 230, 170); lt = hsv(hues[k], 110, 255)
        rrect(fr, cx - hw - 3, cy - hh - 3, cx + hw + 3, cy + hh + 3, dark, 18)
        rrect(fr, cx - hw, cy - hh, cx + hw, cy + hh - 6, col, 16)
        rrect(fr, cx - hw + 8, cy - hh + 7, cx + hw - 8, cy - hh + 16, lt, 5)
        if u >= 1 and t - arrive[k] < 0.35:
            f = (t - arrive[k]) / 0.35
            cv2.rectangle(fr, (int(cx - hw - 6 - 24 * f), int(cy - hh - 6 - 24 * f)), (int(cx + hw + 6 + 24 * f), int(cy + hh + 6 + 24 * f)), tuple(int(c * (1 - f)) for c in col), 3, cv2.LINE_AA)

    rng_off = {k: (random.Random(seed + k).uniform(-260, 260), random.Random(seed + 99 + k).uniform(-260, 260)) for k in range(N)}
    nfr = int((tconf + 0.15 + 1.6 + 1.2) * FPS)
    for fi in range(nfr):
        t = fi / FPS
        fr = np.zeros((H, W, 3), np.uint8); fr[:] = BGC
        board(fr)
        for k in sorted(order, key=lambda q: start[q]): draw_piece(fr, k, t)
        done = t >= tconf
        if done:
            f = t - tconf
            if f < 0.15: fr = cv2.addWeighted(fr, 1 - 0.7 * (1 - f / 0.15), np.full_like(fr, 255), 0.7 * (1 - f / 0.15), 0)
            conf.draw(fr)
            its = [("PERFECT FIT!", 540, 250, 130, (90, 255, 160))]
            if f > 1.3: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        else:
            n_in = sum(1 for k in order if arrive[k] <= t)
            its = [("Will It Fit?", 540, 250, 110, (255, 255, 255)), (f"{n_in}/{N}", 540, 1690, 100, (255, 255, 255))]
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    for j in range(1, 10): w.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(tconf + q * 0.04, 330 + q * 70, 0.5) for q in range(8)]
    _tail(w, ev, meta, name, tconf)


# ---------------------------------------------------------------- RULES
def sim_rules(name, seed):
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed); C = np.array([540.0, 1000.0]); R0 = 440.0
    n = 28; r = 15.0; pos = np.zeros((0, 2)); a = rng.uniform(0, 6.283, n); rr = 380 * np.sqrt(rng.uniform(0, 1, n))
    pos = np.stack([np.cos(a) * rr, np.sin(a) * rr], 1); va = rng.uniform(0, 6.283, n); vel = np.stack([np.cos(va), np.sin(va)], 1) * 380.0
    age = np.zeros(n); hue0 = rng.uniform(0, 180, n)
    rules = [(0.0, "NO GRAVITY", (255, 255, 255)), (2.6, "GRAVITY!", (255, 210, 90)), (5.2, "DOUBLE BALLS!", (90, 255, 160)),
             (7.8, "GRAVITY FLIPS!", (255, 120, 200)), (10.4, "DOUBLE AGAIN!", (90, 255, 160)), (13.0, "ARENA SHRINKS!", (120, 200, 255)), (15.6, "BOOM!", (255, 90, 90))]
    TEND = 15.6; sub = 4; dt = 1.0 / (FPS * sub); t = 0.0; R = R0; g = np.zeros(2); done_rule = set(); ev = []; lastn = -1.0
    frames = []; burst_v = None; rt = 0
    while t < TEND + 1.0:
        for _ in range(sub):
            t += dt
            for i, (ts, nm, _c) in enumerate(rules):
                if t >= ts and i not in done_rule:
                    done_rule.add(i)
                    if i > 0: ev += [(ts, 98.0, 0.5), (ts, 196.0, 0.35), (ts + 0.05, 392.0, 0.25)]
                    if nm == "GRAVITY!": g = np.array([0.0, 1300.0])
                    elif nm == "GRAVITY FLIPS!": g = np.array([0.0, -1300.0])
                    elif nm.startswith("DOUBLE"):
                        k = len(pos); a2 = rng.uniform(0, 6.283, k); pos = np.vstack([pos, pos + np.stack([np.cos(a2), np.sin(a2)], 1) * 2.0]); vel = np.vstack([vel, -vel * 0.9 + rng.normal(0, 60, vel.shape)]); age = np.concatenate([age, np.zeros(k)]); hue0 = np.concatenate([hue0, (hue0 + 40) % 180])
                    elif nm == "ARENA SHRINKS!": g = np.zeros(2)
                    elif nm == "BOOM!": g = np.zeros(2); d_ = pos / np.maximum(np.hypot(pos[:, 0], pos[:, 1]), 1)[:, None]; burst_v = d_ * rng.uniform(500, 1700, len(pos))[:, None] + rng.normal(0, 250, pos.shape)
            if burst_v is not None:
                pos = pos + burst_v * dt; burst_v *= (1 - 0.8 * dt); continue
            if t > 13.0: R = max(300.0, R0 - (R0 - 300.0) * min(1.0, (t - 13.0) / 2.4))
            vel = vel + g * dt; pos = pos + vel * dt; age += dt
            dd = np.hypot(pos[:, 0], pos[:, 1]); o = dd > R - r
            if o.any():
                nn = pos[o] / dd[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True)
                sp_hit = np.abs(vn).max() if vn.size else 0
                vel[o] -= 1.95 * np.maximum(vn, 0) * nn
                if sp_hit > 260 and t - lastn > 0.1 and t > 0.1: ev.append((t, note(rt % 14 + 1, 261.63), 0.22)); lastn = t; rt += 1
            if len(pos) > 1:
                pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
                if len(pr):
                    i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
                    np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
                    rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0); np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn)
            sp = np.hypot(vel[:, 0], vel[:, 1]); cap = 1500.0; vel *= np.minimum(1.0, cap / np.maximum(sp, 1))[:, None]
            if abs(g[1]) < 1 and burst_v is None:
                se = 380.0; vel *= (se / np.maximum(sp, 1.0))[:, None] ** 0.1
        frames.append((pos.copy(), R, t, len(pos), (hue0 + age * 25) % 180))
    meta = dict(title="The Rules Change Every 3 Seconds (Watch The Balls!)", description=DESC.format(hook="Gravity flips, balls double, the arena shrinks. How many balls at the end?"), tags=TAGS + ["rules change", "ball simulation", "gravity flip", "multiplying balls"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; bg = np.zeros((H, W, 3), np.uint8); bg[:] = BGC
    for fi, (ps, Rr, tt, nb, hh) in enumerate(frames):
        fr = bg.copy(); cv2.circle(fr, (540, 1000), int(Rr), (0, 0, 0), -1, cv2.LINE_AA); cv2.circle(fr, (540, 1000), int(Rr + 3), (245, 245, 250), 4, cv2.LINE_AA)
        draw_spheres(fr, [(540 + x, 1000 + y, r, _cfs(int(hv), 215, 255)) for (x, y), hv in zip(ps, hh)], shadow=0.0)
        cur = max(i for i, q in enumerate(rules) if tt >= q[0]); rn = rules[cur]; since = tt - rn[0]
        sz = int(118 + 40 * max(0.0, 1 - since / 0.25))
        if tt >= TEND:
            its = [(f"{nb} BALLS!", 540, 250, 130, (90, 255, 160)), ("Follow for the next one!", 540, 1690, 50, (255, 220, 120))] if tt > TEND + 0.45 else [("BOOM!", 540, 250, 140, (255, 90, 90))]
        else:
            its = [("Rules Change Every 3s", 540, 190, 80, (255, 255, 255)), (rn[1], 540, 330, sz if len(rn[1]) < 14 else int(sz * 0.8), rn[2]), (f"{nb}", 540, 1680, 110, (255, 255, 255))]
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    for j in range(1, 10): w.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(TEND + q * 0.012, 70.0 + q * 45, 0.6) for q in range(8)] + [(TEND, 523.25, 0.5), (TEND, 659.25, 0.5), (TEND, 784.0, 0.5)]
    tb = 0.0
    while tb < TEND: ev.append((tb, 55.0, 0.35)); tb += 0.6
    _tail(w, ev, meta, name, TEND)


if __name__ == '__main__':
    k, name, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
    {'fit': sim_fit, 'rules': sim_rules}[k](name, seed)
