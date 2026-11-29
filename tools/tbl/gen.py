"""Tiny Bounce Lab video generator: 4 mechanics x several variants -> mp4 (+ json metadata) in /home/claude/sims/out."""
import math, random, subprocess, sys, json, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile

W, H, FPS = 1080, 1920, 30
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
BG = (8, 8, 16)
OUT = os.environ.get('TBL_OUT') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
HANDLE = '@TinyBounceLab'
os.makedirs(OUT, exist_ok=True)
_f = {}


def font(s):
    if s not in _f:
        _f[s] = ImageFont.truetype(FONT, s)
    return _f[s]


def hsv(h, s=200, v=255):
    return tuple(int(x) for x in cv2.cvtColor(np.uint8([[[h % 180, s, v]]]), cv2.COLOR_HSV2RGB)[0, 0])


def ball(img, x, y, r, col):
    cv2.circle(img, (int(x), int(y)), int(r), col, -1, cv2.LINE_AA)
    hl = tuple(min(255, int(c * 0.45 + 140)) for c in col)
    cv2.circle(img, (int(x - r * 0.3), int(y - r * 0.3)), max(1, int(r * 0.32)), hl, -1, cv2.LINE_AA)


def bar(fr, frac, col=(255, 255, 255)):
    frac = max(0.0, min(1.0, frac)); x0, x1, y = 190, 890, 455
    cv2.rectangle(fr, (x0, y - 7), (x1, y + 7), (40, 40, 70), -1, cv2.LINE_AA)
    if frac > 0: cv2.rectangle(fr, (x0, y - 7), (int(x0 + (x1 - x0) * frac), y + 7), col, -1, cv2.LINE_AA)


def polish(fr):
    small = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bl = cv2.GaussianBlur(small, (0, 0), 5)
    bl = cv2.resize(bl, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(fr, 1.0, bl, 0.85, 0)


def text_frame(img, items):
    items = list(items) + [(HANDLE, 540, 1900, 30, (105, 105, 150))]
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    for t, x, y, s, c in items:
        d.text((x, y), t, font=font(s), fill=c, anchor='mm')
    return np.asarray(im)


class Writer:
    def __init__(s, path):
        s.p = subprocess.Popen(
            ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
             '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '25',
             '-pix_fmt', 'yuv420p', '-movflags', '+faststart', path], stdin=subprocess.PIPE)
        s.n = 0

    def write(s, fr):
        s.p.stdin.write(fr.tobytes())
        s.n += 1

    def close(s):
        s.p.stdin.close()
        s.p.wait()


SR = 44100
SCALE = [0, 2, 4, 7, 9]


def note(i, base=261.63):
    return base * 2 ** ((SCALE[i % 5] + 12 * (i // 5)) / 12)


def make_audio(events, dur, path, chord_at=None):
    buf = np.zeros(int((dur + 0.8) * SR), dtype=np.float32)
    L = int(0.45 * SR)
    tt = np.arange(L) / SR
    ev = list(events)
    if chord_at is not None:      # reveal chord
        for k, f in enumerate([261.63, 329.63, 392.0, 523.25]):
            ev.append((chord_at + k * 0.03, f, 0.5))
    for t, f, v in ev:
        i = int(t * SR)
        w = (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 9) + 0.3 * np.sin(2 * np.pi * 2 * f * tt) * np.exp(-tt * 18)) * v
        e = min(len(buf), i + L)
        if e > i:
            buf[i:e] += w[:e - i]
    buf = np.tanh(buf * 1.1)
    wavfile.write(path, SR, (buf * 32000).astype(np.int16))


def finish(w, events, name, meta, chord_at=None):
    w.close()
    dur = w.n / FPS
    make_audio(events, dur, f'{OUT}/{name}.wav', chord_at)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{name}_s.mp4', '-i', f'{OUT}/{name}.wav',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/{name}.mp4'], check=True)
    for x in (f'{OUT}/{name}_s.mp4', f'{OUT}/{name}.wav'):
        os.remove(x)
    json.dump(meta, open(f'{OUT}/{name}.json', 'w'), ensure_ascii=False)
    print(name, 'sec', round(dur, 1), 'MB', round(os.path.getsize(f'{OUT}/{name}.mp4') / 1e6, 2), flush=True)


