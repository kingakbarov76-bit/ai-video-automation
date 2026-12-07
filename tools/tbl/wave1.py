"""Wave 1 formats: fill (fill the circle), wheel (spinning wheel), tower (topple), pick (4-colour last marble).
Usage: python3 wave1.py <fill|wheel|tower|pick> <name> [seed]"""
import sys, math, random
import numpy as np, cv2
import gen
from gen import W, H, FPS, hsv, text_frame, Writer, note, DESC, TAGS, Confetti, _tail

BGC = (6, 6, 14)


def new_frame():
    fr = np.zeros((H, W, 3), np.uint8); fr[:] = BGC
    return fr


def dim(c, k): return tuple(int(x * k) for x in c)


def glow_circle(fr, c, r, col, th=6):
    cv2.circle(fr, (int(c[0]), int(c[1])), int(r), dim(col, 0.35), th + 10, cv2.LINE_AA)
    cv2.circle(fr, (int(c[0]), int(c[1])), int(r), col, th, cv2.LINE_AA)


def sphere(fr, x, y, r, col, alpha=1.0):
    cv2.circle(fr, (int(x), int(y)), int(r), dim(col, 0.55), -1, cv2.LINE_AA)
    cv2.circle(fr, (int(x), int(y)), max(1, int(r * 0.82)), col, -1, cv2.LINE_AA)
    if r >= 9:
        hl = tuple(min(255, int(c * 0.4 + 150)) for c in col)
        cv2.circle(fr, (int(x - r * 0.3), int(y - r * 0.3)), max(1, int(r * 0.28)), hl, -1, cv2.LINE_AA)


def finish_video(w, ev, meta, name, chord_at, first, last):
    for j in range(1, 10): w.write(cv2.addWeighted(last, 1 - j / 10.0, first, j / 10.0, 0))
    _tail(w, ev, meta, name, chord_at)


# =============================================================== FILL
GEN_R = [30, 25, 21, 17.5, 14.5, 12.0]


