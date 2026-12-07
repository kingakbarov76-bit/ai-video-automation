"""Wave 2: short (~7 s) looping satisfying-puzzle animations (scripted, not physics sims).
Usage: python3 wave2.py <fit|sort|hole> <name> [seed]"""
import sys, math, random
import numpy as np, cv2
import gen
from gen import W, H, FPS, hsv, text_frame, Writer, note, DESC, TAGS
from wave1 import new_frame, dim, sphere, glow_circle, finish_video


def ease_out_back(u, s=1.4):
    u = min(1.0, max(0.0, u)) - 1
    return 1 + (s + 1) * u ** 3 + s * u ** 2


def ease_out(u):
    u = min(1.0, max(0.0, u)); return 1 - (1 - u) ** 3


def clamp(u): return min(1.0, max(0.0, u))


def rrect(fr, x, y, w, h, col, r=14, edge=(255, 255, 255)):
    x, y, w, h = int(x), int(y), int(w), int(h)
    sh = fr.copy()
    cv2.rectangle(sh, (x + 8, y + 10), (x + w + 8, y + h + 10), (0, 0, 0), -1)
    cv2.addWeighted(sh, 0.35, fr, 0.65, 0, fr)
    cv2.rectangle(fr, (x, y), (x + w, y + h), dim(col, 0.6), -1, cv2.LINE_AA)
    cv2.rectangle(fr, (x + 6, y + 6), (x + w - 6, y + h - 6), col, -1, cv2.LINE_AA)
    cv2.rectangle(fr, (x, y), (x + w, y + h), edge, 3, cv2.LINE_AA)


