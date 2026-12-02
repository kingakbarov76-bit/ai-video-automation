"""Two funnels side by side, same hole, same ball count, different balls: who empties first?"""
import math, json, os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen
from gen import W, H, FPS, Writer, text_frame, draw_spheres, _cfs


def sim_funnel(name, p):
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(p['seed']); N = p.get('n', 700); hole = p.get('hole', 54.0); G = p.get("g", 700.0)
    XC = [290.0, 790.0]; YT, YH, YB = 560.0, 1180.0, 1800.0; HW = 230.0
    cols = [_cfs(110, 200, 255), _cfs(14, 220, 255)]
    # per side radii
    r_l = np.full(N, 6.5); r_r = np.clip(rng.normal(6.5, 2.4, N), 3.5, 8.5)
    R = [r_l, r_r]
    pos = []; vel = []
    for s in range(2):
        r_ = R[s]; k = int(math.ceil(math.sqrt(N * 1.1))); xs = np.linspace(-HW + 14, HW - 14, k); ys = np.linspace(YT - 330, YT + 40, int(math.ceil(N / k)) + 1)
        pts = np.array([(x, y) for y in ys for x in xs])[:N]; pts = pts + rng.uniform(-3, 3, pts.shape)
        pos.append(np.stack([XC[s] + pts[:, 0], pts[:, 1]], 1)); vel.append(np.zeros((N, 2)))
    def segs(s):
        x0 = XC[s]; hh = hole / 2
        return [((x0 - HW, YT - 380), (x0 - HW, YT)), ((x0 + HW, YT - 380), (x0 + HW, YT)), ((x0 - HW, YT), (x0 - hh, YH)), ((x0 + HW, YT), (x0 + hh, YH)),
                ((x0 - HW, YH + 60), (x0 - HW, YB)), ((x0 + HW, YH + 60), (x0 + HW, YB)), ((x0 - HW, YB), (x0 + HW, YB))]
    SEG = [segs(0), segs(1)]
    TH = 6.0; sub = p.get("sub_steps", 10); dt = 1.0 / (FPS * sub); frames = []; t = 0.0; hits = []; done_at = [None, None]; tmax = p.get('tmax', 32.0); passed = [np.zeros(N, bool), np.zeros(N, bool)]
    start_delay = 0.6
    def step():
        nonlocal t
        t += dt
        for s in range(2):
            P, V, r_ = pos[s], vel[s], R[s]
            if t > start_delay: V[:, 1] += G * dt
            P += V * dt
            for (a, b) in SEG[s]:
                a = np.array(a); b = np.array(b); ab = b - a; tt = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1); cp = a + tt[:, None] * ab; dv = P - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); m = dl < r_ + TH / 2
                if m.any():
                    nn = dv[m] / np.maximum(dl[m, None], 1e-6); P[m] = cp[m] + nn * (r_[m] + TH / 2 + 0.5)[:, None]; vn = (V[m] * nn).sum(1, keepdims=True); V[m] -= (1.25) * np.minimum(vn, 0) * nn; V[m] *= 0.985
            # hold balls above the hole until start (closed gate)
            if t <= start_delay:
                g = (P[:, 1] > YH - 20) & (np.abs(P[:, 0] - XC[s]) < hole); P[g, 1] = YH - 20; V[g] = 0
            tr = cKDTree(P).query_pairs(2 * 11.0, output_type='ndarray')
            if len(tr):
                i, j = tr[:, 0], tr[:, 1]; dv = P[i] - P[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); rs = r_[i] + r_[j]; m = dl < rs
                if m.any():
                    i, j, dv, dl, rs = i[m], j[m], dv[m], dl[m], rs[m]; nn = dv / dl[:, None]; ov = (rs - dl)[:, None]; mi = r_[i] ** 2; mj = r_[j] ** 2; wi = (mj / (mi + mj))[:, None]; wj = 1 - wi
                    np.add.at(P, i, nn * ov * wi * 0.9); np.add.at(P, j, -nn * ov * wj * 0.9)
                    rv = ((V[i] - V[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0) * 0.5
                    np.add.at(V, i, -imp * nn * wi * 2); np.add.at(V, j, imp * nn * wj * 2)
            np.clip(V, -700, 700, out=V)
            crossed = (P[:, 1] > YH + 10) & ~passed[s]
            if crossed.any():
                passed[s] |= crossed
                if t > start_delay: hits.extend([t - 0.0] * int(min(crossed.sum(), 3)))
    total_frames = int(tmax * FPS)
    for fi in range(total_frames):
        for _ in range(sub): step()
        left = [int((~passed[s]).sum()) for s in range(2)]
        frames.append((pos[0].copy(), pos[1].copy(), left))
        for s in range(2):
            if done_at[s] is None and left[s] <= int(0.02 * N): done_at[s] = fi
        if (done_at[0] is not None or done_at[1] is not None) and fi - min(d for d in done_at if d is not None) > int(2.0 * FPS): break
    win = 0 if (done_at[0] is not None and (done_at[1] is None or done_at[0] <= done_at[1])) else (1 if done_at[1] is not None else (0 if frames[-1][2][0] < frames[-1][2][1] else 1))
    wi_fr = min(d for d in done_at if d is not None) if any(d is not None for d in done_at) else len(frames) - 1
    print('frames', len(frames), 'left', frames[-1][2], 'winner', win, 'done', done_at, flush=True)
    yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32); f_ = np.exp(-((xx_ - 540) ** 2 + (yy_ - 1100) ** 2) / (2 * 700.0 ** 2))[..., None]
    bg = (np.array([5, 3, 9], np.float32) + f_ * np.array([22, 12, 26], np.float32)).astype(np.uint8)
    for s in range(2):
        for (a, b) in SEG[s]:
            cv2.line(bg, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (200, 205, 215), int(TH), cv2.LINE_AA)
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); names = p.get('names', ['LEFT', 'RIGHT'])
    sub_t = p.get('sub', 'Pick a side!')
    def render(fi, fin=False):
        pl, pr, left = frames[min(fi, len(frames) - 1)]
        fr = bg.copy(); its = []
        for s, P in enumerate((pl, pr)):
            its_ = [(P[k, 0], P[k, 1], R[s][k], cols[s]) for k in range(len(P)) if P[k, 1] < H + 20]
            draw_spheres(fr, its_, shadow=0.0)
        txt = [(p['title'], 540, 190, p.get('tsize', 64), (255, 255, 255)), (sub_t, 540, 290, 46, (255, 225, 130)),
               (f"{names[0]}  {left[0]}", XC[0], 1850, 56, cols[0]), (f"{names[1]}  {left[1]}", XC[1], 1850, 56, cols[1])]
        if fin: txt += [(f"{names[win]} WINS!", 540, 1000, 110, cols[win])]
        return text_frame(fr, txt)
    for fi in range(len(frames)): w.write(render(fi))
    for j in range(int(2.2 * FPS)): w.write(render(len(frames) - 1, fin=True))
    ev = []
    if hits:
        times = sorted(h_ - start_delay for h_ in hits if h_ > start_delay)
    else: times = []
    dur = (len(frames) / FPS) + 2.2
    gen.AUDIO_OVERRIDE = lambda e_, d_, p_: gen.make_audio_hits(times, d_, p_, None)
    meta = dict(title=p['yt'], description=gen.DESC.format(hook=p['hook']), tags=gen.TAGS + ["funnel", "ball race", "comparison", "pick a side"])
    try: gen._tail(w, ev, meta, name, None)
    finally: gen.AUDIO_OVERRIDE = None


if __name__ == '__main__':
    gen.OUT = '/tmp/splitout'; sim_funnel(sys.argv[1], json.loads(sys.argv[2]))