def sim_fill_run(seed, tmax=18.0):
    rng = np.random.default_rng(seed)
    R = 430.0; C = np.array([540.0, 1010.0]); g = 0.0
    pos = np.array([[C[0] - 120, C[1] - 200]]); vel = np.array([[420.0, -260.0]]); gen_ = np.array([0]); nsp = np.array([0]); cd = np.array([0.0])
    SUB = 6; dt = 1.0 / (FPS * SUB); t = 0.0
    nfr = int(tmax * FPS); frames = []; ev = []
    for fi in range(nfr):
        for _ in range(SUB):
            t += dt
            rad = np.array(GEN_R)[gen_]
            vel[:, 1] += g * dt; pos += vel * dt; cd = np.maximum(cd - dt, 0)
            # walls
            d = pos - C; dist = np.hypot(d[:, 0], d[:, 1]); over = dist + rad - R
            hit = np.where(over > 0)[0]
            newp, newv, newg = [], [], []
            for i in hit:
                n = d[i] / max(dist[i], 1e-6)
                pos[i] -= n * over[i]
                vn = vel[i] @ n
                if vn > 0:
                    vel[i] -= (1 + 0.92) * vn * n
                    tang = np.array([-n[1], n[0]]); vel[i] -= 0.04 * (vel[i] @ tang) * tang
                    if vn > 60 and cd[i] <= 0 and nsp[i] < 3 and gen_[i] < len(GEN_R) - 1:
                        nsp[i] += 1; cd[i] = 0.3
                        gc = gen_[i] + 1; rc = GEN_R[gc]
                        tg = np.array([-n[1], n[0]])
                        for sgn in (-1, 1):
                            p = pos[i] - n * (rad[i] + rc + 2) + tg * sgn * (rc + 3)
                            v = -n * 420 + tg * sgn * rng.uniform(100, 300)
                            newp.append(p); newv.append(v); newg.append(gc)
                        ev.append((t, note(min(14, gen_[i] * 2 + int(rng.integers(0, 2))), 261.63), 0.35))
            if newp:
                pos = np.vstack([pos, newp]); vel = np.vstack([vel, newv]); gen_ = np.concatenate([gen_, newg])
                nsp = np.concatenate([nsp, np.zeros(len(newp), int)]); cd = np.concatenate([cd, np.full(len(newp), 0.25)])
            # ball-ball
            n_ = len(pos)
            if n_ > 1:
                from scipy.spatial import cKDTree
                rad = np.array(GEN_R)[gen_]
                tr = cKDTree(pos); pairs = tr.query_pairs(2 * rad.max() + 0.5, output_type='ndarray')
                if len(pairs):
                    for _it in range(2):
                        a, b = pairs[:, 0], pairs[:, 1]
                        dd = pos[b] - pos[a]; dl = np.hypot(dd[:, 0], dd[:, 1]) + 1e-9; ov = rad[a] + rad[b] - dl
                        m = ov > 0
                        if not m.any(): break
                        a, b, dd, dl, ov = a[m], b[m], dd[m], dl[m], ov[m]
                        nn = dd / dl[:, None]
                        ma = rad[a] ** 2; mb = rad[b] ** 2; tot = ma + mb
                        corr = np.zeros_like(pos)
                        np.add.at(corr, a, -nn * (ov * mb / tot)[:, None] * 0.6)
                        np.add.at(corr, b, nn * (ov * ma / tot)[:, None] * 0.6)
                        pos += corr
                        rv = np.einsum('ij,ij->i', vel[b] - vel[a], nn)
                        ap = rv < 0
                        j = np.where(ap, -(1 + 0.9) * rv / (1 / ma + 1 / mb), 0.0)
                        dv = np.zeros_like(vel)
                        np.add.at(dv, a, -nn * (j / ma)[:, None]); np.add.at(dv, b, nn * (j / mb)[:, None])
                        vel += dv
            spd = np.hypot(vel[:, 0], vel[:, 1]); low = spd < 420
            if low.any(): vel[low] *= (1.0 + 0.012)
        rad = np.array(GEN_R)[gen_]
        pct = float((rad ** 2).sum() / R ** 2) * 100
        frames.append((pos.copy(), gen_.copy(), pct))
    return frames, ev, R, C


