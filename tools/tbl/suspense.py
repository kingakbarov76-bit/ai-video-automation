"""Suspense formats (<=20 s): visible counter, question in title, unknown outcome, result text at the end.
  python3 suspense.py escape <name>   # 'How long until the ball escapes?' timer
  python3 suspense.py reveal <name> <kind> # hidden picture uncovered by bouncing balls (apple|icecream|strawberry)
  python3 suspense.py attempts <name> # 'Can it escape?' attempt counter
"""
import sys, math, random
import numpy as np, cv2
from PIL import Image, ImageDraw
import gen
from gen import W, H, FPS, hsv, text_frame, Writer, note, DESC, TAGS, Confetti, _tail, bloom, font

BGC = (6, 6, 14); CX, CY = 540, 1000


def flash(img, f, dur=0.18):
    if f < dur: return cv2.addWeighted(img, 1 - 0.65 * (1 - f / dur), np.full_like(img, 255), 0.65 * (1 - f / dur), 0)
    return img


def bass(ev, t_end, step=0.6):
    tb = 0.0
    while tb < t_end: ev.append((tb, 55.0, 0.3)); tb += step


# ============================================================ A: escape with timer
def esc_run(seed, nr=6, tmax=22.0):
    rng = np.random.default_rng(seed); R = [110 + 62 * i for i in range(nr)]; th = 10.0; r = 13.0
    g0 = rng.uniform(0, 6.283, nr); w = [(0.45 + rng.uniform(0, 0.75)) * (1 if i % 2 == 0 else -1) for i in range(nr)]; hw = 0.34
    p = np.array([0.0, -30.0]); v = np.array([rng.uniform(-250, 250), 0.0]); g = 520.0
    sub = 8; dt = 1.0 / (FPS * sub); t = 0.0; traj = []; hits = []; passes = []; esc = None; reg_prev = 0
    while t < tmax:
        for _ in range(sub):
            t += dt; v[1] += g * dt; dp = p.copy(); p = p + v * dt
            d = math.hypot(p[0], p[1]); dprev = math.hypot(dp[0], dp[1]); n = p / max(d, 1e-6); ang = math.atan2(p[1], p[0])
            if esc is None:
                for i in range(nr):
                    if abs(d - R[i]) < th / 2 + r:
                        a = (ang - (g0[i] + w[i] * t) + math.pi) % (2 * math.pi) - math.pi
                        if abs(a) < hw - 0.5 * r / R[i]: continue
                        inside = dprev < R[i]; vr = v @ n
                        if inside and vr > 0 or (not inside) and vr < 0:
                            jt = rng.uniform(-0.45, 0.45); c_, s_ = math.cos(jt), math.sin(jt); n2 = np.array([n[0] * c_ - n[1] * s_, n[0] * s_ + n[1] * c_])
                            v -= 1.9 * (v @ n2) * n2; v += np.array([-n[1], n[0]]) * rng.uniform(-260, 260)
                            sp = math.hypot(v[0], v[1])
                            if sp < 640: v *= 640 / max(sp, 1)
                        p = n * ((R[i] - th / 2 - r) if inside else (R[i] + th / 2 + r)); hits.append((t, i))
                        break
                reg = sum(1 for i in range(nr) if d > R[i])
                if reg != reg_prev: passes.append((t, reg)); reg_prev = reg
                if d > R[-1] + th / 2 + r + 6: esc = t
        traj.append((p[0], p[1], t))
    return dict(R=R, g0=g0, w=w, hw=hw, traj=traj, hits=hits, passes=passes, T=esc, th=th)


def sim_escape(name):
    best = None
    for s in range(1, 3000):
        o = esc_run(s)
        if o['T'] and 9.5 <= o['T'] <= 15.3 and len(o['hits']) > 10:
            xs = np.array([q[0] for q in o['traj']]); dx = np.diff(xs); fr_r = (dx > 0).mean(); ch = int((np.diff(np.sign(dx)) != 0).sum())
            wins = [np.sign(dx[i:i + 30].sum()) for i in range(0, len(dx) - 30, 30)]
            if 0.3 <= fr_r <= 0.7 and ch > 40 and min(wins.count(1), wins.count(-1)) >= 0.4 * len(wins): best = (s, o); break
    s, o = best; T = o['T']; print('seed', s, 'T', round(T, 2), flush=True)
    R, g0, w, hw, traj, th = o['R'], o['g0'], o['w'], o['hw'], o['traj'], o['th']
    ev = [(t, note(2 + (i * 3 + k) % 12, 261.63), 0.25) for k, (t, i) in enumerate(o['hits'])]
    ev += [(t, 330 + 40 * k, 0.35) for k, (t, rg) in enumerate(o['passes'])]
    bass(ev, T)
    conf = Confetti(n=170, seed=s, cx=540, cy=1000)
    meta = dict(title="How Long Until The Ball Escapes? Watch The Timer!", description=DESC.format(hook="6 rings, one ball. How long until it escapes?"), tags=TAGS + ["ball escape", "timer", "rings", "can it escape"])
    wr = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; nfr = int((T + 1.8) * FPS); trail = []
    for fi in range(nfr):
        t = fi / FPS; k = min(len(traj) - 1, int(t * FPS)); x, y, _t = traj[k]
        fr = np.zeros((H, W, 3), np.uint8); fr[:] = BGC
        for i, Ri in enumerate(R):
            col = hsv(i * 24 + 150, 210, 255); a0 = g0[i] + w[i] * t
            cv2.ellipse(fr, (CX, CY), (Ri, Ri), 0, math.degrees(a0 + hw), math.degrees(a0 - hw + 2 * math.pi), col, int(th), cv2.LINE_AA)
        trail.append((x, y)); trail = trail[-16:]
        for j, (tx, ty) in enumerate(trail):
            rr = 3 + 10 * (j / 16.0); cv2.circle(fr, (int(CX + tx), int(CY + ty)), int(rr), tuple(int(c * (j / 16.0)) for c in (255, 255, 255)), -1, cv2.LINE_AA)
        cv2.circle(fr, (int(CX + x), int(CY + y)), 13, (255, 255, 255), -1, cv2.LINE_AA)
        done = t >= T
        if done:
            fr = flash(fr, t - T); conf.draw(fr)
        fr = bloom(fr)
        if not done: its = [("Will The Ball Escape?", 540, 200, 84, (255, 255, 255)), (f"TIME {t:.1f}s", 540, 330, 110, (255, 220, 90)), (f"{([p_[1] for p_ in o['passes'] if p_[0] <= t] or [0])[-1]} / {len(R)} RINGS", 540, 1690, 70, (255, 255, 255))]
        else:
            its = [(f"ESCAPED AT {T:.1f}s!", 540, 250, 110, (90, 255, 160))]
            if t - T > 0.5: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        img = text_frame(fr, its); first = img if first is None else first; wr.write(img)
    for j in range(1, 10): wr.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(T + q * 0.05, 330 + q * 60, 0.5) for q in range(8)]
    _tail(wr, ev, meta, name, T)


