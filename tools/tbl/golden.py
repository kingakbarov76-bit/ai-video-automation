"""1000 balls vs 1 golden ball: real 2D physics (ball-ball impulses, kinematic rotating bars, gate only the golden ball fits).
  python3 golden.py sim <seed>      # simulate, print golden stats
  python3 golden.py render <seed> <name>
"""
import sys, math, time, pickle
import numpy as np, cv2
from scipy.spatial import cKDTree
import gen
gen.FPS = 60
from gen import W, H, text_frame, Writer, note, DESC, TAGS, Confetti, _tail, bloom, hsv
FPS = 60

R = 470.0; CXA, CYA = 540, 1010; N = 1000; RN = 10.0; RG = 6.5; GATE = 9.2      # gate half width: golden (6.5) fits, normal (10) does not
G = 1150.0; SUB = 8; DT = 1.0 / (FPS * SUB); DUR = 20.0
OPEN = [(11.2, 11.9), (13.2, 13.9), (15.2, 15.9), (17.4, 19.2)]
BARS = [  # pivot, length, omega, start time
    ((0.0, 0.0), 330.0, 2.6, 2.0),
    ((-250.0, 20.0), 170.0, -3.2, 6.0), ((250.0, 20.0), 170.0, 3.2, 6.0), ((0.0, 250.0), 150.0, -2.8, 6.0)]
RB = 9.0


def gate_open(t): return any(a <= t < b for a, b in OPEN)


def init(seed):
    rng = np.random.default_rng(seed)
    pts = []
    sp = 21.5
    for r_ in range(-24, 25):
        for c_ in range(-24, 25):
            x = c_ * sp + (r_ % 2) * sp / 2; y = r_ * sp * 0.866 - 70
            if math.hypot(x, y) < 420: pts.append((x, y))
    pts = np.array(pts); idx = rng.permutation(len(pts))[:N + 1]; pos = pts[idx] + rng.uniform(-3, 3, (N + 1, 2))
    # golden near centre
    k = int(np.argmin(np.hypot(pos[:, 0], pos[:, 1] + 20))); pos[[0, k]] = pos[[k, 0]]
    vel = rng.uniform(-120, 120, (N + 1, 2)); rad = np.full(N + 1, RN); rad[0] = RG
    invm = np.ones(N + 1); invm[0] = 1.0 / 20.0
    return pos, vel, rad, invm


def steer(t):
    if t < 1.5: return None
    if t < 11.0: return -200.0
    if t < 12.8: return -60.0
    if t < 14.2: return -34.0
    if t < 15.0: return -60.0
    if t < 16.2: return -11.0
    if t < 18.3: return -42.0
    return 0.0