def render_fill(name, seed):
    frames, ev, R, C = sim_fill_run(seed)
    final = frames[-1][2]
    pcts = [f[2] for f in frames]
    print('fill final %.1f%% balls %d' % (final, len(frames[-1][0])))
    meta = dict(title="Can It Fill The Circle? Watch 1 Ball Become Hundreds", description=DESC.format(hook="One ball becomes two, then four. Can it reach 100%?"), tags=TAGS + ["fill the circle", "ball split", "growth", "satisfying growth"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None
    hues = [28, 0, 150, 120, 90, 60, 45]
    img = None
    for fi, (pos, gen_, pct) in enumerate(frames):
        fr = new_frame()
        cv2.circle(fr, (int(C[0]), int(C[1])), int(R), (14, 14, 28), -1, cv2.LINE_AA)
        for p, gi in zip(pos, gen_):
            col = (255, 214, 90) if gi == 0 else hsv(hues[gi], 210, 255)
            sphere(fr, p[0], p[1], GEN_R[gi], col)
        glow_circle(fr, C, R + 8, (120, 200, 255), 6)
        t = fi / FPS
        its = [("CAN IT REACH 100%?", 540, 250, 76, (255, 255, 255)),
               (f"{pct:.0f}%", 540, 420, 150, (255, 230, 120)),
               (f"BALLS: {len(pos)}", 540, 1640, 70, (255, 255, 255))]
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    # ending
    fr = None
    endn = int(2.0 * FPS)
    pos, gen_, pct = frames[-1]
    for k in range(endn):
        fr = new_frame()
        cv2.circle(fr, (int(C[0]), int(C[1])), int(R), (14, 14, 28), -1, cv2.LINE_AA)
        for p, gi in zip(pos, gen_):
            col = (255, 214, 90) if gi == 0 else hsv(hues[gi], 210, 255)
            sphere(fr, p[0], p[1], GEN_R[gi], col)
        glow_circle(fr, C, R + 8, (120, 255, 170), 6)
        head = "SO CLOSE!" if final >= 80 else ("NOT EVEN CLOSE!" if final < 60 else "ALMOST!")
        its = [(head, 540, 250, 110, (255, 120, 120)), (f"FINAL: {final:.0f}%", 540, 420, 150, (255, 230, 120))]
        if k > 15: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        img = text_frame(fr, its); w.write(img)
    tl = len(frames) / FPS
    finish_video(w, ev, meta, name, tl, first, img)


# =============================================================== WHEEL
def sim_wheel_run(seed, tmax=19.0):
    rng = random.Random(seed)
    g = 9800.0; mus = rng.uniform(1.15, 1.35); muk = mus * 0.82
    R = 260.0; rb = 18.0
    w0 = 30 * 2 * math.pi / 60; w1 = 180 * 2 * math.pi / 60
    r0 = rng.uniform(36, 56); ang0 = rng.uniform(0, 6.28)
    p = np.array([math.cos(ang0) * r0, math.sin(ang0) * r0])
    TR = 18.0

    def om(t): return w0 + (w1 - w0) * min(1.0, t / TR)

    def omd(t): return (w1 - w0) / TR if t < TR else 0.0
    dt = 1.0 / 1200; t = 0.0; theta = 0.0; rot = 0.0
    v = om(0) * np.array([-p[1], p[0]]); stuck = True; fell = None
    out = []; step_per_frame = int(1200 / FPS); slip_t = None
    while t < tmax:
        spf = step_per_frame if slip_t is None else step_per_frame // 6
        for _ in range(spf):
            w = om(t); wd = omd(t)
            if fell is None:
                perp = np.array([-p[1], p[0]]); vs = w * perp
                if stuck:
                    areq = wd * perp - w * w * p
                    if np.hypot(*areq) <= mus * g: v = vs.copy()
                    else:
                        stuck = False
                        if slip_t is None: slip_t = t
                if not stuck:
                    vr = v - vs; sp = np.hypot(*vr)
                    if sp < 4.0 and np.hypot(*(wd * perp - w * w * p)) <= mus * g:
                        stuck = True; v = vs.copy()
                    else:
                        v = v - muk * g * vr / max(sp, 1e-9) * dt
                p = p + v * dt
                rot += w * dt / (2 * math.pi)
                if np.hypot(*p) + rb * 0.4 > R and fell is None:
                    fell = (t, rot)
            else:
                p = p + v * dt; v = v + np.array([0, 0.0]) * dt
            theta += w * dt; t += dt
        out.append((t, theta, p.copy(), rot, fell is not None, w))
        if fell is not None and t > fell[0] + 0.3: break
    return out, fell, R, rb


def find_wheel_seed(lo=15.0, hi=17.5):
    for s in range(1, 400):
        out, fell, R, rb = sim_wheel_run(s)
        if fell and lo <= fell[0] <= hi: return s, fell
    return 1, None


def render_wheel(name, seed):
    out, fell, R, rb = sim_wheel_run(seed)
    print('wheel fell', fell)
    SC = 1.45; C = (540, 1000)
    meta = dict(title="How Fast Before It Falls? Ball On A Spinning Wheel", description=DESC.format(hook="How many rotations can the ball survive?"), tags=TAGS + ["spinning wheel", "centrifugal force", "friction", "rotation"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; ev = []
    tfall = fell[0] if fell else None
    lastbeat = -1.0; img = None
    n_extra = int(2.0 * FPS)
    allf = len(out)
    for fi in range(allf + n_extra):
        k = min(fi, allf - 1)
        t, theta, p, rot, fl, om_ = out[k]
        fr = new_frame()
        rr = R * SC
        cv2.circle(fr, C, int(rr), (18, 18, 36), -1, cv2.LINE_AA)
        # spokes + coloured sectors
        sectors = 12
        for s in range(sectors):
            a0 = theta + s * 2 * math.pi / sectors
            pts = [C] + [(C[0] + math.cos(a0 + q * (2 * math.pi / sectors) / 6) * rr * 0.97, C[1] + math.sin(a0 + q * (2 * math.pi / sectors) / 6) * rr * 0.97) for q in range(7)]
            col = hsv(s * 15 + 10, 120, 70 if s % 2 else 40)
            cv2.fillPoly(fr, [np.array(pts, np.int32)], col, cv2.LINE_AA)
        for s in range(sectors):
            a0 = theta + s * 2 * math.pi / sectors
            col = (255, 255, 255) if s == 0 else hsv(s * 15 + 10, 200, 255)
            cv2.line(fr, (int(C[0] + math.cos(a0) * rr * 0.12), int(C[1] + math.sin(a0) * rr * 0.12)), (int(C[0] + math.cos(a0) * rr * 0.97), int(C[1] + math.sin(a0) * rr * 0.97)), col, 5 if s == 0 else 3, cv2.LINE_AA)
        for rg in (0.33, 0.66):
            cv2.circle(fr, C, int(rr * rg), (50, 50, 90), 2, cv2.LINE_AA)
        glow_circle(fr, C, rr, (120, 200, 255), 7)
        cv2.circle(fr, C, 16, (255, 255, 255), -1, cv2.LINE_AA)
        bx, by = C[0] + p[0] * SC, C[1] + p[1] * SC
        if fi < allf or not fl:
            if fl:
                sc2 = max(0.0, 1 - (t - tfall) / 0.3); br = rb * SC * (1 + 0.8 * (1 - sc2))
                if sc2 > 0.02: sphere(fr, bx, by, br, (255, 214, 90))
            else:
                glow_c = cv2.circle(fr, (int(bx), int(by)), int(rb * SC * 1.7), (60, 50, 20), -1, cv2.LINE_AA)
                sphere(fr, bx, by, rb * SC, (255, 214, 90))
        rpm = om_ * 60 / (2 * math.pi)
        if fi < allf and not fl:
            its = [("HOW FAST BEFORE IT FALLS?", 540, 230, 62, (255, 255, 255)),
                   (f"ROTATIONS: {rot:.1f}", 540, 1560, 90, (255, 230, 120)),
                   (f"{rpm:.0f} RPM", 540, 1690, 64, (120, 200, 255))]
        else:
            rt = fell[1] if fell else out[-1][3]
            its = [("FELL OFF!" if fell else "STILL HOLDING!", 540, 230, 110, (255, 120, 120)),
                   (f"FELL AT {rt:.1f} ROTATIONS", 540, 1560, 76, (255, 230, 120))]
            if fi - allf > 15 or fi >= allf + 15: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
        if not fl and t - lastbeat > 0.5 / max(1, rpm / 30):
            lastbeat = t; ev.append((t, 130.81 if int(t * 2) % 2 else 98.0, 0.25))
    if fell: ev.append((tfall, 196.0, 0.5)); ev.append((tfall + 0.05, 130.0, 0.5))
    finish_video(w, ev, meta, name, tfall or out[-1][0], first, img)


# =============================================================== TOWER
def tower_params_default():
    return dict(h0=1056.9503855530943, vy=-254.06614000719094, vx=1506.628716714277, ballM=22.310239936218398, fric=0.7173131337885951)


def tower_run(par, tmax=11.0, record=False, TS=0.55):
    import pymunk
    S = 3.4; BW, BH = 34 * S, 24 * S; COLS, ROWS = 3, 10
    GY = 1560.0
    sp = pymunk.Space(); sp.gravity = (0, 900 * S); sp.iterations = 40
    sp.sleep_time_threshold = 0.5
    seg = pymunk.Segment(sp.static_body, (-200, GY), (1300, GY), 10); seg.friction = 0.9; seg.elasticity = 0.1; sp.add(seg)
    wl = pymunk.Segment(sp.static_body, (1052, GY), (1052, -600), 10); wl.friction = 0.5; wl.elasticity = 0.25; sp.add(wl)
    x0 = 590.0; blocks = []; orig = []
    for r in range(ROWS):
        off = (BW / 2) if r % 2 else 0
        for c in range(COLS):
            cx = x0 + c * BW + off + BW / 2; cy = GY - (r + 0.5) * BH
            m = 1.0; mom = pymunk.moment_for_box(m, (BW, BH))
            b = pymunk.Body(m, mom); b.position = (cx, cy)
            s = pymunk.Poly.create_box(b, (BW - 2, BH - 2)); s.friction = par['fric']; s.elasticity = 0.05
            sp.add(b, s); blocks.append((b, s, r)); orig.append((cx, cy))
    xmin = min(o[0] for o in orig) - BW / 2 - 4; xmax = max(o[0] for o in orig) + BW / 2 + 4
    ballR = 17 * S
    bb = pymunk.Body(par['ballM'], pymunk.moment_for_circle(par['ballM'], 0, ballR))
    bb.position = (50, par['h0']); bb.velocity = (par.get('vx', 550 * S), par['vy'])
    bs = pymunk.Circle(bb, ballR); bs.friction = 0.5; bs.elasticity = 0.2; sp.add(bb, bs)
    ev = []
    t = 0.0; SUB = 8; dt = TS / (FPS * SUB); fallen = set(); log = []; frames = []
    lastev = -1.0
    nfr = int(tmax * FPS / TS)
    for fi in range(nfr):
        for _ in range(SUB):
            sp.step(dt); t += dt
        for i, (b, s, r) in enumerate(blocks):
            if i in fallen: continue
            th = b.angle; tilt = abs(((th + math.pi / 2) % math.pi) - math.pi / 2)
            if tilt > math.pi / 4 or b.position.x < xmin or b.position.x > xmax or b.position.y > GY + 10:
                fallen.add(i); log.append(t)
        # impact sounds: block speeds
        sp_speed = max([bb.velocity.length] + [b.velocity.length for b, _, _ in blocks])
        if record:
            frames.append(([(b.position.x, b.position.y, b.angle) for b, _, _ in blocks], (bb.position.x, bb.position.y), len(fallen)))
    return len(fallen), log, frames, (BW, BH, GY, ballR, blocks, ev)


def tower_search():
    import itertools
    best = None
    rng = random.Random(1)
    for it in range(260):
        par = dict(h0=rng.uniform(1000, 1480), vy=rng.uniform(-400, 150), vx=rng.uniform(1200, 2300), ballM=rng.uniform(6, 40), fric=rng.uniform(0.4, 0.8))
        n, log, _, _ = tower_run(par, tmax=9.0)
        spread = (max(log) - min(log)) if log else 0
        score = -abs(n - 20) - (6 if spread < 2.5 else 0)
        if best is None or score > best[0]: best = (score, par, n, spread)
        if n >= 16 and n <= 26 and spread >= 3: return par, n, spread
    return best[1], best[2], best[3]


def render_tower(name, par):
    n, log, frames, (BW, BH, GY, ballR, blocks, _) = tower_run(par, tmax=6.0, record=True, TS=0.55)
    print('tower fallen', n, 'first/last fall t', (min(log), max(log)) if log else None)
    meta = dict(title="Can One Ball Topple The Tower? 30 Blocks", description=DESC.format(hook="One ball. 30 blocks. How many fall?"), tags=TAGS + ["tower", "domino", "block tower", "knock down", "destruction"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; ev = []
    hue_row = [0, 12, 25, 45, 70, 95, 115, 135, 150, 165]
    last_speed = {}
    img = None
    prevp = None
    for fi, (bl, bp, nf) in enumerate(frames):
        fr = new_frame()
        cv2.rectangle(fr, (0, int(GY)), (W, H), (14, 14, 30), -1)
        cv2.line(fr, (0, int(GY)), (W, int(GY)), (120, 200, 255), 5, cv2.LINE_AA); cv2.line(fr, (1052, int(GY)), (1052, 500), (60, 100, 140), 6, cv2.LINE_AA)
        for i, (x, y, a) in enumerate(bl):
            row = blocks[i][2]; col = hsv(hue_row[row], 210, 255)
            hw, hh = BW / 2 - 1, BH / 2 - 1
            c, s = math.cos(a), math.sin(a)
            pts = np.array([(x + c * dx - s * dy, y + s * dx + c * dy) for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))], np.int32)
            cv2.fillPoly(fr, [pts], dim(col, 0.55), cv2.LINE_AA)
            inner = np.array([(x + c * dx * 0.82 - s * dy * 0.7, y + s * dx * 0.82 + c * dy * 0.7) for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))], np.int32)
            cv2.fillPoly(fr, [inner], col, cv2.LINE_AA)
            cv2.polylines(fr, [pts], True, (255, 255, 255), 2, cv2.LINE_AA)
        sphere(fr, bp[0], bp[1], ballR, (255, 214, 90))
        t = fi / FPS
        if t < 1.0: top = ("ONE BALL. 30 BLOCKS.", 80)
        elif nf == 0 or t < 3.0: top = ("CAN IT FALL?", 110)
        else: top = ("HOW MANY WILL FALL?", 80)
        its = [(top[0], 540, 250, top[1], (255, 255, 255)), (f"BLOCKS FALLEN: {nf:02d}/30", 540, 1720, 66, (255, 230, 120))]
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    # audio from block motion
    prev = None
    for fi in range(1, len(frames)):
        a = frames[fi - 1][0]; b = frames[fi][0]
        sp = [math.hypot(b[i][0] - a[i][0], b[i][1] - a[i][1]) * FPS for i in range(len(a))]
        acc = [abs(sp[i] - (last_speed.get(i, 0))) for i in range(len(a))]
        for i in range(len(a)): last_speed[i] = sp[i]
        m = max(acc)
        if m > 600 and fi / FPS - (ev[-1][0] if ev else -1) > 0.045:
            ev.append((fi / FPS, note(random.Random(fi).randint(0, 9), 196.0), min(0.6, m / 3000)))
    # end card
    endn = int(1.9 * FPS)
    bl, bp, nf = frames[-1]
    conf = Confetti(n=140, seed=3, cx=540, cy=900)
    for k in range(endn):
        fr = new_frame()
        cv2.rectangle(fr, (0, int(GY)), (W, H), (14, 14, 30), -1)
        cv2.line(fr, (0, int(GY)), (W, int(GY)), (120, 200, 255), 5, cv2.LINE_AA)
        for i, (x, y, a) in enumerate(bl):
            row = blocks[i][2]; col = hsv(hue_row[row], 210, 255)
            hw, hh = BW / 2 - 1, BH / 2 - 1; c, s = math.cos(a), math.sin(a)
            pts = np.array([(x + c * dx - s * dy, y + s * dx + c * dy) for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))], np.int32)
            cv2.fillPoly(fr, [pts], dim(col, 0.55), cv2.LINE_AA)
            cv2.polylines(fr, [pts], True, (255, 255, 255), 2, cv2.LINE_AA)
        sphere(fr, bp[0], bp[1], ballR, (255, 214, 90)); conf.draw(fr)
        its = [(f"{nf}/30 BLOCKS FELL!", 540, 250, 96, (90, 255, 160)), ("COMMENT YOUR GUESS", 540, 1720, 56, (255, 255, 255))]
        if k > 18: its.append(("Follow for the next one!", 540, 1620, 50, (255, 220, 120)))
        img = text_frame(fr, its); w.write(img)
    finish_video(w, ev, meta, name, frames[-1][0] and len(frames) / FPS, first, img)