# ============================================================ B: hidden picture
def draw_icon(kind, S=840):
    yy = np.linspace(0, 1, S)[:, None, None]
    if kind == 'apple': c1, c2 = np.array([255, 240, 180]), np.array([255, 190, 120])
    elif kind == 'icecream': c1, c2 = np.array([180, 225, 255]), np.array([255, 200, 235])
    else: c1, c2 = np.array([205, 245, 205]), np.array([150, 215, 190])
    img = (c1 * (1 - yy) + c2 * yy).repeat(S, 1).astype(np.uint8).copy(); cx = S // 2
    if kind == 'apple':
        cy = S // 2 + 40
        cv2.circle(img, (cx - 85, cy + 20), 235, (205, 25, 40), -1, cv2.LINE_AA); cv2.circle(img, (cx + 85, cy + 20), 235, (205, 25, 40), -1, cv2.LINE_AA)
        cv2.ellipse(img, (cx, cy + 90), (255, 190), 0, 0, 180, (205, 25, 40), -1, cv2.LINE_AA)
        cv2.ellipse(img, (cx - 130, cy - 40), (60, 100), 30, 0, 360, (240, 90, 100), -1, cv2.LINE_AA)
        cv2.line(img, (cx, cy - 190), (cx + 25, cy - 320), (110, 70, 30), 30, cv2.LINE_AA)
        cv2.ellipse(img, (cx + 115, cy - 270), (95, 42), -28, 0, 360, (50, 170, 60), -1, cv2.LINE_AA)
        return img, 'AN APPLE'
    if kind == 'icecream':
        cy = S // 2 - 40
        cv2.fillConvexPoly(img, np.array([(cx - 170, cy + 80), (cx + 170, cy + 80), (cx, cy + 420)], np.int32), (230, 170, 90), cv2.LINE_AA)
        for k in range(-3, 4): cv2.line(img, (cx + k * 50, cy + 80), (cx + k * 12, cy + 380), (190, 120, 50), 6, cv2.LINE_AA)
        for k in range(1, 5): cv2.line(img, (cx - 170 + k * 28, cy + 80 + k * 70), (cx + 170 - k * 28, cy + 80 + k * 70), (190, 120, 50), 6, cv2.LINE_AA)
        cv2.circle(img, (cx, cy + 30), 190, (255, 140, 190), -1, cv2.LINE_AA)
        for k in range(-3, 4): cv2.circle(img, (cx + k * 55, cy + 90 + (k % 2) * 25), 38, (255, 140, 190), -1, cv2.LINE_AA)
        cv2.circle(img, (cx, cy - 150), 150, (255, 245, 230), -1, cv2.LINE_AA)
        cv2.circle(img, (cx, cy - 300), 42, (215, 20, 50), -1, cv2.LINE_AA); cv2.line(img, (cx, cy - 335), (cx + 40, cy - 400), (80, 130, 50), 9, cv2.LINE_AA)
        return img, 'ICE CREAM'
    cy = S // 2 + 40
    cv2.ellipse(img, (cx, cy), (250, 270), 0, 0, 360, (225, 30, 55), -1, cv2.LINE_AA)
    cv2.fillConvexPoly(img, np.array([(cx - 235, cy + 90), (cx + 235, cy + 90), (cx, cy + 330)], np.int32), (225, 30, 55), cv2.LINE_AA)
    rg = np.random.default_rng(3)
    for k in range(34):
        sx = cx + rg.uniform(-190, 190); sy = cy + rg.uniform(-170, 250)
        if abs(sx - cx) < 235 - max(0, (sy - (cy + 90))) * 0.7: cv2.ellipse(img, (int(sx), int(sy)), (8, 13), 0, 0, 360, (255, 225, 90), -1, cv2.LINE_AA)
    for k in range(7):
        a = -math.pi / 2 + (k - 3) * 0.5
        cv2.ellipse(img, (int(cx + math.cos(a) * 90), int(cy - 230 + math.sin(a) * 20)), (95, 36), math.degrees(a), 0, 360, (50, 170, 70), -1, cv2.LINE_AA)
    cv2.line(img, (cx, cy - 250), (cx + 10, cy - 340), (60, 130, 50), 22, cv2.LINE_AA)
    return img, 'A STRAWBERRY'


def rv_run(seed, nb, S=840, rr=46, thr=0.955, tmax=22.0):
    rng = np.random.default_rng(seed); p = rng.uniform(80, S - 80, (nb, 2)); a = rng.uniform(0, 6.283, nb); v = np.stack([np.cos(a), np.sin(a)], 1) * 820.0
    mask = np.zeros((S, S), np.uint8); sub = 4; dt = 1.0 / (FPS * sub); t = 0.0; frames = []; Tdone = None; hits = []
    while t < tmax:
        for _ in range(sub):
            t += dt; q = p.copy(); p = p + v * dt
            for i in range(nb):
                for ax in (0, 1):
                    if p[i, ax] < rr * 0.5: p[i, ax] = rr * 0.5; v[i, ax] = abs(v[i, ax]); hits.append(t)
                    if p[i, ax] > S - rr * 0.5: p[i, ax] = S - rr * 0.5; v[i, ax] = -abs(v[i, ax]); hits.append(t)
                cv2.line(mask, (int(q[i, 0]), int(q[i, 1])), (int(p[i, 0]), int(p[i, 1])), 255, rr * 2)
        cov = mask.mean() / 255.0; frames.append((p.copy(), cov))
        if cov >= thr and Tdone is None: Tdone = t; break
    return dict(frames=frames, T=Tdone, hits=hits, thr=thr)