# ============================================================ FIT: 4 blocks close the hole
def render_fit(name, seed=1):
    T = 7.0; nfr = int(T * FPS)
    L = 1000; X0 = 540 - L // 2; Y0 = 960 - L // 2
    HX0, HY0 = 540 - 300, 960 - 300  # hole 600x600
    a, b = 360, 240
    pieces = [  # (final x,y,w,h, start offset dx,dy, t_start, colour)
        (HX0, HY0, a, b, -1200, 0, 0.0, hsv(0, 230, 255)),
        (HX0 + a, HY0, b, a, 0, -1400, 0.9, hsv(28, 230, 255)),
        (HX0 + b, HY0 + a, a, b, 1200, 0, 1.8, hsv(95, 220, 255)),
        (HX0, HY0 + b, b, a, 0, 1400, 2.7, hsv(120, 230, 255)),
    ]
    cx0, cy0 = HX0 + b, HY0 + b
    meta = dict(title="4 Blocks Close The Hole Perfectly", description=DESC.format(hook="Do 4 blocks fit the hole?"), tags=TAGS + ["satisfying", "perfect fit", "puzzle", "oddly satisfying"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); ev = []; first = None; img = None
    land = [0.0 + 0.7, 0.9 + 0.7, 1.8 + 0.7, 2.7 + 0.7]
    for k, t in enumerate(land): ev.append((t, note(k * 2, 261.63), 0.5))
    ev.append((3.9, note(9, 261.63), 0.6)); ev.append((4.0, note(11, 261.63), 0.6))
    for fi in range(nfr):
        t = fi / FPS
        fr = new_frame()
        # board with hole
        rrect(fr, X0, Y0, L, L, (46, 36, 70), edge=(120, 200, 255))
        cv2.rectangle(fr, (HX0, HY0), (HX0 + 600, HY0 + 600), (6, 6, 14), -1)
        cv2.rectangle(fr, (HX0, HY0), (HX0 + 600, HY0 + 600), (255, 255, 255), 3, cv2.LINE_AA)
        fade = 1.0 - clamp((t - 6.5) / 0.5)
        for (fx, fy, pw, ph, dx, dy, ts, col) in pieces:
            u = ease_out_back((t - ts) / 0.7, 1.1) if t >= ts - 0.001 else 0.0
            if fi == 0 and ts == 0.0: u = 0.45
            # piece travels from offset position to final
            px = fx + dx * (1 - u); py = fy + dy * (1 - u)
            if t < ts and not (fi == 0): continue
            c = tuple(int(c_ * (0.35 + 0.65 * fade)) for c_ in col)
            rrect(fr, px, py, pw, ph, c, edge=(255, 255, 255))
        # centre block drops in
        if t >= 3.5:
            u = ease_out_back((t - 3.5) / 0.4, 1.6); s = 120 * min(1.3, u)
            rrect(fr, cx0 + 60 - s / 2, cy0 + 60 - s / 2, s, s, tuple(int(c_ * (0.35 + 0.65 * fade)) for c_ in hsv(150, 230, 255)))
        if 4.0 <= t < 6.5:
            g = 0.5 + 0.5 * math.sin((t - 4.0) * 7)
            cv2.rectangle(fr, (HX0 - 6, HY0 - 6), (HX0 + 606, HY0 + 606), (int(120 + 100 * g), 255, int(160 + 60 * g)), 7, cv2.LINE_AA)
        if t < 3.6: its = [("CAN 4 BLOCKS", 540, 250, 96, (255, 255, 255)), ("CLOSE THE HOLE?", 540, 370, 96, (255, 230, 120))]
        else: its = [("PERFECT FIT!", 540, 310, 120, (120, 255, 170))]
        if t > 5.0 and t < 6.7: its.append(("Follow for more", 540, 1560, 52, (255, 220, 120)))
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    finish_video(w, ev, meta, name, 4.0, first, img)


# ============================================================ SORT: marbles into matching tubes
def render_sort(name, seed=3):
    rng = random.Random(seed)
    T = 7.5; nfr = int(T * FPS)
    cols = [hsv(0, 230, 255), hsv(60, 220, 255), hsv(120, 230, 255)]
    # 12 marbles: 3 colours x 4, shuffled into 2 rows of 6 at top
    items = [c for c in range(3) for _ in range(4)]; rng.shuffle(items)
    R = 40
    start = [(190 + (i % 6) * 140, 520 + (i // 6) * 110) for i in range(12)]
    tube_x = [270, 540, 810]; tube_top = 1000; tube_bot = 1700
    # order of moves, accelerating
    order = list(range(12)); rng.shuffle(order)
    t0 = 0.3; times = []; gap = 0.62
    for k in range(12): times.append(t0); t0 += gap; gap = max(0.22, gap * 0.9)
    fill = [0, 0, 0]; dest = {}
    for k, mi in enumerate(order):
        c = items[mi]; dest[mi] = (tube_x[c], tube_bot - R - 6 - fill[c] * (R * 2 + 6)); fill[c] += 1
    meta = dict(title="Sort 12 Marbles Into Their Tubes", description=DESC.format(hook="Can you sort all 12 marbles?"), tags=TAGS + ["marble sort", "sort puzzle", "satisfying", "color sort"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); ev = []; first = None; img = None
    FL = 0.55
    for k, mi in enumerate(order): ev.append((times[k] + FL, note(k % 10, 261.63), 0.45))
    tdone = times[-1] + FL
    ev.append((tdone + 0.05, note(9, 261.63), 0.6)); ev.append((tdone + 0.15, note(12, 261.63), 0.6))
    for fi in range(nfr):
        t = fi / FPS; fr = new_frame()
        fade = 1.0 - clamp((t - (T - 0.5)) / 0.5)
        for i, x in enumerate(tube_x):
            cv2.rectangle(fr, (x - 70, tube_top), (x + 70, tube_bot), (24, 22, 40), -1)
            cv2.rectangle(fr, (x - 70, tube_top), (x + 70, tube_bot), dim(cols[i], 0.9), 6, cv2.LINE_AA)
        done = 0
        for mi in range(12):
            c = items[mi]; k = order.index(mi); ts = times[k]; sx, sy = start[mi]; dx, dy = dest[mi]
            col = tuple(int(v * (0.3 + 0.7 * fade)) for v in cols[c])
            if t < ts: x, y = sx, sy
            elif t < ts + FL:
                u = (t - ts) / FL; x = sx + (dx - sx) * u
                top = min(sy, dy) - 260
                y = (1 - u) ** 2 * sy + 2 * u * (1 - u) * top + u * u * dy
            else:
                x, y = dx, dy; done += 1
                s = (t - (ts + FL))
                if s < 0.25: y += -math.sin(s / 0.25 * math.pi) * 10
            sphere(fr, x, y, R, col)
        its = [("SORT 12 MARBLES", 540, 230, 92, (255, 255, 255)), (f"SORTED: {done}/12", 540, 350, 76, (255, 230, 120))]
        if done == 12: its = [("ALL SORTED!", 540, 270, 120, (120, 255, 170))]
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    finish_video(w, ev, meta, name, tdone, first, img)


# ============================================================ HOLE: swallows everything
def render_hole(name, seed=5):
    rng = random.Random(seed)
    T = 7.5; nfr = int(T * FPS)
    objs = []
    for i in range(70):
        ang = rng.uniform(0, 6.28); rr = math.sqrt(rng.random()) * 400
        objs.append(dict(x=540 + math.cos(ang) * rr, y=1010 + math.sin(ang) * rr, s=rng.uniform(22, 44), shape=rng.choice('sqc'), col=hsv(rng.randint(0, 179), 220, 255), eaten=None))
    path = lambda t: (540 + 300 * math.cos(t * 1.15 + 0.4) * (0.4 + 0.6 * math.sin(t * 0.35 + 1.0) ** 2) , 1010 + 300 * math.sin(t * 1.55) * 0.9)
    meta = dict(title="The Hole Eats Everything - How Big Does It Get?", description=DESC.format(hook="A tiny hole eats everything and grows."), tags=TAGS + ["hole io", "black hole", "satisfying", "growing"])
    # first pass to compute eaten times and radius
    dt = 1.0 / FPS; rad = 55.0; ev = []
    radius = []; eaten_cnt = []
    cnt = 0
    for fi in range(nfr):
        t = fi * dt; hx, hy = path(t)
        for o in objs:
            if o['eaten'] is None and math.hypot(o['x'] - hx, o['y'] - hy) < rad - o['s'] * 0.35:
                o['eaten'] = t; cnt += 1; rad = min(190.0, rad + 3.4); ev.append((t + 0.1, note(cnt % 10, 261.63), 0.35))
        radius.append(rad); eaten_cnt.append(cnt)
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; img = None
    for fi in range(nfr):
        t = fi / FPS; fr = new_frame()
        cv2.circle(fr, (540, 1010), 470, (18, 18, 34), -1, cv2.LINE_AA); glow_circle(fr, (540, 1010), 470, (120, 200, 255), 5)
        hx, hy = path(t); r = radius[fi]
        fade = 1.0 - clamp((t - (T - 0.5)) / 0.5)
        for o in objs:
            if o['eaten'] is not None and t > o['eaten'] + 0.3: continue
            s = o['s']; x, y = o['x'], o['y']
            if o['eaten'] is not None and t >= o['eaten']:
                u = (t - o['eaten']) / 0.3; x = x + (hx - x) * u; y = y + (hy - y) * u; s *= (1 - u)
            col = tuple(int(c * (0.35 + 0.65 * fade)) for c in o['col'])
            if o['shape'] == 'c': sphere(fr, x, y, s, col)
            elif o['shape'] == 's': rrect(fr, x - s, y - s, 2 * s, 2 * s, col, edge=(255, 255, 255))
            else:
                pts = np.array([(x, y - s * 1.2), (x + s * 1.1, y + s), (x - s * 1.1, y + s)], np.int32); cv2.fillPoly(fr, [pts], col, cv2.LINE_AA)
        cv2.circle(fr, (int(hx), int(hy)), int(r + 12), (80, 40, 120), -1, cv2.LINE_AA)
        cv2.circle(fr, (int(hx), int(hy)), int(r), (0, 0, 0), -1, cv2.LINE_AA)
        cv2.circle(fr, (int(hx), int(hy)), int(r), (200, 120, 255), 5, cv2.LINE_AA)
        its = [("THE HOLE EATS EVERYTHING", 540, 230, 66, (255, 255, 255)), (f"EATEN: {eaten_cnt[fi]}", 540, 350, 90, (255, 230, 120))]
        if t > T - 1.6: its.append(("Follow for more", 540, 1620, 52, (255, 220, 120)))
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    finish_video(w, ev, meta, name, nfr / FPS - 0.5, first, img)


if __name__ == '__main__':
    kind, name = sys.argv[1], sys.argv[2]
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    {'fit': render_fit, 'sort': render_sort, 'hole': render_hole}[kind](name, seed)