# =============================================================== PICK
RAMPS = [((90, 640), (880, 780)), ((990, 900), (200, 1040)), ((90, 1160), (880, 1300)), ((990, 1420), (300, 1550))]
GATE_X = [935, 145, 935, None]


def pick_run(seed, tmax=19.0, record=False, gates=(5.0, 9.0, 13.0)):
    import pymunk
    rng = random.Random(seed)
    sp = pymunk.Space(); sp.gravity = (0, 800.0); sp.iterations = 30
    st = sp.static_body; stat = []

    def seg(a, b, r=9, fric=0.5, el=0.3):
        s = pymunk.Segment(st, a, b, r); s.friction = fric; s.elasticity = el; sp.add(s); stat.append((a, b, r))
    seg((90, 300), (90, 1800), 10); seg((990, 300), (990, 1800), 10); seg((90, 1790), (990, 1790), 10)
    for a, b in RAMPS: seg(a, b)
    GL = 124
    doors = []
    for gi, tc in enumerate(gates):
        gx = GATE_X[gi]; yv = RAMPS[gi][1][1] - 10
        body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        s = pymunk.Segment(body, (-GL / 2, 0), (GL / 2, 0), 10); s.friction = 0.5; s.elasticity = 0.3; sp.add(body, s)
        doors.append(dict(body=body, tc=tc, gx=gx, y=yv, open_x=(gx + 150) if gx > 540 else (gx - 150)))
    cols = [('RED', 0), ('YELLOW', 28), ('GREEN', 60), ('BLUE', 120)]
    order = list(range(4)); rng.shuffle(order)
    marbles = []; xs = [250, 400, 550, 700]
    for k, ci in enumerate(order):
        b = pymunk.Body(1.0, pymunk.moment_for_circle(1.0, 0, 30)); b.position = (xs[k] + rng.uniform(-40, 40), 520 + rng.uniform(-30, 30)); b.velocity = (rng.uniform(-40, 40), rng.uniform(0, 60))
        s = pymunk.Circle(b, 30); s.friction = 0.4; s.elasticity = 0.35; sp.add(b, s); marbles.append(dict(b=b, name=cols[ci][0], hue=cols[ci][1], out=None))

    def dx_(d, t):
        u = min(1.0, max(0.0, (t - (d['tc'] - 0.5)) / 0.5)); u = u * u * (3 - 2 * u)
        return d['open_x'] + (d['gx'] - d['open_x']) * u
    SUB = 8; dt = 1.0 / (FPS * SUB); t = 0.0; winner = None; frames = []
    for fi in range(int(tmax * FPS)):
        for _ in range(SUB):
            for d in doors:
                x0 = dx_(d, t); x1 = dx_(d, t + dt)
                d['body'].position = (x0, d['y']); d['body'].velocity = ((x1 - x0) / dt, 0)
            sp.step(dt); t += dt
        for gi, d in enumerate(doors):
            if t >= d['tc'] and winner is None:
                for m in marbles:
                    if m['out'] is None and m['b'].position.y < RAMPS[gi][1][1] + 20 - 0 and m['b'].position.y < d['y'] + 25 and (gi == 0 or m['b'].position.y < d['y'] + 25):
                        m['out'] = (t, gi)
        if winner is None:
            for m in marbles:
                if m['out'] is None and m['b'].position.y > 1650: winner = (m['name'], t); break
        if record:
            frames.append(([(m['b'].position.x, m['b'].position.y, m['out'] is not None) for m in marbles], [(d['body'].position.x, d['y'], GL) for d in doors], [], winner))
        if winner is not None and t - winner[1] > 1.0 and not record: break
    return dict(winner=winner, outs=[m['out'] for m in marbles], names=[m['name'] for m in marbles], frames=frames, pegs=[], stat=stat, marbles=marbles, t=t)