DESC = ("{hook}\n\nComment your guess before the end!\nA new satisfying simulation every day. Subscribe to Tiny Bounce Lab.\n\n"
        "Made with code: every video is an original physics simulation.\n#shorts #satisfying #physics #simulation")
TAGS = ["shorts", "satisfying", "physics", "simulation", "oddly satisfying", "satisfying video", "ball simulation", "relaxing", "asmr"]


# ---------------------------------------------------------------- grow
def sim_grow(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS)
    w = Writer(f'{OUT}/{name}_s.mp4')
    C = (540, 1010); R = 470.0; r = p['r0']
    pos = np.array([540.0, 700.0]); vel = np.array([p['vx'], 0.0]); g = p['g']
    sub = 10; dt = 1 / (FPS * sub)
    canvas = np.full((H, W, 3), BG, np.uint8); events = []; hits = 0; t = 0.0; done_at = None
    while True:
        canvas = cv2.convertScaleAbs(canvas, alpha=0.80)
        for _ in range(sub):
            vel[1] += g * dt; pos += vel * dt
            d = pos - np.array(C); dist = math.hypot(*d)
            if dist + r >= R:
                n = d / dist; vd = vel @ n
                if vd > 0:
                    vel -= 2 * vd * n
                    if vd > 150 and done_at is None:
                        r *= p['grow']; hits += 1
                        events.append((t, note(min(hits // 2, 17), 196), 0.55))
                    pos = np.array(C) + n * (R - r - 1)
            col = hsv(p['h0'] + int(hits * 6), 190, 255)
            cv2.circle(canvas, (int(pos[0]), int(pos[1])), int(r), col, -1, cv2.LINE_AA)
            t += dt
        if r >= 0.55 * R and done_at is None:
            done_at = t
        fr = canvas.copy()
        cv2.circle(fr, C, int(R) + 9, (90, 90, 150), 10, cv2.LINE_AA)
        ball(fr, pos[0], pos[1], r, hsv(p['h0'] + int(hits * 6), 190, 255))
        bar(fr, (r - p['r0']) / (0.55 * R - p['r0']), hsv(p['h0'] + int(hits * 6), 160, 255))
        fr = polish(fr)
        items = [(p['title'], 540, 300, 76, (255, 255, 255)), (p['sub'], 540, 395, 42, (170, 170, 200)),
                 (f"x{r / p['r0']:.1f}", 540, 1640, 150, hsv(p['h0'] + int(hits * 6), 160, 255)), ("SIZE", 540, 1740, 44, (170, 170, 200))]
        if done_at is not None:
            items.append(("MAX SIZE!", 540, 1010, 110, (255, 255, 255)))
        w.write(text_frame(fr, items))
        if done_at is not None and t - done_at > 1.0: break
        if t > 40: break
    finish(w, events, name, meta, chord_at=done_at)



# ---------------------------------------------------------------- split (every hit adds a ball)
def sim_split(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS)
    w = Writer(f'{OUT}/{name}_s.mp4')
    rng = np.random.default_rng(p['seed'])
    C = np.array([540.0, 1010.0]); R = 470.0; r = p['r']; g = p['g']; maxn = p['maxn']
    pos = np.array([[540.0, 760.0]]); vel = np.array([[p['vx'], 0.0]]); hue = np.array([float(p['h0'])])
    sub = 8; dt = 1 / (FPS * sub)
    canvas = np.full((H, W, 3), BG, np.uint8); events = []; t = 0.0; done_at = None; last_ev = -1.0; k = 0; last_sp = -9.0
    while True:
        canvas = cv2.convertScaleAbs(canvas, alpha=0.78)
        for _ in range(sub):
            vel[:, 1] += g * dt; pos += vel * dt
            d = pos - C; dist = np.hypot(d[:, 0], d[:, 1]) + 1e-9
            out = dist + r >= R
            if out.any():
                n = d / dist[:, None]; vd = (vel * n).sum(1)
                hit = out & (vd > 0)
                for i in np.nonzero(hit)[0]:
                    vel[i] -= 2 * vd[i] * n[i]
                    pos[i] = C + n[i] * (R - r - 1)
                    if vd[i] > 160 and len(pos) < maxn and done_at is None and (len(pos) == 1 and t - last_sp > 0.7 or rng.random() < p.get('p', 0.25)):
                        last_sp = t
                        a = rng.uniform(0, 2 * math.pi); sp = rng.uniform(450, 800)
                        pos = np.vstack([pos, pos[i] - n[i] * 3]); vel = np.vstack([vel, [math.cos(a) * sp, math.sin(a) * sp]])
                        hue = np.append(hue, (len(pos) * 180.0 / maxn * 1.0 + p['h0']) % 180)
                        k += 1
                    if vd[i] > 160 and t - last_ev > 0.06:
                        events.append((t, note(min(len(pos) // 12, 17), 196), 0.45)); last_ev = t
            if len(pos) > 1:
                from scipy.spatial import cKDTree
                pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
                for i, j in pr:
                    dd = pos[j] - pos[i]; di = math.hypot(dd[0], dd[1]) + 1e-9; nn = dd / di
                    ov = 2 * r - di
                    pos[i] -= nn * ov / 2; pos[j] += nn * ov / 2
                    vn = (vel[i] - vel[j]) @ nn
                    if vn > 0:
                        vel[i] -= nn * vn * 0.995; vel[j] += nn * vn * 0.995
            t += dt
        if len(pos) >= maxn and done_at is None:
            done_at = t
        fr = canvas.copy()
        for i in range(len(pos)):
            col = hsv(int(hue[i]), 235, 255)
            cv2.circle(fr, (int(pos[i, 0]), int(pos[i, 1])), int(r), col, -1, cv2.LINE_AA)
        canvas = np.maximum(canvas, fr)
        fr2 = canvas.copy()
        cv2.circle(fr2, (540, 1010), int(R) + 9, hsv(int(t * 40) % 180, 150, 255 if done_at is not None else 200), 10, cv2.LINE_AA)
        bar(fr2, len(pos) / maxn, hsv(int(hue[-1]), 200, 255))
        fr2 = polish(fr2)
        items = [(p['title'], 540, 300, 66, (255, 255, 255)), (p['sub'], 540, 395, 42, (170, 170, 200)),
                 (f"{len(pos)}", 540, 1640, 150, hsv(int(hue[-1]), 200, 255)), ("BALLS" if done_at is None else "BALLS - RAINBOW!", 540, 1750, 44, (200, 200, 230))]
        w.write(text_frame(fr2, items))
        if done_at is not None and t - done_at > 1.2: break
        if t > 40: break
    finish(w, events, name, meta, chord_at=done_at)


# ---------------------------------------------------------------- burst (balls multiply until the circle breaks)
def sim_burst(name, p):
    from scipy.spatial import cKDTree
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS)
    w = Writer(f'{OUT}/{name}_s.mp4')
    rng = np.random.default_rng(p['seed'])
    C = np.array([540.0, 1010.0]); R = 470.0; r = p['r']; g = p['g']; maxn = p['maxn']; n0 = p['n0']
    ang = rng.uniform(0, 2 * math.pi, n0); rad = rng.uniform(0, 250, n0)
    pos = np.stack([540 + rad * np.cos(ang), 900 + rad * np.sin(ang)], 1)
    a2 = rng.uniform(0, 2 * math.pi, n0); vel = np.stack([np.cos(a2), np.sin(a2)], 1) * rng.uniform(300, 600, n0)[:, None]
    hue = (np.arange(n0) * 180.0 / maxn + p['h0']) % 180
    sub = 8; dt = 1 / (FPS * sub)
    canvas = np.full((H, W, 3), BG, np.uint8); events = []; t = 0.0; last_ev = -1.0
    full_at = None; broke_at = None; segs = 18
    while True:
        canvas = cv2.convertScaleAbs(canvas, alpha=0.76)
        for _ in range(sub):
            vel[:, 1] += g * dt; pos += vel * dt
            if broke_at is None:
                d = pos - C; dist = np.hypot(d[:, 0], d[:, 1]) + 1e-9
                out = dist + r >= R
                if out.any():
                    n = d / dist[:, None]; vd = (vel * n).sum(1)
                    for i in np.nonzero(out & (vd > 0))[0]:
                        vel[i] -= 2 * vd[i] * n[i]; pos[i] = C + n[i] * (R - r - 1)
                        if vd[i] > 160 and len(pos) < maxn and full_at is None and rng.random() < p['p']:
                            a = rng.uniform(0, 2 * math.pi); sp = rng.uniform(450, 800)
                            pos = np.vstack([pos, pos[i] - n[i] * 3]); vel = np.vstack([vel, [math.cos(a) * sp, math.sin(a) * sp]])
                            hue = np.append(hue, (len(pos) * 180.0 / maxn + p['h0']) % 180)
                        if vd[i] > 160 and t - last_ev > 0.05:
                            events.append((t, note(min(len(pos) // 10, 17), 196), 0.45)); last_ev = t
            if len(pos) > 1 and broke_at is None:
                pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
                for i, j in pr:
                    dd = pos[j] - pos[i]; di = math.hypot(dd[0], dd[1]) + 1e-9; nn = dd / di
                    ov = 2 * r - di
                    pos[i] -= nn * ov / 2; pos[j] += nn * ov / 2
                    vn = (vel[i] - vel[j]) @ nn
                    if vn > 0:
                        vel[i] -= nn * vn * 0.995; vel[j] += nn * vn * 0.995
            t += dt
        if len(pos) >= maxn and full_at is None:
            full_at = t
        if full_at is not None and broke_at is None and t - full_at > 0.9:
            broke_at = t                                   # the circle breaks: balls get thrown outward
            d = pos - C; dist = np.hypot(d[:, 0], d[:, 1])[:, None] + 1e-9
            vel += d / dist * rng.uniform(900, 1700, (len(pos), 1)) + rng.normal(0, 120, vel.shape)
        fr = canvas.copy()
        for i in range(len(pos)):
            cv2.circle(fr, (int(pos[i, 0]), int(pos[i, 1])), int(r), hsv(int(hue[i]), 235, 255), -1, cv2.LINE_AA)
        canvas = np.maximum(canvas, fr)
        fr2 = canvas.copy()
        if broke_at is None:
            shake = 0 if full_at is None else int(8 * math.sin(t * 90))
            fill = len(pos) / maxn
            cv2.circle(fr2, (540 + shake, 1010), int(R) + 9, hsv(int(t * 40) % 180, 150 if fill < 0.8 else 90, 255), 10 + int(8 * fill), cv2.LINE_AA)
        else:
            k = t - broke_at
            for sg in range(segs):
                a0 = 2 * math.pi * sg / segs; a1 = a0 + 2 * math.pi / segs * 0.8; am = (a0 + a1) / 2
                off = 700 * k + 900 * k * k * (0.6 + (sg % 3) * 0.25)
                cx, cy = 540 + math.cos(am) * off, 1010 + math.sin(am) * off + 500 * k * k
                pts = [(int(cx + (R + 9) * math.cos(a) - math.cos(am) * 0), int(cy + (R + 9) * math.sin(a))) for a in np.linspace(a0, a1, 8)]
                fade = max(0.0, 1 - k / 1.2)
                if fade > 0: cv2.polylines(fr2, [np.array(pts, np.int32)], False, tuple(int(c * fade) for c in hsv(sg * 10, 150, 255)), 12, cv2.LINE_AA)
        fr2 = polish(fr2)
        cnt = len(pos)
        items = [(p['title'], 540, 300, 64, (255, 255, 255)), (p['sub'], 540, 395, 42, (170, 170, 200)),
                 (f"{cnt}", 540, 1640, 150, hsv(int(hue[-1]), 200, 255)), ("BALLS", 540, 1750, 44, (200, 200, 230))]
        if full_at is not None and broke_at is None:
            items.append(("IT CAN'T HOLD MORE...", 540, 1010, 62, (255, 255, 255)))
        if broke_at is not None and t - broke_at < 1.4:
            items.append(("BOOM!", 540, 1010, 170, (255, 255, 255)))
        w.write(text_frame(fr2, items))
        if broke_at is not None and (t - broke_at > 2.6): break
        if t > 40: break
    finish(w, events, name, meta, chord_at=broke_at)

# ---------------------------------------------------------------- escape (teams)
TEAMS = [("RED", 0), ("YELLOW", 28), ("GREEN", 60), ("BLUE", 105), ("PURPLE", 140)]


def sim_escape(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS)
    rnd = random.Random(p['seed']); w = Writer(f'{OUT}/{name}_s.mp4')
    C = np.array([540.0, 1010.0]); R = 470.0; r = p.get('r', 17.0)
    nt = p['teams']; per = p['per']; N = nt * per
    pos = []
    while len(pos) < N:
        a = rnd.uniform(0, 6.283); d = rnd.uniform(0, 0.7 * R)
        pos.append([C[0] + d * math.cos(a), C[1] + d * math.sin(a)])
    pos = np.array(pos)
    ang = np.array([rnd.uniform(0, 6.283) for _ in range(N)])
    vel = np.stack([np.cos(ang), np.sin(ang)], 1) * p['speed']
    team = [i % nt for i in range(N)]
    cols = [hsv(TEAMS[team[i]][1], 210, 255) for i in range(N)]
    alive = list(range(N)); omega = p['omega']; gap = p['gap']; sub = 8; dt = 1 / (FPS * sub)
    canvas = np.full((H, W, 3), BG, np.uint8); events = []; escaped = 0; t = 0.0; last_idx = None; done_at = None
    while True:
        canvas = cv2.convertScaleAbs(canvas, alpha=0.82)
        for _ in range(sub):
            if alive:
                pos[alive] += vel[alive] * dt
                phi = omega * t; gap_t = gap + max(0.0, t - 12) * 0.05
                for i in list(alive):
                    d = pos[i] - C; dist = math.hypot(*d)
                    if dist + r >= R:
                        n = d / dist; vd = vel[i] @ n
                        if vd > 0:
                            th = math.atan2(d[1], d[0]); diff = (th - phi + math.pi) % (2 * math.pi) - math.pi
                            if abs(diff) < gap_t:
                                alive.remove(i); escaped += 1
                                events.append((t, note(min(escaped, 22), 330), 0.5))
                            else:
                                vel[i] -= 2 * vd * n
                                a_ = rnd.uniform(-0.3, 0.3) if vd < 90 else rnd.uniform(-0.12, 0.12)
                                ca, sa = math.cos(a_), math.sin(a_)
                                nv = np.array([vel[i][0] * ca - vel[i][1] * sa, vel[i][0] * sa + vel[i][1] * ca])
                                if nv @ n >= 0: nv = np.array([vel[i][0] * ca + vel[i][1] * sa, -vel[i][0] * sa + vel[i][1] * ca])
                                if nv @ n < 0: vel[i] = nv
                                pos[i] = C + n * (R - r - 1)
                a = np.array(alive)
                if len(a) > 1:
                    P = pos[a]; dx = P[:, None, :] - P[None, :, :]; dd = np.hypot(dx[..., 0], dx[..., 1])
                    iu = np.triu_indices(len(a), 1); m = dd[iu] < 2 * r
                    for ii, jj in zip(iu[0][m], iu[1][m]):
                        i, j = a[ii], a[jj]; dv = pos[i] - pos[j]; dl = math.hypot(*dv) or 1e-6; n = dv / dl
                        ov = 2 * r - dl; pos[i] += n * ov / 2; pos[j] -= n * ov / 2
                        rel = (vel[i] - vel[j]) @ n
                        if rel < 0:
                            vel[i] -= rel * n; vel[j] += rel * n
                sp = np.hypot(vel[alive, 0], vel[alive, 1])
                for k_, i_ in enumerate(alive):
                    if sp[k_] < 1.0:
                        a_ = rnd.uniform(0, 6.283); vel[i_] = [math.cos(a_), math.sin(a_)]; sp[k_] = 1.0
                vel[alive] *= (p['speed'] / np.maximum(np.hypot(vel[alive, 0], vel[alive, 1]), 1e-6))[:, None]
                if len(alive) == 1: last_idx = alive[0]
            t += dt
        if not alive and done_at is None: done_at = t
        fr = canvas.copy()
        phi = omega * t; gap_d = min(gap + max(0.0, t - 12) * 0.05, 3.0)
        cv2.ellipse(fr, (540, 1010), (int(R) + 9, int(R) + 9), 0, math.degrees(phi + gap_d), math.degrees(phi - gap_d + 2 * math.pi), (200, 200, 235), 10, cv2.LINE_AA)
        for i in alive: ball(fr, pos[i][0], pos[i][1], r, cols[i])
        bar(fr, escaped / N)
        fr = polish(fr)
        items = [(p['title'], 540, 300, 70, (255, 255, 255)), (p['sub'], 540, 395, 42, (170, 170, 200))]
        # team counters
        for k in range(nt):
            cnt = sum(1 for i in alive if team[i] == k)
            x = int(540 + (k - (nt - 1) / 2) * (900 / max(nt, 3)))
            items.append((str(cnt), x, 1640, 90, hsv(TEAMS[k][1], 210, 255)))
            items.append((TEAMS[k][0], x, 1725, 30, hsv(TEAMS[k][1], 120, 255)))
        if done_at is not None and last_idx is not None:
            items.append((f"{TEAMS[team[last_idx]][0]} WINS", 540, 1010, 100, hsv(TEAMS[team[last_idx]][1], 210, 255)))
        w.write(text_frame(fr, items))
        if done_at is not None and t - done_at > 1.0: break
        if t > 40: break
    finish(w, events, name, meta, chord_at=done_at)


# ---------------------------------------------------------------- plinko
def sim_plinko(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS)
    rnd = random.Random(p['seed']); w = Writer(f'{OUT}/{name}_s.mp4')
    pegs = []
    step = p['step']
    for rI in range(11):
        y = 520 + rI * 88; off = 0 if rI % 2 == 0 else step // 2; x = 105 + off
        while x <= 975:
            pegs.append((x, y)); x += step
    pegs = np.array(pegs, float); rp, rb = 11.0, 9.0
    LX, RX, YB = 90.0, 990.0, 1480.0
    NB = p['nb']; bw = (RX - LX) / NB; total = p['total']; spawned = 0
    pos = np.zeros((0, 2)); vel = np.zeros((0, 2)); col = []; counts = [0] * NB
    bcols = [hsv(int(i * 150 / NB) + p['h0'], 200, 255) for i in range(NB)]
    g = 1500.0; sub = 8; dt = 1 / (FPS * sub)
    canvas = np.full((H, W, 3), BG, np.uint8); events = []; t = 0.0; frame_i = 0; done_at = None
    per_frame = p['rate']
    while True:
        canvas = cv2.convertScaleAbs(canvas, alpha=0.80)
        for _ in range(per_frame):
            if spawned < total:
                pos = np.vstack([pos, [540 + rnd.uniform(-14, 14), 430]]); vel = np.vstack([vel, [rnd.uniform(-30, 30), 0]])
                col.append(hsv(int(spawned * 0.6) + p['h0'], 160, 255)); spawned += 1
        ph = 0
        for _ in range(sub):
            if len(pos):
                vel[:, 1] += g * dt; pos += vel * dt
                m = pos[:, 0] < LX + rb; pos[m, 0] = LX + rb; vel[m, 0] = abs(vel[m, 0]) * 0.5
                m = pos[:, 0] > RX - rb; pos[m, 0] = RX - rb; vel[m, 0] = -abs(vel[m, 0]) * 0.5
                dx = pos[:, None, :] - pegs[None, :, :]; dd = np.hypot(dx[..., 0], dx[..., 1])
                bi, pj = np.where(dd < rb + rp)
                for b, pp in zip(bi, pj):
                    dl = dd[b, pp] or 1e-6; n = dx[b, pp] / dl; pos[b] += n * (rb + rp - dl)
                    vn = vel[b] @ n
                    if vn < 0:
                        vel[b] -= 1.5 * vn * n; vel[b, 0] += rnd.uniform(-60, 60); ph += 1
                        if ph <= 3 and rnd.random() < 0.5: events.append((t, note(rnd.randint(10, 18), 261.63), 0.05))
                done = np.where(pos[:, 1] >= YB)[0]
                if len(done):
                    keep = np.ones(len(pos), bool)
                    for b in done:
                        idx = int(min(NB - 1, max(0, (pos[b, 0] - LX) // bw))); counts[idx] += 1
                        events.append((t, note(idx * 2, 130.81), 0.35)); keep[b] = False
                    pos = pos[keep]; vel = vel[keep]; col = [c for c, k in zip(col, keep) if k]
            t += dt
        frame_i += 1
        fr = canvas.copy()
        for pp in pegs: cv2.circle(fr, (int(pp[0]), int(pp[1])), int(rp), (120, 120, 170), -1, cv2.LINE_AA)
        for pp, c in zip(pos, col): cv2.circle(fr, (int(pp[0]), int(pp[1])), int(rb), c, -1, cv2.LINE_AA)
        mx = max(counts) or 1; scale = min(2.0 * 300 / total, 250.0 / mx)
        for i in range(NB):
            x0 = int(LX + i * bw); x1 = int(LX + (i + 1) * bw); h = int(counts[i] * scale)
            cv2.rectangle(fr, (x0 + 4, 1735 - h), (x1 - 4, 1735), bcols[i], -1)
            cv2.line(fr, (x0, int(YB) + 10), (x0, 1740), (150, 150, 200), 4, cv2.LINE_AA)
        cv2.line(fr, (int(RX), int(YB) + 10), (int(RX), 1740), (150, 150, 200), 4, cv2.LINE_AA)
        cv2.line(fr, (int(LX), 1740), (int(RX), 1740), (150, 150, 200), 4, cv2.LINE_AA)
        bar(fr, sum(counts) / total)
        fr = polish(fr)
        items = [(p['title'], 540, 250, 72, (255, 255, 255)), (p['sub'], 540, 345, 42, (170, 170, 200))]
        for i in range(NB): items.append((str(counts[i]), int(LX + (i + .5) * bw), 1790, 40 if NB <= 7 else 32, bcols[i]))
        if spawned >= total and len(pos) == 0 and done_at is None: done_at = t
        if done_at is not None:
            wi = int(np.argmax(counts)); items.append((f"BUCKET {wi + 1} WINS", 540, 1840, 52, bcols[wi]))
        w.write(text_frame(fr, items))
        if done_at is not None and t - done_at > 1.0: break
        if t > 40: break
    finish(w, events, name, meta, chord_at=done_at)


# ---------------------------------------------------------------- pendulum wave (top view: each dot swings along its column)
def sim_pendulum(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS)
    w = Writer(f'{OUT}/{name}_s.mp4'); N = p['n']; Tc = p['cycle']; k0 = p['k0']
    f = [(k0 + i) / Tc for i in range(N)]
    xs = [150 + i * (780 / (N - 1)) for i in range(N)]
    cy = 1010; A = 430.0
    total_t = Tc + 0.5; frames = int(total_t * FPS); events = []
    canvas = np.full((H, W, 3), BG, np.uint8)
    for fi in range(frames):
        t = fi / FPS
        canvas = cv2.convertScaleAbs(canvas, alpha=0.55)
        fr_pts = []
        for i in range(N):
            c = math.cos(2 * math.pi * f[i] * t)
            cp = math.cos(2 * math.pi * f[i] * (t - 1 / FPS))
            if fi > 0 and (cp > 0 >= c or cp < 0 <= c): events.append((t, note(i, 196), 0.3))
            y = cy - c * A
            col = hsv(int(p['h0'] + i * 150 / N), 200, 255)
            cv2.circle(canvas, (int(xs[i]), int(y)), 20, tuple(int(c * 0.6) for c in col), -1, cv2.LINE_AA)
            fr_pts.append((xs[i], y, col))
        fr = canvas.copy()
        for i in range(N): cv2.line(fr, (int(xs[i]), cy - 450), (int(xs[i]), cy + 450), (30, 30, 52), 2, cv2.LINE_AA)
        cv2.line(fr, (100, cy), (980, cy), (45, 45, 75), 2, cv2.LINE_AA)
        for x, y, col in fr_pts: ball(fr, x, y, 20, col)
        bar(fr, t / Tc)
        fr = polish(fr)
        items = [(p['title'], 540, 250, 76, (255, 255, 255)), (p['sub'], 540, 345, 42, (170, 170, 200))]
        if t > Tc - 0.4: items.append(("ALIGNED", 540, 1640, 110, (255, 255, 255)))
        w.write(text_frame(fr, items))
    finish(w, events, name, meta, chord_at=Tc - 0.2)


MECH = {'burst': sim_burst, 'split': sim_split, 'grow': sim_grow, 'escape': sim_escape, 'plinko': sim_plinko, 'pendulum': sim_pendulum}

if __name__ == '__main__':
    pass