def step(pos, vel, rad, invm, t, esc, hits):
    tx = steer(t)
    if esc[0] < 0: vel[0, 0] *= 0.9; vel[0, 1] += 800 * DT
    if tx is not None and esc[0] == 0:
        dg = np.array([tx, R - 3]) - pos[0]; dd_ = np.hypot(*dg); dg = dg / (dd_ + 1e-9); vel[0] += dg * (5000.0 * min(1.0, dd_ / 25.0)) * DT
    vel[:, 1] += G * DT; vel *= (1 - 0.15 * DT); pos += vel * DT
    # ball-ball
    for _ in range(2):
        tree = cKDTree(pos); pr = tree.query_pairs(2 * RN + 0.01, output_type='ndarray')
        if len(pr):
            i, j = pr[:, 0], pr[:, 1]; d = pos[j] - pos[i]; dist = np.hypot(d[:, 0], d[:, 1]) + 1e-9; ov = rad[i] + rad[j] - dist; m = ov > 0
            if m.any():
                i, j, d, dist, ov = i[m], j[m], d[m], dist[m], ov[m]; n = d / dist[:, None]; w = invm[i] + invm[j]
                rv = ((vel[j] - vel[i]) * n).sum(1); ap = rv < 0
                J = np.where(ap, -(1 + 0.42) * rv / w, 0.0)
                dv = np.zeros_like(vel); np.add.at(dv, j, (J * invm[j])[:, None] * n); np.add.at(dv, i, -(J * invm[i])[:, None] * n); vel += dv * 0.7
                corr = (0.55 * ov / w)[:, None] * n; dp = np.zeros_like(pos); np.add.at(dp, j, corr * invm[j][:, None]); np.add.at(dp, i, -corr * invm[i][:, None]); pos += dp
                if 0 in i or 0 in j:
                    hv = np.where(i == 0, True, j == 0) & ap & (-rv > 150)
                    if hv.any(): hits.append((t, float((-rv[hv]).max())))
    # bars
    for (p0, L, om, ts) in BARS:
        if t < ts: continue
        ang = om * (t - ts) + (0.0 if om > 0 else 0.0); s = np.array([math.cos(ang), math.sin(ang)]) * L; p0 = np.array(p0)
        rel = pos - p0; tt = np.clip((rel @ s) / (s @ s), 0, 1); q = p0 + tt[:, None] * s; df = pos - q; ds = np.hypot(df[:, 0], df[:, 1]) + 1e-9; m = ds < rad + RB
        if m.any():
            n = df[m] / ds[m][:, None]; pos[m] = q[m] + n * (rad[m] + RB)[:, None]; qq = q[m] - p0; vs = om * np.stack([-qq[:, 1], qq[:, 0]], 1)
            vr = vel[m] - vs; vn = (vr * n).sum(1); ap = vn < 0; vel[m] = vel[m] - ((1 + 0.5) * vn * ap)[:, None] * n
    # wall + gate
    d = np.hypot(pos[:, 0], pos[:, 1]) + 1e-9; m = d > R - rad
    if m.any():
        idx = np.nonzero(m)[0]
        for i in idx:
            if esc[i] > 0: continue
            if esc[i] < 0:
                if d[i] > R + rad[i] + 4: esc[i] = t
                continue
            if gate_open(t) and pos[i, 1] > 0 and abs(pos[i, 0]) + rad[i] <= GATE + 0.01:
                esc[i] = -1.0; continue
            n = pos[i] / d[i]; pos[i] = n * (R - rad[i]); vn = vel[i] @ n
            if vn > 0: vel[i] -= 1.45 * vn * n; tvec = np.array([-n[1], n[0]]); vel[i] -= 0.03 * (vel[i] @ tvec) * tvec


def simulate(seed, until=DUR + 1.5, save=True):
    pos, vel, rad, invm = init(seed); esc = np.zeros(N + 1); t = 0.0; frames = []; hits = []; nf = 0; gate_near = []
    tot = int(until * FPS)
    for f in range(tot):
        for _ in range(SUB):
            t += DT; step(pos, vel, rad, invm, t, esc, hits)
            if esc[0]: pass
        frames.append(pos.astype(np.float32).copy())
        gx, gy = pos[0]
        if gate_open(t) and gy > R - 80 and abs(gx) < 60: gate_near.append(t)
        if esc[0] > 0 and t > esc[0] + 1.6: break
    return dict(frames=frames, esc=float(esc[0]), hits=hits, near=gate_near, rad=rad.copy())


if __name__ == '__main__':
    if sys.argv[1] == 'sim':
        t0 = time.time(); o = simulate(int(sys.argv[2]), until=float(sys.argv[3]) if len(sys.argv) > 3 else DUR + 1.5)
        print('seed', sys.argv[2], 'esc', o['esc'], 'near', (round(o['near'][0], 1), round(o['near'][-1], 1)) if o['near'] else None, 'frames', len(o['frames']), 'time', round(time.time() - t0), flush=True)
        pickle.dump(o, open(f'/tmp/gold_{sys.argv[2]}.pkl', 'wb'))