def pick_search(lo=14.0, hi=18.0, gates=(5.0, 9.0, 13.0)):
    for s in range(1, 800):
        r = pick_run(s, 19.0, gates=gates)
        if not r['winner']: continue
        gi = [o[1] for o in r['outs'] if o]
        if len(set(gi)) >= 2 and lo <= r['winner'][1] <= hi: return s, r
    return None, None


def render_pick(name, seed):
    r = pick_run(seed, tmax=19.0, record=True, gates=(3.6, 8.0, 12.8))
    wn = r['winner']; print('pick winner', wn, 'outs', r['outs'])
    meta = dict(title="Pick Your Color! One Marble Survives", description=DESC.format(hook="Red, blue, green or yellow? Only one survives."), tags=TAGS + ["marble race", "marble run", "pick a color", "survival"])
    w = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; ev = []
    frames = r['frames']; names = r['names']; marbles = r['marbles']
    tend = (wn[1] + 1.8) if wn else 19.0
    nshow = min(len(frames), int(tend * FPS)); img = None
    hues = [m['hue'] for m in marbles]
    for fi in range(nshow):
        mp, dp, kp, win_ = frames[fi]
        fr = new_frame(); t = fi / FPS
        cv2.rectangle(fr, (90, 330), (990, 1790), (10, 10, 22), -1)
        for x, y, rr in r['pegs']:
            cv2.circle(fr, (int(x), int(y)), rr + 4, (90, 70, 40), -1, cv2.LINE_AA); cv2.circle(fr, (int(x), int(y)), rr, (255, 190, 80), -1, cv2.LINE_AA)
        for a, b, rr in r['stat']:
            cv2.line(fr, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (120, 200, 255), int(rr * 2), cv2.LINE_AA)
        for (x, y, L) in dp:
            if 60 < x < 1030: cv2.line(fr, (int(x - L / 2), int(y)), (int(x + L / 2), int(y)), (255, 80, 110), 20, cv2.LINE_AA)
        cv2.line(fr, (100, 1650), (980, 1650), (90, 255, 160), 6, cv2.LINE_AA)
        for i, (x, y, out) in enumerate(mp):
            col = (70, 70, 80) if out else hsv(hues[i], 230, 255)
            sphere(fr, x, y, 30, col)
            if out:
                cv2.line(fr, (int(x - 14), int(y - 14)), (int(x + 14), int(y + 14)), (255, 90, 90), 5, cv2.LINE_AA); cv2.line(fr, (int(x + 14), int(y - 14)), (int(x - 14), int(y + 14)), (255, 90, 90), 5, cv2.LINE_AA)
        alive = sum(1 for m in mp if not m[2])
        its = [("PICK YOUR COLOR!", 540, 180, 100, (255, 255, 255)), (f"ALIVE: {alive}", 540, 300, 60, (255, 230, 120))]
        img = np.array(text_frame(fr, its))
        # colour chips
        chips = Image_chips = None
        for i in range(4):
            cx = 190 + i * 230
            col = (70, 70, 80) if mp[i][2] else hsv(hues[i], 230, 255)
            cv2.circle(img, (cx, 400), 22, col, -1, cv2.LINE_AA)
        first = img if first is None else first; w.write(img)
    # win text overlay frames
    if wn:
        mp, dp, kp, win_ = frames[min(len(frames) - 1, nshow - 1)]
        wi = names.index(wn[0])
        for k in range(int(1.0 * FPS)):
            fr = img.copy()
            its = [(f"{wn[0]} WINS!", 540, 520, 120, hsv(hues[wi], 200, 255))]
            if k > 12: its.append(("Follow for the next one!", 540, 1850, 44, (255, 220, 120)))
            img2 = text_frame(fr, its); w.write(img2); img = img2
    for o in r['outs']:
        if o: ev += [(o[0], 98.0, 0.6), (o[0] + 0.03, 147.0, 0.4)]
    if wn: ev += [(wn[1], 392.0, 0.5), (wn[1] + 0.1, 523.0, 0.5)]
    for i in range(0, int(wn[1] * 2) if wn else 30): ev.append((i * 0.5, 130.81 if i % 2 else 98.0, 0.15))
    finish_video(w, ev, meta, name, wn[1] if wn else 17.0, first, img)


if __name__ == '__main__':
    kind, name = sys.argv[1], sys.argv[2]
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    if kind == 'fill': render_fill(name, seed)
    elif kind == 'wheel': render_wheel(name, seed)
    elif kind == 'tower': render_tower(name, tower_params_default())
    elif kind == 'pick': render_pick(name, seed)