def sim_reveal(name, kind):
    S = 840; icon, label = draw_icon(kind, S)
    best = None
    for nb in (4, 5, 6, 3, 7):
        for s in range(1, 60):
            o = rv_run(s, nb)
            if o['T'] and 11.0 <= o['T'] <= 15.5: best = (s, nb, o); break
        if best: break
    s, nb, o = best; T = o['T']; print('seed', s, 'balls', nb, 'T', round(T, 2), flush=True)
    cover = Image.new('RGB', (S, S), (24, 28, 52)); d = ImageDraw.Draw(cover)
    for k in range(0, S, 60): d.line((k, 0, k, S), fill=(32, 36, 66), width=2); d.line((0, k, S, k), fill=(32, 36, 66), width=2)
    d.text((S // 2, S // 2), "?", font=font(560), fill=(70, 78, 130), anchor='mm'); cover = np.asarray(cover)
    ev = [(t, note(2 + k % 13, 261.63), 0.22) for k, t in enumerate(o['hits'][::2])]; bass(ev, T)
    conf = Confetti(n=170, seed=s, cx=540, cy=1000)
    meta = dict(title=f"What Is Hidden Here? Bouncing Balls Reveal The Picture", description=DESC.format(hook="Something is hidden. Can you guess it before it is fully revealed?"), tags=TAGS + ["hidden picture", "guess the picture", "reveal"])
    wr = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; nfr = int((T + 3.4) * FPS)
    mask = np.zeros((S, S), np.uint8); prev = None; frames = o['frames']; x0, y0 = CX - S // 2, CY - S // 2; rr = 46
    for fi in range(nfr):
        t = fi / FPS; k = min(len(frames) - 1, int(t * FPS)); ps, cov = frames[k]
        fr = np.zeros((H, W, 3), np.uint8); fr[:] = BGC
        if t < T:
            if prev is not None:
                for i in range(len(ps)): cv2.line(mask, (int(prev[i, 0]), int(prev[i, 1])), (int(ps[i, 0]), int(ps[i, 1])), 255, rr * 2)
            prev = ps.copy(); m = cv2.GaussianBlur(mask, (0, 0), 4).astype(np.float32)[..., None] / 255.0
        else: m = np.ones((S, S, 1), np.float32)
        board = (icon * m + cover * (1 - m)).astype(np.uint8)
        if t < T:
            for p_ in ps: cv2.circle(board, (int(p_[0]), int(p_[1])), 16, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(board, (int(p_[0]), int(p_[1])), 26, (255, 255, 255), 2, cv2.LINE_AA)
        fr[y0:y0 + S, x0:x0 + S] = board; cv2.rectangle(fr, (x0 - 4, y0 - 4), (x0 + S + 4, y0 + S + 4), (245, 245, 250), 6, cv2.LINE_AA)
        done = t >= T; pct = 100 if done else min(99, int(cov / o['thr'] * 100))
        if done: fr = flash(fr, t - T); conf.draw(fr)
        if not done: its = [("What's Hidden Here?", 540, 250, 80, (255, 255, 255)), (f"REVEALED {pct}%", 540, 1690, 100, (255, 220, 90))]
        else:
            its = [(f"IT'S {label}!", 540, 250, 110, (90, 255, 160))]
            its.append(("Did you guess it?", 540, 1690, 60, (255, 255, 255)) if t - T < 1.6 else ("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        img = text_frame(fr, its); first = img if first is None else first; wr.write(img)
    for j in range(1, 10): wr.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(T + q * 0.05, 330 + q * 60, 0.5) for q in range(8)]
    _tail(wr, ev, meta, name, T)


# ============================================================ C: attempts
def att_run(seed, nmax=15, R=400.0, r=14.0):
    rng = np.random.default_rng(seed); g = 480.0; TA = 1.2; sub = 8; dt = 1.0 / (FPS * sub)
    gph = rng.uniform(0, 6.283); gw = 0.19; gs = 0.75 * rng.choice([-1, 1]); t = 0.0; frames = []; hits = []; succ = None; att = 0
    while att < nmax and succ is None:
        att += 1; a = rng.uniform(0, 6.283); sp = rng.uniform(560, 820); p = np.zeros(2); v = np.array([math.cos(a), math.sin(a)]) * sp; ta = 0.0; out = False
        while True:
            for _ in range(sub):
                t += dt; ta += dt; v[1] += g * dt; p = p + v * dt; d = math.hypot(p[0], p[1])
                if not out and d > R - r:
                    ang = math.atan2(p[1], p[0]); da = (ang - (gph + gs * t) + math.pi) % (2 * math.pi) - math.pi
                    if abs(da) < gw: out = True
                    else:
                        n = p / d; vr = v @ n
                        if vr > 0: v -= 1.98 * vr * n
                        p = n * (R - r); hits.append((t, att))
            frames.append((p[0], p[1], att, gph + gs * t, out))
            if (not out and ta >= TA) or (out and (math.hypot(p[0], p[1]) > R + 260 or ta > 2.0)): break
        if out: succ = att
    return dict(frames=frames, succ=succ, hits=hits, gw=gw, R=R)


def sim_attempts(name):
    best = None
    for s in range(1, 20000):
        o = att_run(s)
        if o['succ'] and 10 <= o['succ'] <= 13 and len(o['frames']) / FPS <= 16.3: best = (s, o); break
    s, o = best; fr_ = o['frames']; n = o['succ']; Tend = len(fr_) / FPS; print('seed', s, 'attempt', n, 'T', round(Tend, 2), flush=True)
    R = o['R']; gw = o['gw']; ev = [(t, note(2 + (a * 2 + k) % 12, 261.63), 0.25) for k, (t, a) in enumerate(o['hits'])]
    ends = [i for i in range(1, len(fr_)) if fr_[i][2] != fr_[i - 1][2]]
    for i in ends: ev.append((i / FPS, 110.0, 0.45)); ev.append((i / FPS, 98.0, 0.4))
    bass(ev, Tend)
    conf = Confetti(n=170, seed=s, cx=540, cy=1000)
    meta = dict(title="Can The Ball Escape? Watch The Attempts!", description=DESC.format(hook="One ball, one tiny moving gap. Which attempt will escape?"), tags=TAGS + ["can it escape", "ball escape", "attempts"])
    wr = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; nfr = len(fr_) + int(3.0 * FPS)
    ghost = np.zeros((H, W, 3), np.uint8); cur = []; last_att = 1
    for fi in range(nfr):
        k = min(fi, len(fr_) - 1); x, y, att, ga, out = fr_[k]; t = fi / FPS; fin = fi >= len(fr_) - 1
        if att != last_att and not fin:
            pts = np.array([(int(CX + px), int(CY + py)) for px, py in cur], np.int32)
            ghost = (ghost * 0.72).astype(np.uint8)
            if len(pts) > 1: cv2.polylines(ghost, [pts], False, hsv(last_att * 17 + 100, 200, 160), 2, cv2.LINE_AA)
            cur = []; last_att = att
        if not fin: cur.append((x, y))
        fr = ghost.copy(); fr = cv2.add(fr, np.full_like(fr, 0) + np.array(BGC, np.uint8))
        cv2.ellipse(fr, (CX, CY), (int(R), int(R)), 0, math.degrees(ga + gw), math.degrees(ga - gw + 2 * math.pi), (245, 245, 250), 6, cv2.LINE_AA)
        hue = att * 17 + 100; tr = cur[-14:]
        for j, (tx, ty) in enumerate(tr): cv2.circle(fr, (int(CX + tx), int(CY + ty)), int(3 + 9 * (j / 14.0)), hsv(hue, 150, int(255 * (j + 1) / 14.0)), -1, cv2.LINE_AA)
        cv2.circle(fr, (int(CX + x), int(CY + y)), 14, (255, 255, 255), -1, cv2.LINE_AA)
        fr = bloom(fr)
        for q in range(15):
            col = (255, 80, 80) if q < att - 1 or (fin and q < n - 1) else ((255, 220, 90) if q == att - 1 else (40, 44, 70))
            if fin and q == n - 1: col = (90, 255, 160)
            cv2.rectangle(fr, (150 + q * 53, 1500), (150 + q * 53 + 44, 1522), col, -1)
        if fin:
            tf = t - len(fr_) / FPS; fr = flash(fr, tf); conf.draw(fr)
            its = [(f"ESCAPED ON ATTEMPT {n}!", 540, 250, 68, (90, 255, 160))]
            if tf > 1.3: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        else: its = [("Can It Escape?", 540, 200, 110, (255, 255, 255)), (f"ATTEMPT {att}", 540, 330, 100, (255, 220, 90))]
        img = text_frame(fr, its); first = img if first is None else first; wr.write(img)
    for j in range(1, 10): wr.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(Tend + q * 0.05, 330 + q * 60, 0.5) for q in range(8)]
    _tail(wr, ev, meta, name, Tend)



# ============================================================ C2: continuous multi-colour race
NAMES = [('RED', 0), ('YELLOW', 28), ('GREEN', 60), ('CYAN', 90), ('BLUE', 120), ('MAGENTA', 150)]
def race_run(seed, nb=6, R=400.0, r=13.0, gw=0.10, tmax=20.0):
    rng = np.random.default_rng(seed); g = 480.0; sub = 8; dt = 1.0 / (FPS * sub)
    gph = rng.uniform(0, 6.283); gs = 0.8 * rng.choice([-1, 1]); p = np.zeros((nb, 2)); a = rng.uniform(0, 6.283, nb)
    v = np.stack([np.cos(a), np.sin(a)], 1) * rng.uniform(500, 800, (nb, 1)); t = 0.0; frames = []; hits = []; win = None; cnt = 0
    while t < tmax and win is None:
        for _ in range(sub):
            t += dt
            for i in range(nb):
                v[i, 1] += g * dt; p[i] += v[i] * dt; d = math.hypot(*p[i])
                if d > R - r:
                    ang = math.atan2(p[i, 1], p[i, 0]); da = (ang - (gph + gs * t) + math.pi) % (2 * math.pi) - math.pi
                    if abs(da) < gw: win = i; break
                    n = p[i] / d; vr = v[i] @ n
                    if vr > 0: v[i] -= 1.99 * vr * n
                    sp = math.hypot(*v[i])
                    if sp < 420: v[i] *= 420 / max(sp, 1)
                    p[i] = n * (R - r); hits.append(t); cnt += 1
            if win is not None: break
        frames.append((p.copy(), gph + gs * t, cnt))
    return dict(frames=frames, win=win, T=t if win is not None else None, hits=hits, gw=gw, R=R)


def sim_race(name):
    best = None
    for s in range(1, 20000):
        o = race_run(s)
        if o['win'] is not None and 11.0 <= o['T'] <= 15.0: best = (s, o); break
    s, o = best; fr_ = o['frames']; T = o['T']; w = o['win']; R = o['R']; gw = o['gw']; print('seed', s, 'T', round(T, 2), 'winner', NAMES[w][0], flush=True)
    ev = [(t, note(2 + k % 13, 261.63), 0.2) for k, t in enumerate(o['hits'][::2])]; bass(ev, T)
    conf = Confetti(n=170, seed=s, cx=540, cy=1000)
    meta = dict(title="Which Ball Escapes First? Tiny Gap!", description=DESC.format(hook="6 balls, one tiny gap. Which colour escapes first?"), tags=TAGS + ["ball escape", "race", "which ball", "tiny gap"])
    wr = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; nfr = int((T + 1.8) * FPS); trails = [[] for _ in NAMES]
    for fi in range(nfr):
        t = fi / FPS; k = min(len(fr_) - 1, fi); ps, ga, cnt = fr_[k]; done = t >= T
        fr = np.zeros((H, W, 3), np.uint8); fr[:] = BGC
        cv2.ellipse(fr, (CX, CY), (int(R), int(R)), 0, math.degrees(ga + gw), math.degrees(ga - gw + 2 * math.pi), (245, 245, 250), 6, cv2.LINE_AA)
        for i, (nm, hue) in enumerate(NAMES):
            tr = trails[i]; tr.append((ps[i, 0], ps[i, 1])); del tr[:-16]
            for j, (tx, ty) in enumerate(tr): cv2.circle(fr, (int(CX + tx), int(CY + ty)), int(3 + 9 * (j / 16.0)), hsv(hue, 230, int(255 * (j + 1) / 16.0)), -1, cv2.LINE_AA)
            cv2.circle(fr, (int(CX + ps[i, 0]), int(CY + ps[i, 1])), 13, hsv(hue, 160, 255), -1, cv2.LINE_AA)
        if done: fr = flash(fr, t - T); conf.draw(fr)
        fr = bloom(fr)
        if not done: its = [("Who Escapes First?", 540, 200, 96, (255, 255, 255)), (f"TIME {t:.1f}s", 540, 330, 100, (255, 220, 90)), (f"{cnt} BOUNCES", 540, 1690, 70, (255, 255, 255))]
        else:
            its = [(f"{NAMES[w][0]} ESCAPED!", 540, 250, 100, tuple(int(c) for c in hsv(NAMES[w][1], 160, 255)))]
            if t - T > 0.5: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        img = text_frame(fr, its); first = img if first is None else first; wr.write(img)
    for j in range(1, 10): wr.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(T + q * 0.05, 330 + q * 60, 0.5) for q in range(8)]
    _tail(wr, ev, meta, name, T)


# ============================================================ D: spikes + stones
PR = 470.0; PV = [(PR * math.cos(math.radians(-90 + 72 * k)), PR * math.sin(math.radians(-90 + 72 * k))) for k in range(5)]
NSP = 7; GAP = (0.30, 0.72); GK = 1; SPY = -250.0


def pent_geom():
    E = []
    for k in range(5):
        a = np.array(PV[k]); b = np.array(PV[(k + 1) % 5]); d = b - a; L = np.hypot(*d); u = d / L; nin = np.array([u[1], -u[0]])
        if nin @ (-(a + b) / 2) < 0: nin = -nin
        E.append((a, b, u, nin, L))
    return E


def sp_run(seed, ndmax=14):
    rng = np.random.default_rng(seed); E = pent_geom(); g = 700.0; r = 14.0; sub = 8; dt = 1.0 / (FPS * sub); atts = []; succ = None; stones = []; timeout = False
    for att in range(1, ndmax + 1):
        p = np.array([rng.uniform(-6, 6), SPY]); v = np.array([rng.uniform(-40, 40), 0.0])
        fr = []; ev = []; t = 0.0; end = None
        while end is None and t < 2.4:
            for _ in range(sub):
                t += dt; v[1] += g * dt; p = p + v * dt
                for (sx, sy) in stones:
                    dd = p - np.array([sx, sy]); dl = math.hypot(*dd)
                    if dl < 2 * r and dl > 1e-6:
                        nn = dd / dl
                        if v @ nn < 0: v -= 1.96 * (v @ nn) * nn
                        p = np.array([sx, sy]) + nn * 2 * r; ev.append(t)
                for k, (A, B, u, nin, L) in enumerate(E):
                    rel = p - A; tt = rel @ u / L; h = rel @ nin
                    if -0.02 <= tt <= 1.02 and h < r:
                        if k == GK and GAP[0] <= tt <= GAP[1]:
                            if h < -r: end = ('out', p.copy())
                            continue
                        if v @ nin < 0: v -= 1.88 * (v @ nin) * nin
                        p = p + nin * (r - h); ev.append(t)
                    # spikes
                    if not (k == GK and GAP[0] - 0.05 <= tt <= GAP[1] + 0.05):
                        for i in range(NSP):
                            c = (i + 0.5) / NSP; uu = (tt - c) * L; hh = h
                            if 0 <= hh <= 44 + r * 0.5 and abs(uu) < 22 * (1 - hh / 46.0) + r * 0.55 and end is None:
                                end = ('dead', p.copy())
                if end: break
            fr.append((p[0], p[1]))
        if end is None: end = ('dead', p.copy()); timeout = True
        atts.append(dict(frames=fr, end=end, ev=ev))
        if end[0] == 'dead': stones.append((end[1][0], end[1][1]))
        if end[0] == 'out': succ = att; break
    return atts, (None if timeout else succ)


def spike_chain(g=2600.0, ts=1.0):
    E = pent_geom()
    def sp_pos(k, i):
        A, B, u, nin, L = E[k]; c = (i + 0.5) / NSP; return A + (B - A) * c + nin * 26
    SP = [sp_pos(2, 3), sp_pos(2, 1), sp_pos(2, 5), sp_pos(3, 1), sp_pos(3, 4), sp_pos(4, 2), sp_pos(0, 3)]
    start = np.array([0.0, SPY]); W = []; prev = start
    for j, S in enumerate(SP):
        d = prev - S; d = d / max(np.hypot(*d), 1e-6) if j else np.array([0.0, -1.0]); W.append(S + d * 28); prev = W[-1]
    exitp = np.array([480.0, 130.0])
    def arc(A, B, T):
        n = max(6, int(round(T * FPS))); T = n / FPS; v = (B - A) / T - np.array([0.0, 0.5 * g * T]); out = []; ev = []
        for f in range(1, n + 1):
            t = f / FPS; q = A + v * t + np.array([0.0, 0.5 * g * t * t]); out.append((q[0], q[1]))
        return out
    def Tof(A, B): return max(0.26, min(0.5, np.hypot(*(B - A)) / 1000.0)) * ts
    fall = []; T0 = math.sqrt(2 * (SP[0][1] - 28 - SPY) / g) * ts; n0 = max(6, int(round(T0 * FPS)))
    atts = []; nst = len(SP)
    for k in range(1, nst + 2):
        pts = [tuple(start)]; frames = []; ev = []; cur = start
        tgt0 = W[0] if k > 1 else SP[0]
        n0 = max(6, int(round(T0 * FPS)))
        for f in range(1, n0 + 1):
            t = f / n0; frames.append((0.0 + (tgt0[0]) * t * t * 0, SPY + (tgt0[1] - SPY) * t * t))
        # straight fall (x constant at target x)
        frames = [(tgt0[0] * (f / n0), SPY + (tgt0[1] - SPY) * (f / n0) ** 2) for f in range(1, n0 + 1)]
        ev.append(len(frames) / FPS); cur = tgt0 if k > 1 else SP[0]
        for j in range(1, k):
            tgt = (W[j] if j < k - 1 else SP[j]) if j < nst else exitp
            if k == nst + 1 and j == nst: tgt = exitp
            seg = arc(cur, tgt, Tof(cur, tgt)); frames += seg; ev.append(len(frames) / FPS); cur = tgt
        if k == nst + 1:
            seg = arc(cur, exitp, 0.4); frames += seg
            atts.append(dict(frames=frames, end=('out', np.array(exitp)), ev=ev))
        else:
            atts.append(dict(frames=frames, end=('dead', np.array(SP[k - 1])), ev=ev))
    return atts, nst + 1


def sim_spike(name):
    s = 0; atts, succ = spike_chain(); tot = sum(len(a['frames']) for a in atts) / FPS; print('attempt', succ, 'T', round(tot, 2), flush=True)
    E = pent_geom(); ev = []; off = 0
    for a in atts:
        ev += [(off / FPS + t, note(2 + int(t * 7) % 12, 261.63), 0.22) for t in a['ev']]
        off += len(a['frames'])
        if a['end'][0] == 'dead': ev += [(off / FPS, 110.0, 0.5), (off / FPS, 98.0, 0.4)]
    Tend = off / FPS; bass(ev, Tend)
    conf = Confetti(n=170, seed=s, cx=540, cy=1000)
    meta = dict(title="Can The Ball Escape? Dodge The Spikes!", description=DESC.format(hook="Every spike leaves a stone. Which attempt finds the gap?"), tags=TAGS + ["can it escape", "spikes", "ball escape", "attempts"])
    wr = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; stones = []; rng = np.random.default_rng(5); fi = 0; burst = None
    def draw_edges(fr):
        for k, (A, B, u, nin, L) in enumerate(E):
            col = hsv(50 + k * 18, 230, 255)
            segs = [(0.0, 1.0)] if k != GK else [(0.0, GAP[0]), (GAP[1], 1.0)]
            for t0, t1 in segs:
                p0 = A + (B - A) * t0; p1 = A + (B - A) * t1
                cv2.line(fr, (int(CX + p0[0]), int(CY + p0[1])), (int(CX + p1[0]), int(CY + p1[1])), col, 7, cv2.LINE_AA)
            if k == GK:
                for t_ in GAP:
                    pt = A + (B - A) * t_; cv2.circle(fr, (int(CX + pt[0]), int(CY + pt[1])), 8, (255, 255, 255), -1, cv2.LINE_AA)
            else:
                pass
            for i in range(NSP):
                c = (i + 0.5) / NSP
                if k == GK and GAP[0] - 0.05 <= c <= GAP[1] + 0.05: continue
                ctr = A + (B - A) * c; l = u * 22; ap = ctr + nin * 44
                pts = np.array([(CX + (ctr - l)[0], CY + (ctr - l)[1]), (CX + (ctr + l)[0], CY + (ctr + l)[1]), (CX + ap[0], CY + ap[1])], np.int32)
                cv2.polylines(fr, [pts], True, col, 3, cv2.LINE_AA)
    for ai, a in enumerate(atts):
        att = ai + 1; n = len(a['frames']); trail = []
        for k in range(n):
            x, y = a['frames'][k]; t = k / FPS; fr = np.zeros((H, W, 3), np.uint8); fr[:] = BGC
            draw_edges(fr)
            for (sx, sy, hue) in stones:
                cv2.circle(fr, (int(CX + sx), int(CY + sy)), 14, hsv(hue, 110, 120), -1, cv2.LINE_AA); cv2.circle(fr, (int(CX + sx), int(CY + sy)), 14, hsv(hue, 120, 255), 2, cv2.LINE_AA)
            if burst is not None:
                bt = (ai - burst[0]) * 0 + (burst[3] + k) / FPS
                if bt < 0.45:
                    for (ang, spd) in burst[2]:
                        bx = burst[1][0] + math.cos(ang) * spd * bt; by = burst[1][1] + math.sin(ang) * spd * bt
                        cv2.circle(fr, (int(CX + bx), int(CY + by)), max(1, int(5 * (1 - bt / 0.45))), (255, 255, 255), -1, cv2.LINE_AA)
            trail.append((x, y)); trail = trail[-12:]
            rad = 14 * min(1.0, 0.25 + t / 0.2)
            for j, (tx, ty) in enumerate(trail): cv2.circle(fr, (int(CX + tx), int(CY + ty)), int(2 + 8 * (j / 12.0)), tuple(int(c * (j / 12.0)) for c in (255, 255, 255)), -1, cv2.LINE_AA)
            cv2.circle(fr, (int(CX + x), int(CY + y)), int(rad), (255, 255, 255), -1, cv2.LINE_AA)
            if ai > 0 and k < 4 and atts[ai - 1]['end'][0] == 'dead': fr = cv2.addWeighted(fr, 0.85, np.full_like(fr, (0, 0, 120)), 0.15, 0)
            fr = bloom(fr)
            for q in range(12):
                lost = q >= 12 - (att - 1)
                col = (60, 60, 90) if lost else (120, 255, 150)
                cv2.rectangle(fr, (210 + q * 55, 330), (210 + q * 55 + 45, 352), col, -1)
            img = text_frame(fr, [("Can It Escape?", 540, 190, 100, (255, 255, 255)), (f"ATTEMPT {att}", 540, 440, 70, (255, 220, 90))])
            first = img if first is None else first; wr.write(img)
        if a['end'][0] == 'dead':
            ex, ey = a['end'][1]; stones.append((ex, ey, int(rng.integers(0, 180))))
            burst = (ai, (ex, ey), [(rng.uniform(0, 6.283), rng.uniform(150, 420)) for _ in range(26)], 0)
    # finale
    nfin = int(1.8 * FPS); x, y = atts[-1]['end'][1]
    for k in range(nfin):
        t = k / FPS; fr = np.zeros((H, W, 3), np.uint8); fr[:] = BGC; draw_edges(fr)
        for (sx, sy, hue) in stones: cv2.circle(fr, (int(CX + sx), int(CY + sy)), 14, hsv(hue, 110, 120), -1, cv2.LINE_AA); cv2.circle(fr, (int(CX + sx), int(CY + sy)), 14, hsv(hue, 120, 255), 2, cv2.LINE_AA)
        fr = flash(fr, t); conf.draw(fr); fr = bloom(fr)
        its = [(f"ESCAPED ON ATTEMPT {succ}!", 540, 250, 68, (90, 255, 160))]
        if t > 0.5: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        img = text_frame(fr, its); wr.write(img)
    for j in range(1, 10): wr.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(Tend + q * 0.05, 330 + q * 60, 0.5) for q in range(8)]
    _tail(wr, ev, meta, name, Tend)


# ---------------- D2: physical chain + nicer design
def chain2(g=3000.0, SPY2=-345.0):
    E = pent_geom()
    def sp_pos(k, i):
        A, B, u, nin, L = E[k]; c = (i + 0.5) / NSP; return A + (B - A) * c + nin * 34
    SP = [sp_pos(2, 3), sp_pos(2, 5), sp_pos(3, 1), sp_pos(2, 1), sp_pos(1, 6), sp_pos(1, 5)]
    start = np.array([0.0, SPY2]); W = []; prev = start
    for j, S in enumerate(SP):
        d = prev - S; d = d / max(np.hypot(*d), 1e-6) if j else np.array([0.0, -1.0]); W.append(S + d * 34); prev = W[-1]
    exitp = np.array([580.0, 60.0])
    def arc(A, B, H):
        ya = min(A[1], B[1]) - H; vy0 = -math.sqrt(2 * g * (A[1] - ya)); t1 = -vy0 / g; t2 = math.sqrt(2 * max(B[1] - ya, 1) / g); T = t1 + t2
        n = max(6, int(round(T * FPS))); T2 = n / FPS; vx = (B[0] - A[0]) / T2; vy0 = (B[1] - A[1]) / T2 - 0.5 * g * T2
        return [(A[0] + vx * (f / FPS), A[1] + vy0 * (f / FPS) + 0.5 * g * (f / FPS) ** 2) for f in range(1, n + 1)]
    atts = []; nst = len(SP)
    for k in range(1, nst + 2):
        tgt0 = W[0] if k > 1 else SP[0]; n0 = max(6, int(round(math.sqrt(2 * (tgt0[1] - SPY2) / g) * FPS)))
        frames = [(tgt0[0] * (f / n0), SPY2 + (tgt0[1] - SPY2) * (f / n0) ** 2) for f in range(1, n0 + 1)]; ev = [len(frames) / FPS]; cur = tgt0
        for j in range(1, k):
            tgt = exitp if (k == nst + 1 and j == nst) else (W[j] if j < k - 1 else SP[j])
            frames += arc(cur, tgt, (140 if j == nst else max(80, min(200, 60 + 0.16 * float(np.hypot(*(tgt - cur))))))); ev.append(len(frames) / FPS); cur = tgt
        if k == nst + 1: atts.append(dict(frames=frames, end=('out', exitp.copy()), ev=ev))
        else: atts.append(dict(frames=frames, end=('dead', np.array(SP[k - 1])), ev=ev))
    return atts, nst + 1


def bgfield():
    yy = np.linspace(0, 1, H)[:, None, None]; xx = np.linspace(-1, 1, W)[None, :, None]
    base = np.array([14, 10, 30]) * (1 - yy) + np.array([6, 8, 22]) * yy
    v = 1 - 0.45 * (xx ** 2 + ((yy - 0.52) * 1.2) ** 2)
    return np.clip(base * v, 0, 255).astype(np.uint8).repeat(W, 1) if False else np.clip(base * v, 0, 255).astype(np.uint8)


def draw_stone(fr, x, y, hue, sc=1.0):
    r = int(26 * sc)
    if r < 2: return
    c = (int(CX + x), int(CY + y)); cv2.circle(fr, (c[0] + 3, c[1] + 4), r, (0, 0, 0), -1, cv2.LINE_AA)
    cv2.circle(fr, c, r, hsv(hue, 90, 130), -1, cv2.LINE_AA); cv2.circle(fr, c, r, hsv(hue, 110, 235), 3, cv2.LINE_AA)
    cv2.ellipse(fr, (c[0] - r // 3, c[1] - r // 3), (max(2, r // 3), max(1, r // 4)), -30, 0, 360, hsv(hue, 40, 255), -1, cv2.LINE_AA)
    cv2.line(fr, (c[0] + r // 4, c[1] - r // 6), (c[0] + r // 2, c[1] + r // 3), hsv(hue, 120, 70), 2, cv2.LINE_AA)


def sim_spike2(name):
    atts, succ = chain2(); E = pent_geom(); tot = sum(len(a['frames']) for a in atts) / FPS; print('attempt', succ, 'T', round(tot, 2), flush=True)
    ev = []; off = 0
    for a in atts:
        ev += [(off / FPS + t, note(2 + (int(t * 9) + off) % 12, 261.63), 0.25) for t in a['ev']]
        off += len(a['frames'])
        if a['end'][0] == 'dead': ev += [(off / FPS, 110.0, 0.55), (off / FPS, 98.0, 0.45)]
    Tend = off / FPS; bass(ev, Tend); conf = Confetti(n=170, seed=3, cx=540, cy=1000)
    meta = dict(title="Can The Ball Escape? Every Spike Leaves A Stone!", description=DESC.format(hook="Every spike turns a ball into a stone. How many tries to escape?"), tags=TAGS + ["can it escape", "spikes", "ball escape", "stones"])
    wr = Writer(f'{gen.OUT}/{name}_s.mp4'); first = None; stones = []; rng = np.random.default_rng(7); bg = bgfield(); burst = None; fi = 0
    def edges(fr):
        for k, (A, B, u, nin, L) in enumerate(E):
            col = hsv(100 + k * 16, 200, 255); segs = [(0.0, 1.0)] if k != GK else [(0.0, GAP[0]), (GAP[1], 1.0)]
            for t0, t1 in segs:
                p0 = A + (B - A) * t0; p1 = A + (B - A) * t1
                cv2.line(fr, (int(CX + p0[0]), int(CY + p0[1])), (int(CX + p1[0]), int(CY + p1[1])), col, 9, cv2.LINE_AA)
            for i in range(NSP):
                c = (i + 0.5) / NSP
                if k == GK and GAP[0] - 0.05 <= c <= GAP[1] + 0.05: continue
                ctr = A + (B - A) * c; l = u * 28; ap = ctr + nin * 58
                pts = np.array([(CX + (ctr - l)[0], CY + (ctr - l)[1]), (CX + (ctr + l)[0], CY + (ctr + l)[1]), (CX + ap[0], CY + ap[1])], np.int32)
                cv2.fillConvexPoly(fr, pts, hsv(170, 200, 190), cv2.LINE_AA); cv2.polylines(fr, [pts], True, (255, 235, 245), 2, cv2.LINE_AA)
        for t_ in GAP:
            pt = E[GK][0] + (E[GK][1] - E[GK][0]) * t_; cv2.circle(fr, (int(CX + pt[0]), int(CY + pt[1])), 10, (255, 255, 255), -1, cv2.LINE_AA)
    nb = len(atts)
    for ai, a in enumerate(atts):
        att = ai + 1; n = len(a['frames']); trail = []
        for k in range(n):
            x, y = a['frames'][k]; t = k / FPS; fr = bg.copy(); edges(fr)
            for (sx, sy, hue, b) in stones: draw_stone(fr, sx, sy, hue, min(1.0, (fi - b) / 6.0 + 0.2))
            if burst is not None:
                bt = (fi - burst[3]) / FPS
                if 0 <= bt < 0.5:
                    for (ang, spd, hh) in burst[2]:
                        bx = burst[1][0] + math.cos(ang) * spd * bt; by = burst[1][1] + math.sin(ang) * spd * bt + 600 * bt * bt
                        cv2.circle(fr, (int(CX + bx), int(CY + by)), max(1, int(7 * (1 - bt / 0.5))), hsv(hh, 160, 255), -1, cv2.LINE_AA)
            trail.append((x, y)); trail = trail[-10:]
            for j, (tx, ty) in enumerate(trail): cv2.circle(fr, (int(CX + tx), int(CY + ty)), int(3 + 11 * (j / 10.0)), hsv(25, 150, int(220 * (j + 1) / 10.0)), -1, cv2.LINE_AA)
            rad = 19 * min(1.0, 0.2 + t / 0.15); cv2.circle(fr, (int(CX + x), int(CY + y)), int(rad), (255, 250, 235), -1, cv2.LINE_AA); cv2.circle(fr, (int(CX + x) - 5, int(CY + y) - 5), max(2, int(rad / 3)), (255, 255, 255), -1, cv2.LINE_AA)
            if burst is not None and 0 <= fi - burst[3] < 4: fr = cv2.addWeighted(fr, 0.8, np.full_like(fr, (0, 0, 160)), 0.2, 0)
            fr = bloom(fr)
            for q in range(nb):
                used = q < att - 1; cur_ = q == att - 1
                col = (70, 70, 110) if used else ((255, 220, 90) if cur_ else (150, 255, 190))
                cv2.circle(fr, (int(540 - (nb - 1) * 36 + q * 72), 400), 17, col, -1 if not used else 3, cv2.LINE_AA)
            img = text_frame(fr, [("Can It Escape?", 540, 190, 110, (255, 255, 255)), (f"ATTEMPT {att}", 540, 480, 76, (255, 220, 90))])
            first = img if first is None else first; wr.write(img); fi += 1
        if a['end'][0] == 'dead':
            ex, ey = a['end'][1]; hue = int(rng.integers(0, 180)); stones.append((ex, ey, hue, fi))
            burst = (ai, (ex, ey), [(rng.uniform(0, 6.283), rng.uniform(150, 480), int(rng.integers(0, 180))) for _ in range(30)], fi)
    for k in range(int(1.8 * FPS)):
        t = k / FPS; fr = bg.copy(); edges(fr)
        for (sx, sy, hue, b) in stones: draw_stone(fr, sx, sy, hue, 1.0)
        fr = flash(fr, t); conf.draw(fr); fr = bloom(fr); its = [(f"ESCAPED ON ATTEMPT {succ}!", 540, 250, 68, (90, 255, 160))]
        if t > 0.5: its.append(("Follow for the next one!", 540, 1690, 50, (255, 220, 120)))
        img = text_frame(fr, its); wr.write(img)
    for j in range(1, 10): wr.write(cv2.addWeighted(img, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(Tend + q * 0.05, 330 + q * 60, 0.5) for q in range(8)]
    _tail(wr, ev, meta, name, Tend)


if __name__ == '__main__':
    k = sys.argv[1]
    if k == 'escape': sim_escape(sys.argv[2])
    elif k == 'reveal': sim_reveal(sys.argv[2], sys.argv[3])
    elif k == 'attempts': sim_attempts(sys.argv[2])
    elif k == 'race': sim_race(sys.argv[2])
    elif k == 'spike': sim_spike(sys.argv[2])
    elif k == 'spike2': sim_spike2(sys.argv[2])