# ---------------------------------------------------------------- rendering
def render(seed, name, o=None):
    if o is None:
        import os
        o = pickle.load(open(f'/tmp/gold_{seed}.pkl', 'rb')) if os.path.exists(f'/tmp/gold_{seed}.pkl') else simulate(seed, until=22.0)
    F = o['frames']; T = o['esc']; nfr = min(len(F), int((T + 1.5) * FPS)); rng = np.random.default_rng(11)
    cols = np.array([hsv(h, 235, 255) for h in (60, 105, 0, 140, 30)], np.uint8); cid = rng.integers(0, 5, N + 1)
    dark = (cols * 0.45).astype(np.uint8)
    bars_col = [(255, 80, 200), (80, 255, 220), (255, 160, 60), (160, 120, 255)]
    # audio
    ev = []
    last = -1.0
    for (t, v) in o['hits']:
        if t - last > 0.09: ev.append((t, note(5 + int(v / 90) % 10, 261.63), min(0.5, 0.22 + v / 3000))); last = t
    for a, b in OPEN: ev.append((a, 880.0, 0.35)); ev.append((a + 0.02, 1320.0, 0.25))
    tb = 0.0
    while tb < T: ev.append((tb, 55.0, 0.28)); tb += 0.5
    for q in range(10): ev.append((T + q * 0.05, 330 + q * 70, 0.5))
    meta = dict(title="1000 BALLS vs 1 GOLDEN BALL ✨ Can It Escape?", description=DESC.format(hook="1000 balls, one tiny gate. Can the golden ball escape?"), tags=TAGS + ["golden ball", "1000 balls", "escape", "ball escape"])
    wr = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; sparks = []; trail = []; conf = Confetti(n=140, seed=3, cx=540, cy=1000)
    import random as rd
    for fi in range(nfr):
        t = fi / FPS; P = F[fi]; fr = np.zeros((H, W, 3), np.uint8)
        # arena ring (gap at the bottom gate)
        gopen = gate_open(t)
        for k in range(0, 360, 1):
            pass
        ring = np.zeros_like(fr)
        gap = math.degrees(math.asin(GATE / R)) + 1.0
        cv2.ellipse(ring, (CXA, CYA), (int(R + 6), int(R + 6)), 0, 90 + gap, 90 + 360 - gap, (60, 200, 255), 8, cv2.LINE_AA)
        fr = cv2.add(fr, ring)
        gx0 = CXA - int(GATE) - 2; gx1 = CXA + int(GATE) + 2; gy = CYA + int(R) + 6
        if gopen:
            pul = 0.6 + 0.4 * math.sin(t * 18); cv2.line(fr, (gx0 - 6, gy - 4), (gx0 - 6, gy + 18), (90, int(255 * pul), 140), 6, cv2.LINE_AA); cv2.line(fr, (gx1 + 6, gy - 4), (gx1 + 6, gy + 18), (90, int(255 * pul), 140), 6, cv2.LINE_AA)
        else: cv2.line(fr, (gx0, gy), (gx1, gy), (255, 60, 80), 8, cv2.LINE_AA)
        # bars
        for bi, (p0, L, om, ts) in enumerate(BARS):
            if t < ts: continue
            al = min(1.0, (t - ts) / 0.5); ang = om * (t - ts); a = (CXA + p0[0], CYA + p0[1]); b = (CXA + p0[0] + math.cos(ang) * L, CYA + p0[1] + math.sin(ang) * L)
            col = tuple(int(c * al) for c in bars_col[bi])
            cv2.line(fr, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), col, int(2 * RB), cv2.LINE_AA)
            cv2.line(fr, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), tuple(min(255, int(c * 0.4 + 140 * al)) for c in col), 5, cv2.LINE_AA)
            cv2.circle(fr, (int(a[0]), int(a[1])), 16, (255, 255, 255), -1, cv2.LINE_AA)
        # balls
        for i in range(1, N + 1):
            x, y = int(CXA + P[i, 0]), int(CYA + P[i, 1])
            if y > H + 20: continue
            c = cols[cid[i]]; d = dark[cid[i]]
            cv2.circle(fr, (x, y), 10, (int(d[0]), int(d[1]), int(d[2])), -1, cv2.LINE_AA); cv2.circle(fr, (x, y), 8, (int(c[0]), int(c[1]), int(c[2])), -1, cv2.LINE_AA)
            cv2.circle(fr, (x - 3, y - 3), 2, (255, 255, 255), -1, cv2.LINE_AA)
        # sparks from fast collisions
        if fi > 1:
            v1 = (F[fi] - F[fi - 1]) * FPS; v0 = (F[fi - 1] - F[fi - 2]) * FPS; dv = np.hypot(*(v1 - v0).T); idx = np.argsort(-dv)[:5]
            for i in idx:
                if dv[i] > 900 and len(sparks) < 260:
                    for _ in range(3): sparks.append([P[i, 0], P[i, 1], rd.uniform(-260, 260), rd.uniform(-260, 260), 0.3, int(cid[i])])
        ns = []
        for sp in sparks:
            sp[0] += sp[2] / FPS; sp[1] += sp[3] / FPS; sp[4] -= 1.0 / FPS
            if sp[4] > 0:
                k_ = sp[4] / 0.3; c = cols[sp[5]]; cv2.circle(fr, (int(CXA + sp[0]), int(CYA + sp[1])), 2 + int(2 * k_), (int(255 * k_ * 0.6 + c[0] * 0.4), int(255 * k_ * 0.6 + c[1] * 0.4), int(255 * k_ * 0.6 + c[2] * 0.4)), -1, cv2.LINE_AA); ns.append(sp)
        sparks = ns
        # golden ball: trail, halo, core
        gp = (float(P[0, 0]), float(P[0, 1])); trail.append(gp); trail = trail[-26:]
        for j, (tx, ty) in enumerate(trail):
            k_ = (j + 1) / len(trail); cv2.circle(fr, (int(CXA + tx), int(CYA + ty)), int(2 + 6 * k_), (int(255 * k_), int(190 * k_), int(40 * k_)), -1, cv2.LINE_AA)
        gxy = (int(CXA + gp[0]), int(CYA + gp[1])); pul = 1.0 + 0.12 * math.sin(t * 9)
        halo = np.zeros_like(fr); cv2.circle(halo, gxy, int(30 * pul), (255, 170, 20), -1, cv2.LINE_AA); halo = cv2.GaussianBlur(halo, (0, 0), 14); fr = cv2.add(fr, (halo * 0.9).astype(np.uint8))
        cv2.circle(fr, gxy, int(24 * pul), (255, 215, 80), 3, cv2.LINE_AA); cv2.circle(fr, gxy, 8, (255, 205, 50), -1, cv2.LINE_AA); cv2.circle(fr, gxy, 3, (255, 255, 230), -1, cv2.LINE_AA)
        if t >= T:
            conf.draw(fr)
        fr = bloom(fr)
        if t < T:
            its = [("1000 BALLS", 540, 140, 120, (255, 255, 255)), ("vs 1 GOLDEN BALL", 540, 265, 74, (255, 214, 90)), ("Will it escape?", 540, 1700, 64, (255, 255, 255))]
        else:
            its = [("1000 BALLS", 540, 140, 120, (255, 255, 255)), ("vs 1 GOLDEN BALL", 540, 265, 74, (255, 214, 90)), ("IT ESCAPED!", 540, 1700, 96, (90, 255, 160))]
        img = text_frame(fr, its); first = img if first is None else first; wr.write(img)
        if fi % 120 == 0: print('frame', fi, '/', nfr, flush=True)
    for j in range(1, 13): wr.write(cv2.addWeighted(img, 1 - j / 13.0, first, j / 13.0, 0))
    _tail(wr, ev, meta, name, T)
    print('done', name, nfr / FPS + 0.2, flush=True)


if __name__ == '__main__' and sys.argv[1] == 'render':
    render(int(sys.argv[2]), sys.argv[3])
