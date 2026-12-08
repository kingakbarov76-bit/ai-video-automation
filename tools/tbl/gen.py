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


FX = {'on': False, 'n': 0}


def bloom(img):
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    loc = cv2.GaussianBlur(small, (0, 0), 18)
    br = np.clip((small.astype(np.int16) - loc.astype(np.int16)) * 2, 0, 255).astype(np.uint8)
    bl = cv2.resize(cv2.GaussianBlur(br, (0, 0), 7), (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(img, 1.0, bl, 0.75, 0)


def _shake(fr, amp):
    if amp < 0.5: return fr
    M = np.float32([[1, 0, random.uniform(-amp, amp)], [0, 1, random.uniform(-amp, amp)]])
    return cv2.warpAffine(fr, M, (W, H), borderMode=cv2.BORDER_REFLECT)


class Confetti:
    def __init__(s, n=150, seed=1, cx=540, cy=1000):
        r = random.Random(seed); s.p = []
        for _ in range(n):
            a = r.uniform(0, 6.283); v = r.uniform(250, 1000)
            s.p.append([cx, cy, math.cos(a) * v, math.sin(a) * v - 500, r.randint(0, 179), r.uniform(0, 6.28), r.uniform(-9, 9)])

    def draw(s, fr):
        for q in s.p:
            q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[3] += 1300 / FPS; q[2] *= 0.992; q[5] += q[6] / FPS
            if q[1] > H + 30: continue
            c, sn = math.cos(q[5]), math.sin(q[5]); pts = np.array([(q[0] + c * 12 - sn * 6, q[1] + sn * 12 + c * 6), (q[0] - c * 12 - sn * 6, q[1] - sn * 12 + c * 6), (q[0] - c * 12 + sn * 6, q[1] - sn * 12 - c * 6), (q[0] + c * 12 + sn * 6, q[1] + sn * 12 - c * 6)], np.int32)
            cv2.fillConvexPoly(fr, pts, hsv(q[4], 200, 255), cv2.LINE_AA)


def text_frame(img, items):
    items = list(items) + [(HANDLE, 540, 1900, 30, (105, 105, 150))]
    if FX['on']:
        img = bloom(img); n = FX['n']; FX['n'] += 1
        if n < 16:
            e = 1 - (1 - n / 16.0) ** 3; items = [(t, x, (y - 90 * (1 - e)) if y < 330 else ((y + 70 * (1 - e)) if y > 1500 else y), sz, c) for (t, x, y, sz, c) in items]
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


PIANO = False
ODE = [4,4,5,7,7,5,4,2,0,0,2,4,4,2,2, 4,4,5,7,7,5,4,2,0,0,2,4,2,0,0, 2,2,4,0,2,4,5,4,0,2,4,5,4,2,0,2,-5]


def _piano(f, v):
    L = int(1.6 * SR); tt = np.arange(L) / SR; w = np.zeros(L)
    for h, (a, dk) in enumerate([(1, 2.2), (.55, 3.2), (.35, 4.5), (.22, 6.0), (.12, 8.0), (.07, 10.0)], 1):
        w += a * np.sin(2 * np.pi * f * h * (1 + 0.0004 * h * h) * tt) * np.exp(-tt * dk)
    w *= np.minimum(1.0, tt / 0.004)
    return (w * v).astype(np.float32)


AUDIO_OVERRIDE = None


def make_audio_hits(times, dur, path, burst_t=None):
    rng = np.random.default_rng(5); n = int((dur + 0.6) * SR); buf = np.zeros(n, np.float32); L = int(0.22 * SR); tt = np.arange(L) / SR
    rate = np.histogram(times, bins=np.arange(0, dur + 2, 1.0))[0]
    for ti in times:
        i = int(ti * SR); dens = rate[min(len(rate) - 1, int(ti))]; amp = 0.8 / math.sqrt(1.0 + dens / 6.0)
        f = 150.0 * 2 ** ((SCALE[rng.integers(0, 5)] + 12 * rng.integers(0, 2)) / 12.0)
        body = np.sin(2 * np.pi * (f * (1 + 2.2 * np.exp(-tt * 70))) * tt) * np.exp(-tt * 38)
        click = rng.standard_normal(L) * np.exp(-tt * 900) * 0.8
        w = ((body + click) * amp).astype(np.float32); e = min(n, i + L)
        if e > i: buf[i:e] += w[:e - i]
    if burst_t is not None:
        i = int(burst_t * SR); m = n - i; tb = np.arange(m) / SR; buf[i:] += (rng.standard_normal(m) * np.minimum(1.0, tb / 0.25) * np.exp(-tb * 0.7) * 0.5).astype(np.float32)
    buf = np.tanh(buf * 1.2); wavfile.write(path, SR, (buf * 30000).astype(np.int16))


def make_audio(events, dur, path, chord_at=None):
    if AUDIO_OVERRIDE is not None: return AUDIO_OVERRIDE(events, dur, path)
    if PIANO: return make_audio_piano(events, dur, path, chord_at)
    return make_audio_sine(events, dur, path, chord_at)


def make_audio_piano(events, dur, path, chord_at=None):
    from scipy.signal import fftconvolve
    buf = np.zeros(int((dur + 1.2) * SR), dtype=np.float32)
    ev = list(events)
    if chord_at is not None:
        for k, f in enumerate([261.63, 329.63, 392.0, 523.25]): ev.append((chord_at + k * 0.04, f, 0.5))
    for t, f, v in ev:
        i = int(t * SR); w = _piano(f, v) if f >= 150 else None
        if w is None:
            L = int(0.5 * SR); tt = np.arange(L) / SR; w = (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 12) * v).astype(np.float32)
        e = min(len(buf), i + len(w))
        if e > i: buf[i:e] += w[:e - i]
    rng = np.random.default_rng(1); n = int(0.7 * SR); ir = (rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 6)).astype(np.float32)
    wet = fftconvolve(buf, ir)[:len(buf)]; wet /= (np.abs(wet).max() + 1e-6) / (np.abs(buf).max() + 1e-6)
    out = np.tanh((buf * 0.9 + wet * 0.35) * 1.1)
    wavfile.write(path, SR, (out * 32000).astype(np.int16))


def make_audio_sine(events, dur, path, chord_at=None):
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



def make_bg(c1, c2, pat=None):
    """vivid gradient background (RGB) with optional pattern: rays / dots / grid / stripes"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.clip(np.hypot(xx - 540, yy - 960) / 1250.0, 0, 1)[..., None]
    bg = np.array(c1, np.float32) * (1 - d) + np.array(c2, np.float32) * d
    if pat == 'rays': m = (np.sin(np.arctan2(yy - 960, xx - 540) * 12) > 0)
    elif pat == 'dots': m = (((xx % 90) - 45) ** 2 + ((yy % 90) - 45) ** 2) < 14 ** 2
    elif pat == 'grid': m = ((xx % 120) < 4) | ((yy % 120) < 4)
    elif pat == 'stripes': m = (((xx + yy) % 160) < 60)
    else: m = None
    if m is not None: bg = bg * (1 + 0.16 * m[..., None])
    return np.clip(bg, 0, 255).astype(np.uint8)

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


# ---------------------------------------------------------------- face (Pip escapes the spike ring)
def _face_att(seed, omega, gap_deg, spikes, R=440.0, r=54.0, g=1100.0):
    """one attempt (headless) -> (frames[(x,y,phi)], hit_frames[(f)], end)"""
    rnd = random.Random(seed); sub = 8; dt = 1 / (FPS * sub); gap = math.radians(gap_deg) / 2
    arcs = [(math.radians(a), math.radians(b)) for a, b in spikes]
    C = np.array([540.0, 1010.0]); phi = rnd.uniform(0, 6.28)
    pos = np.array([540.0 + rnd.uniform(-60, 60), 800.0]); a0 = rnd.uniform(0, 6.283)
    vel = np.array([math.cos(a0), math.sin(a0)]) * rnd.uniform(380, 560)
    frames = []; evs = []; end = None; f = 0
    while f < FPS * 9 and not end:
        for _ in range(sub):
            vel[1] += g * dt; pos += vel * dt; phi += omega * dt
            d = pos - C; dist = math.hypot(*d)
            if dist + r * 0.6 >= R:
                th = math.atan2(d[1], d[0]); rel = (th - phi) % (2 * math.pi)
                if dist - r * 0.4 > R + 5: end = 'escape'; break
                if min(rel, 2 * math.pi - rel) < gap: continue
                if dist + r >= R:
                    if any(a <= rel <= b for a, b in arcs): end = 'dead'; break
                    n = d / dist; vd = vel @ n
                    if vd > 0:
                        vel -= 2 * vd * n; vel += np.array([-n[1], n[0]]) * omega * R * 0.15
                        pos = C + n * (R - r - 1); evs.append(f)
            sp = math.hypot(*vel)
            if sp < 380: vel *= 380 / max(sp, 1e-6)
        frames.append((pos[0], pos[1], phi)); f += 1
    return frames, evs, end


def _face_sim(seed, want, omega, gap_deg, spikes):
    dead, esc, s = [], None, seed
    while esc is None or len(dead) < want - 1:
        fr, ev, end = _face_att(s, omega, gap_deg, spikes); s += 1
        if end == 'dead' and 50 <= len(fr) <= 100 and len(dead) < want - 1: dead.append((fr, ev, end))
        elif end == 'escape' and 100 <= len(fr) <= 170 and esc is None: esc = (fr, ev, end)
        if s - seed > 20000: return None
    return dead + [esc]


def sim_face(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["can he escape", "spike ring", "ball escape"])
    want = p['attempts']; omega = p['omega']; gap_deg = p['gap']; spikes = p['spikes']
    atts = None; seed = p['seed']
    while atts is None:
        atts = _face_sim(seed, want, omega, gap_deg, spikes)
        if atts is None: seed += 1
    print('seed', seed, [len(a[0]) for a in atts], flush=True)
    R = 440.0; r = 54.0; C = (540, 1010)
    w = Writer(f'{OUT}/{name}_s.mp4'); events = []; tf = 0
    canvas = np.full((H, W, 3), BG, np.uint8); parts = []; rnd = random.Random(7)
    gap = math.radians(gap_deg) / 2

    def draw_ring(fr, phi, t, flash=0):
        # safe wall arcs: neon cycling; spikes: red triangles
        for k in range(0, 360, 3):
            a = math.radians(k); rel = (a) % (2 * math.pi)
            if min(rel, 2 * math.pi - rel) < gap: continue
            if any(x <= rel <= y for x, y in [(math.radians(s), math.radians(e)) for s, e in spikes]): continue
            th = a + phi; col = hsv(k / 2 + t * 40 + p.get('h0', 0), 220, 255)
            cv2.ellipse(fr, C, (int(R) + 8, int(R) + 8), 0, math.degrees(th) - 2.2, math.degrees(th) + 2.2, col, 14, cv2.LINE_AA)
        for s, e in [(math.radians(x), math.radians(y)) for x, y in spikes]:
            n = int((e - s) / math.radians(5)) + 1
            for j in range(n):
                a = s + (e - s) * (j + 0.5) / n + phi; wdt = (e - s) / n / 2
                tip = (C[0] + (R - 62) * math.cos(a), C[1] + (R - 62) * math.sin(a))
                b1 = (C[0] + (R + 8) * math.cos(a - wdt), C[1] + (R + 8) * math.sin(a - wdt))
                b2 = (C[0] + (R + 8) * math.cos(a + wdt), C[1] + (R + 8) * math.sin(a + wdt))
                cv2.fillConvexPoly(fr, np.array([tip, b1, b2], np.int32), (255, 60 + 40 * flash, 70), cv2.LINE_AA)
        for sgn in (-1, 1):  # gap end caps
            a = phi + sgn * gap; cv2.circle(fr, (int(C[0] + (R + 8) * math.cos(a)), int(C[1] + (R + 8) * math.sin(a))), 13, (80, 255, 150), -1, cv2.LINE_AA)

    def face(fr, x, y, mood, vel_dir, hue):
        col = hsv(hue, 160, 255); ball(fr, x, y, r, col)
        ex = 0.38 * r
        for s in (-1, 1):
            cx, cy = int(x + s * ex), int(y - 0.12 * r)
            if mood == 'dead':
                cv2.line(fr, (cx - 7, cy - 7), (cx + 7, cy + 7), (30, 30, 40), 3, cv2.LINE_AA); cv2.line(fr, (cx - 7, cy + 7), (cx + 7, cy - 7), (30, 30, 40), 3, cv2.LINE_AA)
            else:
                er = int(r * (0.30 if mood == 'scared' else 0.25)); cv2.circle(fr, (cx, cy), er, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.circle(fr, (int(cx + vel_dir[0] * er * 0.45), int(cy + vel_dir[1] * er * 0.45)), max(3, er // 2), (20, 20, 30), -1, cv2.LINE_AA)
        my = int(y + 0.42 * r)
        if mood == 'scared': cv2.ellipse(fr, (int(x), my), (int(r * 0.17), int(r * 0.22)), 0, 0, 360, (40, 20, 30), -1, cv2.LINE_AA)
        elif mood == 'dead': cv2.ellipse(fr, (int(x), my + 6), (int(r * 0.3), int(r * 0.18)), 0, 180, 360, (40, 20, 30), 3, cv2.LINE_AA)
        elif mood == 'win': cv2.ellipse(fr, (int(x), my - 6), (int(r * 0.4), int(r * 0.3)), 0, 0, 180, (40, 20, 30), -1, cv2.LINE_AA)
        else: cv2.ellipse(fr, (int(x), my - 4), (int(r * 0.28), int(r * 0.16)), 0, 0, 180, (40, 20, 30), 3, cv2.LINE_AA)

    keep = {}; mel = [0]; sparks = []
    look_bg = make_bg(*p['look']) if p.get('look') else None

    def emit(fr_i, items, fr, zoom=1.0, fix=(540, 1010), shake=0, dup=1):
        nonlocal tf
        if zoom != 1.0:
            M = np.float32([[zoom, 0, fix[0] - zoom * fix[0]], [0, zoom, fix[1] - zoom * fix[1]]]); fr = cv2.warpAffine(fr, M, (W, H), borderValue=BG)
        if shake:
            M = np.float32([[1, 0, rnd.uniform(-shake, shake)], [0, 1, rnd.uniform(-shake, shake)]]); fr = cv2.warpAffine(fr, M, (W, H), borderValue=BG)
        fr = polish(fr)
        if look_bg is not None:
            fr = np.where((fr.max(axis=2) < 30)[..., None], look_bg, fr)
        img = text_frame(fr, items)
        if 'first' not in keep: keep['first'] = img
        keep['last'] = img
        for _ in range(dup):
            w.write(img)
        tf += dup - 1

    if p.get('teaser'):   # cold open: 0.5 s flash of the happy ending, then the real attempt starts
        hue0 = (p.get('hues') or [95])[0]
        for j in range(14):
            fr = canvas.copy(); draw_ring(fr, 0.4 + omega * j / FPS, j / FPS)
            face(fr, 540, 1010, 'scared', (0, 1), hue0)
            rr = random.Random(3)
            for _ in range(70):
                cv2.circle(fr, (int(rr.uniform(80, 1000)), int(rr.uniform(500, 1500))), 8, hsv(rr.randint(0, 179), 220, 255), -1, cv2.LINE_AA)
            items = [(p['title'], 540, 250, int(min(84, 1000 / (0.68 * len(p['title'])))), (255, 255, 255)), ("WILL HE SURVIVE?", 540, 345, 56, (255, 220, 120)),
                     ("1 TRY. 3 LIVES.", 540, 1620, 90, (255, 90, 100)), ("Stay to the end!", 540, 1715, 46, (255, 255, 255))]
            emit(tf, items, fr, shake=10 if j < 8 else 0); tf += 1
    fails = 0
    for k, (frames, evs, end) in enumerate(atts):
        hue = (p.get('hues') or [95, 20, 150, 60, 120])[k % 5]; hit_f = set(evs); bn = 0; last = (k == len(atts) - 1); nfr = len(frames)
        subs = [p['sub'], 'come on...', 'one more try', 'THIS TIME?'][min(k, 3)]
        # intro card for attempt (0.4 s)
        for i, (x, y, phi) in enumerate(frames):
            t = tf / FPS; canvas = cv2.convertScaleAbs(canvas, alpha=0.80); fr = canvas.copy()
            d = np.array([x - C[0], y - C[1]]); dist = math.hypot(*d); th = math.atan2(d[1], d[0]); rel = (th - phi) % (2 * math.pi)
            near_spike = min(min(abs(rel - (s + e) / 2 * 1.0) for s, e in [(math.radians(a), math.radians(b)) for a, b in spikes]), 9) < math.radians(40) and dist > R - 160
            if i in hit_f:
                bn += 1
                if not p.get('melody'):
                    events.append((t, note(min(bn * 2, 14), 330), 0.55))
                events.append((t, 90.0, 0.35))
                sparks.extend([[x, y, rnd.uniform(-420, 420), rnd.uniform(-420, 420), 1.0] for _ in range(14)])
            if last and i >= nfr - 70 and i % 4 == 0: events.append((t, 330 + (i - (nfr - 70)) * 14, 0.2))
            zf = 1.0; dup = 1
            if False:
                zf = 1 + 0.7 * ((i - (nfr - 45)) / 45) ** 1.5
                if i >= nfr - 36: dup = 2
            vd = (frames[min(i + 1, len(frames) - 1)][0] - x, frames[min(i + 1, len(frames) - 1)][1] - y); vl = math.hypot(*vd) or 1
            draw_ring(fr, phi, t)
            if end == 'escape' and dist > R: mood = 'win'
            else: mood = 'scared' if near_spike else 'smile'
            face(fr, x, y, mood, (vd[0] / vl, vd[1] / vl), hue)
            for q_ in sparks:
                q_[0] += q_[2] / FPS; q_[1] += q_[3] / FPS; q_[4] -= 0.045
                if q_[4] > 0: cv2.circle(fr, (int(q_[0]), int(q_[1])), 3, (255, 255, 255), -1, cv2.LINE_AA)
            sparks[:] = [q_ for q_ in sparks if q_[4] > 0]
            cv2.circle(canvas, (int(x), int(y)), 5, hsv(hue, 150, 255), -1, cv2.LINE_AA)
            items = [(p['title'], 540, 250, int(min(84, 1000 / (0.68 * len(p['title'])))), (255, 255, 255)), (subs, 540, 345, 46, (255, 220, 120) if k else (170, 170, 200)),
                     (f"ATTEMPT {k + 1}", 540, 1620, 96, hsv(hue, 190, 255)), (f"fails: {fails}", 540, 1715, 44, (255, 110, 120))]
            if k >= 1 and i > 12: items.append((p.get("ask", "Will he make it? Comment YES or NO"), 540, 1815, 42, (255, 255, 255)))
            emit(tf, items, fr, zoom=zf, fix=(x, y), dup=dup); tf += 1
        if end == 'dead':
            x, y, phi = frames[-1]; fails += 1; events += [(tf / FPS, 70.0, 1.2), (tf / FPS, 140.0, 0.9), (tf / FPS + 0.05, 110.0, 0.6)]
            parts = [[x, y, rnd.uniform(-700, 700), rnd.uniform(-900, 200), rnd.randint(0, 179)] for _ in range(40)]
            for j in range(24):  # 0.8 s: pop + sad face
                t = tf / FPS; canvas = cv2.convertScaleAbs(canvas, alpha=0.80); fr = canvas.copy(); phi2 = phi + omega * (j + 1) / FPS
                draw_ring(fr, phi2, t, flash=1 if j % 4 < 2 else 0)
                for q in parts:
                    q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[3] += 1400 / FPS
                    cv2.circle(fr, (int(q[0]), int(q[1])), 7, hsv(q[4], 200, 255), -1, cv2.LINE_AA)
                if j < 8: face(fr, x, y, 'dead', (0, 0), hue)
                items = [(p['title'], 540, 250, int(min(84, 1000 / (0.68 * len(p['title'])))), (255, 255, 255)), (p['sub'], 540, 345, 40, (170, 170, 200)),
                         ("OUCH!", 540, 1010, 120, (255, 90, 100)), (f"ATTEMPT {k + 1}", 540, 1620, 96, hsv(hue, 190, 255)), (f"fails: {fails}", 540, 1715, 44, (255, 110, 120))]
                emit(tf, items, fr, shake=26 * (1 - j / 14) if j < 14 else 0); tf += 1; phi = phi2 if False else phi
            canvas[:] = BG
        else:
            events += [(tf / FPS + q_ * 0.04, 400 + q_ * 70, 0.5) for q_ in range(10)]
            x, y, phi = frames[-1]
            parts = [[540.0, 1010.0, math.cos(a_) * sp_, math.sin(a_) * sp_ - 300, rnd.randint(0, 179)] for a_, sp_ in [(rnd.uniform(0, 6.283), rnd.uniform(300, 900)) for _ in range(110)]]
            for j in range(60):  # 2 s celebration
                t = tf / FPS; canvas = cv2.convertScaleAbs(canvas, alpha=0.78); fr = canvas.copy(); phi2 = phi + omega * (j + 1) / FPS
                draw_ring(fr, phi2, t)
                for q in parts:
                    q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[3] += 1200 / FPS
                    cv2.circle(fr, (int(q[0]), int(q[1])), 8, hsv(q[4] + j * 3, 220, 255), -1, cv2.LINE_AA)
                yy = min(1010 + j * 0, y) if False else min(y + (j * 11), 1500)
                face(fr, x, yy, 'win', (0, 1), hue)
                items = [(p['title'], 540, 250, int(min(84, 1000 / (0.68 * len(p['title'])))), (255, 255, 255)), ("ESCAPED!", 540, 1010 if j < 4 else 760, 130, (90, 255, 160)),
                         (f"after {k + 1} attempts", 540, 1620, 64, (255, 255, 255)), ("Pip tries again tomorrow. Follow!", 540, 1715, 44, (255, 220, 120))]
                emit(tf, items, fr); tf += 1
    for j in range(1, 10):   # loop: fade back into the first frame
        a_ = j / 10.0; w.write(cv2.addWeighted(keep['last'], 1 - a_, keep['first'], a_, 0)); tf += 1
    if p.get('melody'):      # steady rhythm: the whole tune is heard, so people can recognise it
        for k_ in range(max(0, (tf - 80) // 11)):
            events.append((k_ * 11 / FPS, 261.63 * 2 ** (ODE[k_ % len(ODE)] / 12), 0.75))
    global PIANO
    PIANO = bool(p.get('melody'))
    try: finish(w, events, name, meta, chord_at=(tf - 70) / FPS)
    finally: PIANO = False


# ---------------------------------------------------------------- squeeze (shrinking box, pastel)
def sim_squeeze(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["shrinking box", "last ball standing"])
    rng = np.random.default_rng(p['seed']); n = p['n']; w = Writer(f'{OUT}/{name}_s.mp4')
    radii = np.linspace(16, 60, n); rng.shuffle(radii)
    pos = rng.uniform(-150, 150, (n, 2)); ang = rng.uniform(0, 6.283, n); vel = np.stack([np.cos(ang), np.sin(ang)], 1) * 520
    mass = radii ** 2; alive = np.ones(n, bool); hue = (np.arange(n) * 180 / n + p['h0']) % 180
    cols = [tuple(int(c) for c in cv2.cvtColor(np.uint8([[[hh, 120, 255]]]), cv2.COLOR_HSV2RGB)[0, 0]) for hh in hue]
    BGL = (252, 244, 232); h0 = 440.0; k = p['k']; sub = 6; dt = 1 / (FPS * sub); t = 0.0
    events = []; crushed = 0; win_at = None; parts = []; rnd = random.Random(5); C = (540, 1000)
    while True:
        for _ in range(sub):
            h = h0 * math.exp(-k * t) if win_at is None else hwin
            idx = np.where(alive)[0]
            pos[idx] += vel[idx] * dt
            for i in idx:
                lim = h - radii[i]
                for ax in (0, 1):
                    if pos[i, ax] > lim: pos[i, ax] = lim; vel[i, ax] = -abs(vel[i, ax])
                    if pos[i, ax] < -lim: pos[i, ax] = -lim; vel[i, ax] = abs(vel[i, ax])
            for a_ in range(len(idx)):
                for b_ in range(a_ + 1, len(idx)):
                    i, j = idx[a_], idx[b_]; dv = pos[i] - pos[j]; dl = math.hypot(*dv) or 1e-6; m = radii[i] + radii[j]
                    if dl < m:
                        nn = dv / dl; ov = m - dl; wi = mass[j] / (mass[i] + mass[j]); pos[i] += nn * ov * wi; pos[j] -= nn * ov * (1 - wi)
                        rel = (vel[i] - vel[j]) @ nn
                        if rel < 0:
                            imp = 2 * rel / (mass[i] + mass[j]); vel[i] -= imp * mass[j] * nn; vel[j] += imp * mass[i] * nn
            for i in idx:
                lim = h - radii[i]; pos[i] = np.clip(pos[i], -lim, lim) if lim > 0 else 0 * pos[i]
                sp = math.hypot(*vel[i]); vel[i] *= 520 / max(sp, 1e-6)
                if win_at is None and h < radii[i] * 1.12 and alive.sum() > 1:
                    alive[i] = False; crushed += 1; zz = min((440.0 / h) ** 0.65, 6.0); events.append((t, note(max(0, 12 - crushed), 262), 0.6))
                    parts += [[C[0] + pos[i, 0] * zz, C[1] + pos[i, 1] * zz, rnd.uniform(-500, 500), rnd.uniform(-700, 100), cols[i]] for _ in range(26)]
            t += dt
            if alive.sum() == 1 and win_at is None: win_at = t; hwin = max(h, radii[alive][0] * 1.6)
        h = h0 * math.exp(-k * t) if win_at is None else hwin
        fr = np.full((H, W, 3), BGL, np.uint8); z = min((440.0 / h) ** 0.65, 6.0); hz = h * z
        cv2.rectangle(fr, (int(C[0] - hz - 14), int(C[1] - hz - 14)), (int(C[0] + hz + 14), int(C[1] + hz + 14)), (70, 60, 110), -1)
        cv2.rectangle(fr, (int(C[0] - hz), int(C[1] - hz)), (int(C[0] + hz), int(C[1] + hz)), (255, 255, 255), -1)
        for i in np.where(alive)[0]:
            x, y, r_ = int(C[0] + pos[i, 0] * z), int(C[1] + pos[i, 1] * z), int(radii[i] * z)
            cv2.circle(fr, (x, y), r_, (70, 60, 110), -1, cv2.LINE_AA); cv2.circle(fr, (x, y), r_ - 4, cols[i], -1, cv2.LINE_AA)
            cv2.circle(fr, (x - r_ // 3, y - r_ // 3), max(2, r_ // 5), (255, 255, 255), -1, cv2.LINE_AA)
            if win_at is not None:
                cv2.fillConvexPoly(fr, np.array([(x - r_ * .7, y - r_ - 4), (x - r_ * .8, y - r_ - 34), (x - r_ * .3, y - r_ - 18), (x, y - r_ - 40), (x + r_ * .3, y - r_ - 18), (x + r_ * .8, y - r_ - 34), (x + r_ * .7, y - r_ - 4)], np.int32), (255, 200, 40), cv2.LINE_AA)
        for q in parts:
            q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[3] += 1500 / FPS; cv2.circle(fr, (int(q[0]), int(q[1])), 7, q[4], -1, cv2.LINE_AA)
        left = int(alive.sum()); dk = (70, 60, 110)
        items = [(p['title'], 540, 230, 66, dk), (p['sub'], 540, 330, 40, (140, 120, 170)), (f"{left} LEFT", 540, 1620, 100, (235, 90, 120) if left > 1 else (60, 190, 120))]
        if win_at is not None: items.append(("THE TINIEST WINS!", 540, 1730, 62, (60, 190, 120)))
        w.write(text_frame(fr, items))
        if win_at is not None and t - win_at > 2.2: break
        if t > 40: break
    finish(w, events, name, meta, chord_at=win_at)


# ---------------------------------------------------------------- lava (rising lava, vertical shaft)
def sim_lava(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["rising lava", "last ball standing"])
    rng = np.random.default_rng(p['seed']); n = p['n']; r = 30.0; w = Writer(f'{OUT}/{name}_s.mp4')
    X0, X1, Y0, Y1 = 170, 910, 430, 1600
    pegs = [(X0 + 70 + c * 150 + (75 if rw % 2 else 0), Y0 + 150 + rw * 150) for rw in range(7) for c in range(5 if rw % 2 == 0 else 4)]
    pos = np.stack([rng.uniform(X0 + 60, X1 - 60, n), rng.uniform(Y0 + 20, Y0 + 120, n)], 1)
    vel = rng.uniform(-300, 300, (n, 2)); alive = np.ones(n, bool); hue = (np.arange(n) * 180 / n + p['h0']) % 180
    cols = [tuple(int(c) for c in cv2.cvtColor(np.uint8([[[hh, 190, 255]]]), cv2.COLOR_HSV2RGB)[0, 0]) for hh in hue]
    sub = 6; dt = 1 / (FPS * sub); t = 0.0; lava = float(Y1); events = []; win_at = None; parts = []; rnd = random.Random(3); dead = 0; g = 420.0
    while True:
        for _ in range(sub):
            if win_at is None: lava -= (24 + 3.0 * t) * dt
            for i in np.where(alive)[0]:
                vel[i, 1] += g * dt; pos[i] += vel[i] * dt
                if pos[i, 0] < X0 + r: pos[i, 0] = X0 + r; vel[i, 0] = abs(vel[i, 0])
                if pos[i, 0] > X1 - r: pos[i, 0] = X1 - r; vel[i, 0] = -abs(vel[i, 0])
                if pos[i, 1] < Y0 + r: pos[i, 1] = Y0 + r; vel[i, 1] = abs(vel[i, 1])
                for px, py in pegs:
                    dv = pos[i] - (px, py); dl = math.hypot(*dv)
                    if dl < r + 14:
                        nn = dv / max(dl, 1e-6); pos[i] = np.array([px, py]) + nn * (r + 14); vd = vel[i] @ nn
                        if vd < 0: vel[i] -= 1.9 * vd * nn; events.append((t, note(int(abs(px + py)) % 10, 330), 0.18))
                if vel[i, 1] > 0 and pos[i, 1] + r > Y1 - 10 and pos[i, 1] + r < lava - 30 + 1e9: pass
                if pos[i, 1] + r > Y1: pos[i, 1] = Y1 - r; vel[i, 1] = -abs(vel[i, 1]) * 1.0 - 300
                sp = math.hypot(*vel[i])
                if sp > 900: vel[i] *= 900 / sp
                if sp < 380: vel[i] *= 380 / max(sp, 1e-6)
                if sp < 90: vel[i, 0] += rnd.uniform(-260, 260)
                if win_at is None and pos[i, 1] + r * 0.4 > lava and alive.sum() > 1:
                    alive[i] = False; dead += 1; events.append((t, 120 + 20 * (dead % 4), 0.7))
                    parts += [[pos[i, 0], lava, rnd.uniform(-300, 300), rnd.uniform(-900, -200), (255, 150, 30)] for _ in range(22)]
            a = np.where(alive)[0]
            for x_ in range(len(a)):
                for y_ in range(x_ + 1, len(a)):
                    i, j = a[x_], a[y_]; dv = pos[i] - pos[j]; dl = math.hypot(*dv) or 1e-6
                    if dl < 2 * r:
                        nn = dv / dl; ov = 2 * r - dl; pos[i] += nn * ov / 2; pos[j] -= nn * ov / 2; rel = (vel[i] - vel[j]) @ nn
                        if rel < 0: vel[i] -= rel * nn; vel[j] += rel * nn
            t += dt
            if alive.sum() == 1 and win_at is None: win_at = t
        fr = np.full((H, W, 3), (14, 8, 12), np.uint8)
        cv2.rectangle(fr, (X0 - 12, Y0 - 12), (X1 + 12, Y1 + 12), (90, 40, 40), -1); cv2.rectangle(fr, (X0, Y0), (X1, Y1), (26, 14, 22), -1)
        for px, py in pegs: cv2.circle(fr, (px, py), 14, (150, 130, 200), -1, cv2.LINE_AA)
        for i in np.where(alive)[0]:
            ball(fr, pos[i, 0], pos[i, 1], r, cols[i])
            if win_at is not None:
                x, y = int(pos[i, 0]), int(pos[i, 1])
                cv2.fillConvexPoly(fr, np.array([(x - 20, y - r - 2), (x - 24, y - r - 30), (x - 8, y - r - 16), (x, y - r - 36), (x + 8, y - r - 16), (x + 24, y - r - 30), (x + 20, y - r - 2)], np.int32), (255, 200, 40), cv2.LINE_AA)
        ly = int(min(lava, Y1 + 2)); xs = np.arange(X0, X1 + 1, 6)
        wave = ly + 9 * np.sin(xs / 38.0 + t * 5) + 5 * np.sin(xs / 17.0 - t * 7)
        poly = np.array([(x_, y_) for x_, y_ in zip(xs, wave)] + [(X1, Y1), (X0, Y1)], np.int32)
        cv2.fillPoly(fr, [poly], (255, 90, 20), cv2.LINE_AA)
        cv2.fillPoly(fr, [np.array([(x_, y_ + 26) for x_, y_ in zip(xs, wave)] + [(X1, Y1), (X0, Y1)], np.int32)], (200, 40, 10), cv2.LINE_AA)
        cv2.polylines(fr, [np.array([(x_, y_) for x_, y_ in zip(xs, wave)], np.int32)], False, (255, 230, 110), 5, cv2.LINE_AA)
        for q in parts:
            q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[3] += 1500 / FPS; cv2.circle(fr, (int(q[0]), int(q[1])), 6, q[4], -1, cv2.LINE_AA)
        left = int(alive.sum())
        fr = polish(fr)
        items = [(p['title'], 540, 230, 70, (255, 235, 210)), (p['sub'], 540, 330, 40, (255, 160, 110)), (f"{left} ALIVE", 540, 1700, 96, (255, 120, 60) if left > 1 else (120, 255, 160))]
        if win_at is not None: items.append(("LAST BALL STANDING!", 540, 1790, 56, (120, 255, 160)))
        w.write(text_frame(fr, items))
        if win_at is not None and t - win_at > 2.2: break
        if t > 45: break
    finish(w, events, name, meta, chord_at=win_at)


MECH = {'squeeze': sim_squeeze, 'lava': sim_lava, 'face': sim_face, 'burst': sim_burst, 'split': sim_split, 'grow': sim_grow, 'escape': sim_escape, 'plinko': sim_plinko, 'pendulum': sim_pendulum}

if __name__ == '__main__':
    pass


# ---------------------------------------------------------------- evolve (merge chain of 3D emoji -> FINAL FORM)
_spr = {}


def _sprite(name, px):
    key = (name, px)
    if key not in _spr:
        base = _spr.get(name)
        if base is None:
            base = cv2.cvtColor(cv2.imread(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'emoji', name + '.png'), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA)
            _spr[name] = base
        _spr[key] = cv2.resize(base, (px, px), interpolation=cv2.INTER_AREA)
    return _spr[key]


def _paste(fr, sp, x, y):
    h, w = sp.shape[:2]; x0, y0 = int(x - w / 2), int(y - h / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xb <= xa or yb <= ya: return
    s = sp[ya - y0:yb - y0, xa - x0:xb - x0]; a = s[..., 3:4].astype(np.float32) / 255.0
    fr[ya:yb, xa:xb] = (s[..., :3] * a + fr[ya:yb, xa:xb] * (1 - a)).astype(np.uint8)


EVO_C = (540, 1060); EVO_R = 400.0; EVO_GAP = 0.14


def _evo_radii(L): return [27.0 * 1.31 ** l for l in range(L)]


def _evo_sim(seed, L, interval, tmax=34.0):
    rnd = random.Random(seed); rad = _evo_radii(L); cx, cy = EVO_C; top_y = cy - EVO_R * math.cos(EVO_GAP)
    items = []; nid = 0; frames = []; merges = []; t = 0.0; nxt = 0.3; sub = 4; dt = 1.0 / (FPS * sub); g = 1900.0; won = None; seen = {0}
    fi = 0
    while fi < int(tmax * FPS):
        if won is None and t >= nxt:
            lv = 1 if rnd.random() < 0.12 else 0; seen.add(lv)
            items.append([540 + rnd.uniform(-22, 22), 400.0, rnd.uniform(-50, 50), 160.0, lv, nid]); nid += 1; nxt = t + interval
        for _ in range(sub):
            for it in items:
                it[3] += g * dt; it[0] += it[2] * dt; it[1] += it[3] * dt
                r = rad[it[4]]
                if it[1] < top_y + r * 0.3:
                    lim = 46 - r
                    if it[0] < 540 - lim: it[0] = 540 - lim; it[2] *= -0.3
                    elif it[0] > 540 + lim: it[0] = 540 + lim; it[2] *= -0.3
                else:
                    dx, dy = it[0] - cx, it[1] - cy; d = math.hypot(dx, dy)
                    if d > EVO_R - r and not (it[1] < top_y + r and abs(dx) < 50):
                        nx, ny = dx / d, dy / d; it[0] = cx + nx * (EVO_R - r); it[1] = cy + ny * (EVO_R - r)
                        vn = it[2] * nx + it[3] * ny
                        if vn > 0: it[2] -= 1.25 * vn * nx; it[3] -= 1.25 * vn * ny
                        it[2] *= 0.995
            n = len(items); dead = set(); new = []
            for a in range(n):
                if a in dead: continue
                A = items[a]
                for b in range(a + 1, n):
                    if b in dead: continue
                    B = items[b]; ra, rb = rad[A[4]], rad[B[4]]; dx, dy = B[0] - A[0], B[1] - A[1]; d2 = dx * dx + dy * dy
                    if d2 >= (ra + rb + 1.5) ** 2: continue
                    d = math.sqrt(d2) or 0.01
                    if A[4] == B[4] and A[4] < L - 1:
                        ma, mb = ra * ra, rb * rb; mx, my = (A[0] * ma + B[0] * mb) / (ma + mb), (A[1] * ma + B[1] * mb) / (ma + mb)
                        nl = A[4] + 1; seen.add(nl); new.append([mx, my, (A[2] + B[2]) / 2, (A[3] + B[3]) / 2, nl, nid]); nid += 1
                        merges.append((fi, mx, my, nl)); dead.add(a); dead.add(b)
                        if nl == L - 1 and won is None: won = fi
                        break
                    if d < ra + rb:
                        nx, ny = dx / d, dy / d; ov = ra + rb - d; ma, mb = ra * ra, rb * rb; s = ma + mb
                        A[0] -= nx * ov * mb / s; A[1] -= ny * ov * mb / s; B[0] += nx * ov * ma / s; B[1] += ny * ov * ma / s
                        vr = (B[2] - A[2]) * nx + (B[3] - A[3]) * ny
                        if vr < 0:
                            j = -(1.15) * vr / (1 / ma + 1 / mb)
                            A[2] -= j * nx / ma; A[3] -= j * ny / ma; B[2] += j * nx / mb; B[3] += j * ny / mb
            if dead: items = [it for i_, it in enumerate(items) if i_ not in dead] + new
        t += 1.0 / FPS
        frames.append(([(it[0], it[1], it[4]) for it in items], sorted(seen)))
        fi += 1
        if won is not None and fi - won > int(2.6 * FPS): break
    return (frames, merges, won) if won is not None else None


def sim_evolve(name, p):
    chain = p['chain']; L = len(chain); rad = _evo_radii(L)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + p.get('tags', []) + ["evolution", "merge game", "final form"])
    seed = p['seed']; res = None
    while True:
        res = _evo_sim(seed, L, p.get('interval', 0.2))
        if res and p.get('min_s', 16) * FPS <= res[2] <= p.get('max_s', 27) * FPS: break
        seed += 1
    frames, merges, won = res; print('seed', seed, 'win at', round(won / FPS, 1), 's', flush=True)
    bg = make_bg(*p['look']); cx, cy = EVO_C; w = Writer(f'{OUT}/{name}_s.mp4'); events = []; pulses = []; parts = []; rnd = random.Random(3)
    by_f = {}
    for m in merges: by_f.setdefault(m[0], []).append(m)
    hue0 = p.get('h0', 0); conf = None
    for fi, (items, seen) in enumerate(frames):
        fr = bg.copy()
        # ring with top opening + funnel
        for k in range(0, 360, 4):
            a = math.radians(k) - math.pi / 2
            if abs(((a + math.pi / 2 + math.pi) % (2 * math.pi)) - math.pi) < EVO_GAP: continue
            cv2.ellipse(fr, (cx, cy), (int(EVO_R + 8), int(EVO_R + 8)), 0, k - 90 - 2.4, k - 90 + 2.4, hsv(k / 2 + hue0 + fi * 0.8, 200, 255), 14, cv2.LINE_AA)
        ty = int(cy - EVO_R * math.cos(EVO_GAP))
        for sx in (-50, 50):
            cv2.line(fr, (540 + sx, 330), (540 + sx, ty), (245, 245, 250), 7, cv2.LINE_AA)
        for (x, y, lv) in items:
            r = rad[lv]
            ov = fr.copy(); cv2.circle(ov, (int(x), int(y)), int(r + 3), (255, 255, 255), -1, cv2.LINE_AA); fr = cv2.addWeighted(ov, 0.16, fr, 0.84, 0)
            cv2.circle(fr, (int(x), int(y)), int(r + 3), (255, 255, 255), 2, cv2.LINE_AA)
            _paste(fr, _sprite(chain[lv], int(r * 2 * 1.02)), x, y)
        for (f0, mx, my, nl) in by_f.get(fi, []):
            pulses.append([fi, mx, my, rad[nl]]); events.append((fi / FPS, note(nl * 2, 261.63), 0.55 + 0.05 * nl))
            parts += [[mx, my, rnd.uniform(-380, 380), rnd.uniform(-380, 380), 1.0] for _ in range(10)]
        for pu in pulses:
            k = fi - pu[0]
            if k < 14: cv2.circle(fr, (int(pu[1]), int(pu[2])), int(pu[3] * (1.1 + 0.9 * k / 14)), (255, 225, 90), max(1, 7 - k // 2), cv2.LINE_AA)
        for q in parts:
            q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[3] += 900 / FPS; q[4] -= 0.05
            if q[4] > 0: cv2.circle(fr, (int(q[0]), int(q[1])), 5, (255, 235, 140), -1, cv2.LINE_AA)
        parts = [q for q in parts if q[4] > 0]
        # progress row
        n = L; x0 = 540 - (n - 1) * 62
        for i in range(n):
            xx = x0 + i * 124; yy = 1640
            cv2.circle(fr, (xx, yy), 44, (255, 215, 90) if i == n - 1 else (255, 255, 255), 3, cv2.LINE_AA)
            if i in seen: _paste(fr, _sprite(chain[i], 70), xx, yy)
            else:
                im = Image.fromarray(fr); ImageDraw.Draw(im).text((xx, yy), '?', font=font(44), fill=(255, 255, 255), anchor='mm'); fr = np.asarray(im).copy()
            if i < n - 1: cv2.putText(fr, '>', (xx + 52, yy + 10), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
        done = fi >= won
        if done and conf is None: conf = Confetti(seed=8, cy=1100)
        if conf: conf.draw(fr)
        items_t = [(p['q'], 540, 150, int(min(54, 1000 / (0.64 * len(p['q'])))), (255, 255, 255)), (p['sub'], 540, 235, 36, (255, 235, 150))]
        items_t.append(("FINAL FORM!" if done else p['ask'], 540, 1760, 84 if done else 40, (255, 225, 90) if done else (255, 255, 255)))
        if done and p.get('next'): items_t.append((p['next'], 540, 1845, 34, (255, 255, 255)))
        w.write(text_frame(fr, items_t))
    # events: soft tick for each drop is omitted; add arpeggio at win
    PIANO_ON = True
    global PIANO
    PIANO = PIANO_ON
    try: finish(w, events, name, meta, chord_at=won / FPS)
    finally: PIANO = False


MECH['evolve'] = sim_evolve


# ---------------------------------------------------------------- domino spiral (top view, no balls)
def sim_domino(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["dominoes", "domino chain reaction", "domino spiral", "asmr"])
    cx, cy = 540, 1000; pts = []; th = 0.0; r0, r1, sp = 40.0, 440.0, p.get('space', 34.0); b = p.get('pitch', 56.0) / (2 * math.pi)
    r = r1; th = 0.0
    # walk inward along an Archimedean spiral at constant arc spacing
    a0 = 0.0
    while r > r0:
        pts.append((cx + r * math.cos(a0), cy + r * math.sin(a0), a0)); ds = sp
        dth = ds / max(r, 1.0); a0 += dth; r -= b * dth
    n = len(pts); delay = p.get('delay', 0.055); fall = 0.22; L = 62.0; Wd = 40.0
    bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); events = []; conf = None
    total = int((1.2 + n * delay + fall + 2.2) * FPS)
    shadow = np.zeros((H, W), np.uint8)
    for fi in range(total):
        t = fi / FPS; fr = bg.copy(); sh = fr.copy()
        order = []
        for i, (x, y, a) in enumerate(pts):
            tf0 = 1.2 + i * delay; k = (t - tf0) / fall
            ang = 0.0 if k <= 0 else min(1.0, k)
            tang = a + math.pi / 2 + (math.pi if True else 0)   # direction of travel (inwards along spiral)
            dx, dy = math.cos(tang), math.sin(tang)
            if not (-1 < 0): pass
            length = 12 + (L - 12) * math.sin(ang * math.pi / 2)
            nx, ny = -dy, dx
            hue = (i * 180.0 / n * p.get('cyc', 2.0) + p.get('h0', 0)) % 180
            col = hsv(hue, 190, 255 if ang < 0.05 else 255)
            if ang >= 1.0: col = hsv(hue, 120, 200)
            pts4 = np.array([(x + nx * Wd / 2, y + ny * Wd / 2), (x - nx * Wd / 2, y - ny * Wd / 2), (x - nx * Wd / 2 + dx * length, y - ny * Wd / 2 + dy * length), (x + nx * Wd / 2 + dx * length, y + ny * Wd / 2 + dy * length)], np.int32)
            cv2.fillConvexPoly(sh, pts4 + np.array([6, 9], np.int32), (10, 10, 20), cv2.LINE_AA)
            order.append((pts4, col, ang))
        fr = cv2.addWeighted(sh, 0.55, fr, 0.45, 0)
        for pts4, col, ang in order:
            cv2.fillConvexPoly(fr, pts4, col, cv2.LINE_AA); cv2.polylines(fr, [pts4], True, (255, 255, 255), 2, cv2.LINE_AA)
        fallen = sum(1 for i in range(n) if t > 1.2 + i * delay + fall)
        if fallen >= n and conf is None: conf = Confetti(seed=7)
        if conf: conf.draw(fr)
        items = [(p['q'], 540, 190, int(min(60, 1000 / (0.64 * len(p['q'])))), (255, 255, 255)), (p['sub'], 540, 280, 38, (255, 235, 150)), (f"{int(100 * fallen / n)}%", 540, 1640, 100, (255, 255, 255)),
                 (p['ask'] if fallen < n else "ALL DOWN!", 540, 1760, 42 if fallen < n else 84, (255, 255, 255) if fallen < n else (255, 225, 90))]
        if fallen >= n and p.get('next'): items.append((p['next'], 540, 1845, 34, (255, 255, 255)))
        w.write(text_frame(fr, items))
    for i in range(n):
        events.append((1.2 + i * delay, note(int(i * 0.5) % 25, 220.0) , 0.35))
    global PIANO
    PIANO = True
    try: finish(w, events, name, meta, chord_at=1.2 + n * delay)
    finally: PIANO = False


MECH['domino'] = sim_domino


# ---------------------------------------------------------------- concentric rings (balls fall through rotating gaps)
def _rings_sim(seed, nb, nr, tmax=34.0):
    rnd = random.Random(seed); C = (540, 1000); R0 = 110.0; dR = 58.0; rb = 19.0; gap = math.radians(rnd.choice([52, 58, 64]))
    radii = [R0 + dR * k for k in range(nr)]; om = [(1 if k % 2 == 0 else -1) * rnd.uniform(0.7, 1.7) for k in range(nr)]; ph = [rnd.uniform(0, 6.28) for _ in range(nr)]
    balls = []
    for i in range(nb):
        a = rnd.uniform(0, 6.28); balls.append([C[0] + 30 * math.cos(a), C[1] + 30 * math.sin(a), rnd.uniform(-80, 80), rnd.uniform(-80, 80), 0, i, False])  # x,y,vx,vy,ring,id,out
    frames = []; sub = 6; dt = 1.0 / (FPS * sub); t = 0.0; winner = None; g = 1500.0; events = []
    for fi in range(int(tmax * FPS)):
        for _ in range(sub):
            for k in range(nr): ph[k] += om[k] * dt
            for b in balls:
                if b[6]: continue
                b[3] += g * dt; b[0] += b[2] * dt; b[1] += b[3] * dt
                k = b[4]; rr = radii[k]; dx, dy = b[0] - C[0], b[1] - C[1]; d = math.hypot(dx, dy) or 0.01
                ang = (math.atan2(dy, dx) - ph[k]) % (2 * math.pi); inside_gap = min(ang, 2 * math.pi - ang) < gap / 2 + rb / rr * 0.5
                if d > rr - rb and not inside_gap:
                    nx, ny = dx / d, dy / d; b[0] = C[0] + nx * (rr - rb); b[1] = C[1] + ny * (rr - rb); vn = b[2] * nx + b[3] * ny
                    if vn > 0:
                        b[2] -= 1.7 * vn * nx; b[3] -= 1.7 * vn * ny
                    b[2] += -ny * om[k] * rr * 0.02; b[3] += nx * om[k] * rr * 0.02
                elif d > rr + rb * 0.2 and inside_gap:
                    b[4] = k + 1; events.append((fi, b[5], k + 1))
                    if b[4] >= nr:
                        b[6] = True
                        if winner is None: winner = (fi, b[5])
                if b[4] < nr and b[4] > 0:   # keep above the inner ring wall
                    kk = b[4] - 1; rin = radii[kk]
                    if d < rin + rb * 0.9 and not ((math.atan2(dy, dx) - ph[kk]) % (2 * math.pi) < gap / 2 or (math.atan2(dy, dx) - ph[kk]) % (2 * math.pi) > 2 * math.pi - gap / 2):
                        nx, ny = dx / d, dy / d; b[0] = C[0] + nx * (rin + rb * 0.9); b[1] = C[1] + ny * (rin + rb * 0.9); vn = b[2] * nx + b[3] * ny
                        if vn < 0: b[2] -= 1.5 * vn * nx; b[3] -= 1.5 * vn * ny
            # ball-ball
            for a in range(nb):
                for c in range(a + 1, nb):
                    A, B = balls[a], balls[c]
                    if A[6] or B[6]: continue
                    dx, dy = B[0] - A[0], B[1] - A[1]; d = math.hypot(dx, dy)
                    if 0 < d < 2 * rb:
                        nx, ny = dx / d, dy / d; ov = (2 * rb - d) / 2; A[0] -= nx * ov; A[1] -= ny * ov; B[0] += nx * ov; B[1] += ny * ov
                        vr = (B[2] - A[2]) * nx + (B[3] - A[3]) * ny
                        if vr < 0: A[2] += vr * nx; A[3] += vr * ny; B[2] -= vr * nx; B[3] -= vr * ny
        t += 1.0 / FPS
        frames.append(([(b[0], b[1], b[4], b[6]) for b in balls], list(ph)))
        if winner is not None and fi - winner[0] > int(2.6 * FPS): break
    return (frames, events, winner, radii, gap) if winner else None


def sim_rings(name, p):
    nb, nr = p['balls'], p['rings']; seed = p['seed']
    while True:
        res = _rings_sim(seed, nb, nr)
        if res and p.get('min_s', 14) * FPS <= res[2][0] <= p.get('max_s', 26) * FPS: break
        seed += 1
    frames, events_, winner, radii, gap = res; print('seed', seed, 'win', round(winner[0] / FPS, 1), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["rings escape", "ball race", "which color wins"])
    bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; C = (540, 1000); cols = [hsv(h, 200, 255) for h in p['hues']]; conf = None
    by_f = {}
    for (f, i, k) in events_: by_f.setdefault(f, []).append((i, k))
    for fi, (bs, ph) in enumerate(frames):
        fr = bg.copy()
        for k, rr in enumerate(radii):
            for a in range(0, 360, 3):
                th = math.radians(a)
                rel = (th) % (2 * math.pi)
                if min(rel, 2 * math.pi - rel) < gap / 2: continue
                cv2.ellipse(fr, C, (int(rr), int(rr)), 0, a + math.degrees(ph[k]) - 2, a + math.degrees(ph[k]) + 2, hsv(k * 14 + p.get('h0', 0) + a / 6, 120, 255), 14, cv2.LINE_AA)
        for (x, y, k, out) in bs:
            pass
        for i, (x, y, k, out) in enumerate(bs):
            ov = fr.copy(); cv2.circle(ov, (int(x), int(y)), 32, cols[i], -1, cv2.LINE_AA); fr = cv2.addWeighted(ov, 0.35, fr, 0.65, 0)
            cv2.circle(fr, (int(x), int(y)), 19, cols[i], -1, cv2.LINE_AA); cv2.circle(fr, (int(x - 6), int(y - 6)), 6, (255, 255, 255), -1, cv2.LINE_AA)
        for (i, k) in by_f.get(fi, []): ev.append((fi / FPS, note(k * 2 + i, 261.63), 0.5))
        done = fi >= winner[0]
        rows = [(f"{sum(1 for b in bs if b[2] > 0 and not b[3])}", 0)]
        if done and conf is None: conf = Confetti(seed=6)
        if conf: conf.draw(fr)
        txt = f"{p['names'][winner[1]]} WINS!" if done else p['ask']
        items = [(p['q'], 540, 190, int(min(60, 1000 / (0.64 * len(p['q'])))), (255, 255, 255)), (p['sub'], 540, 280, 38, (255, 235, 150)), (txt, 540, 1700, 42 if not done else 90, hsv(p['hues'][winner[1]], 160, 255) if done else (255, 255, 255))]
        for i in range(nb):
            items.append((f"{p['names'][i]} {min(bs[i][2], nr)}/{nr}", 190 + 350 * i if nb == 3 else 540, 1580, 28, cols[i]))
        if done and p.get('next'): items.append((p['next'], 540, 1845, 34, (255, 255, 255)))
        w.write(text_frame(fr, items))
    global PIANO
    PIANO = True
    try: finish(w, ev, name, meta, chord_at=winner[0] / FPS)
    finally: PIANO = False


MECH['rings'] = sim_rings


# ---------------------------------------------------------------- shared helpers for the newer mechanics
def _tail(w, ev, meta, name, chord_at):
    global PIANO
    PIANO = True
    try: finish(w, ev, name, meta, chord_at=chord_at)
    finally: PIANO = False


def _title_items(p, extra=()):
    return [(p['q'], 540, 170, int(min(60, 1000 / (0.64 * len(p['q'])))), (255, 255, 255)), (p['sub'], 540, 262, 38, p.get('subcol', (255, 235, 150)))] + list(extra)


# ---------------------------------------------------------------- polygon: every hit adds a side until it is a circle
def sim_poly(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["bouncing ball", "polygon", "shape", "circle"])
    C = (540, 1010); R = 430.0; rb = 22.0; N = 3; N_MAX = p.get('nmax', 36); rnd = random.Random(p['seed'])
    a = rnd.uniform(0, 6.28); sp = p.get('speed', 850.0); pos = [C[0] + 10.0, C[1] + 10.0]; vel = [sp * math.cos(a), sp * math.sin(a)]
    phi = 0.0; om = p.get('omega', 0.35); bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; trail = []; hits = 0
    fi = 0; won = None; sub = 6; dt = 1.0 / (FPS * sub); flash = 0; conf = None; sparks = []
    while True:
        for _ in range(sub):
            phi += om * dt; pos[0] += vel[0] * dt; pos[1] += vel[1] * dt
            ap = R * math.cos(math.pi / N)
            for k in range(N):
                ang = phi + (2 * k + 1) * math.pi / N; nx, ny = math.cos(ang), math.sin(ang)
                d = (pos[0] - C[0]) * nx + (pos[1] - C[1]) * ny
                if d > ap - rb:
                    pos[0] -= nx * (d - (ap - rb)); pos[1] -= ny * (d - (ap - rb)); vn = vel[0] * nx + vel[1] * ny
                    if vn > 0:
                        vel[0] -= 2 * vn * nx; vel[1] -= 2 * vn * ny; s_ = math.hypot(*vel); vel[0] *= (sp * 1.0) / s_; vel[1] *= (sp * 1.0) / s_
                    hits += 1; ev.append((fi / FPS, note(hits % 15 + 2, 196.0), 0.55)); flash = 8; sparks += [[pos[0], pos[1], random.uniform(-500, 500), random.uniform(-500, 500), 1.0] for _ in range(12)]
                    if N < N_MAX: N += 1
                    elif won is None: won = fi
                    break
        trail.append((pos[0], pos[1])); trail = trail[-26:]
        fr = bg.copy()
        hue = (p.get('h0', 0) + N * 5) % 180; col = hsv(hue, 170, 255)
        pts = np.array([(C[0] + R * math.cos(phi + 2 * math.pi * k / N), C[1] + R * math.sin(phi + 2 * math.pi * k / N)) for k in range(N)], np.int32)
        ov = fr.copy(); cv2.fillPoly(ov, [pts], hsv(hue, 200, 120)); fr = cv2.addWeighted(ov, 0.22, fr, 0.78, 0)
        cv2.polylines(fr, [pts], True, col, 16 + (6 if flash > 0 else 0), cv2.LINE_AA); cv2.polylines(fr, [pts], True, (255, 255, 255), 4, cv2.LINE_AA)
        for i, (tx, ty) in enumerate(trail):
            cv2.circle(fr, (int(tx), int(ty)), int(rb * (0.25 + 0.7 * i / len(trail))), hsv(hue + i * 2, 160, 255), -1, cv2.LINE_AA)
        cv2.circle(fr, (int(pos[0]), int(pos[1])), int(rb), (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(fr, (int(pos[0]), int(pos[1])), int(rb), col, 4, cv2.LINE_AA)
        for q in sparks:
            q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[4] -= 0.07
            if q[4] > 0: cv2.circle(fr, (int(q[0]), int(q[1])), 5, (255, 255, 255), -1, cv2.LINE_AA)
        sparks = [q for q in sparks if q[4] > 0]
        if flash > 0: fr = _shake(fr, 8 * flash / 8)
        flash = max(0, flash - 1); done = won is not None
        if done and conf is None: conf = Confetti(seed=3)
        if conf: conf.draw(fr)
        items = _title_items(p, [(f"{N} SIDES", 540, 1620, 110, (255, 255, 255)), ("IT'S A CIRCLE!" if done else p['ask'], 540, 1745, 84 if done else 40, (255, 225, 90) if done else (255, 255, 255))])
        if done and p.get('next'): items.append((p['next'], 540, 1845, 34, (255, 255, 255)))
        w.write(text_frame(fr, items)); fi += 1
        if done and fi - won > int(2.4 * FPS): break
        if fi > 40 * FPS: break
    _tail(w, ev, meta, name, (won or fi) / FPS)


MECH['poly'] = sim_poly


# ---------------------------------------------------------------- paint: colored balls conquer the screen
def sim_paint(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["paint", "color war", "which color wins", "territory"])
    nb = len(p['hues']); cell = 24; X0, Y0, X1, Y1 = 40, 360, 1040, 1560; gw, gh = (X1 - X0) // cell, (Y1 - Y0) // cell
    own = -np.ones((gh, gw), np.int8); rnd = random.Random(p['seed']); rb = 34
    pos = [[rnd.uniform(X0 + 100, X1 - 100), rnd.uniform(Y0 + 100, Y1 - 100)] for _ in range(nb)]; sp = p.get('speed', 700.0)
    vel = []
    for _ in range(nb):
        a = rnd.uniform(0, 6.28); vel.append([sp * math.cos(a), sp * math.sin(a)])
    cols = [hsv(h, p.get('sat', 170), 255) for h in p['hues']]; bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []
    sub = 4; dt = 1.0 / (FPS * sub); fi = 0; dur = p.get('dur', 20.0); winner = None; layer = np.zeros((H, W, 3), np.uint8); conf = None
    pal = np.array(cols, np.uint8)
    while True:
        for _ in range(sub):
            for i in range(nb):
                P, V = pos[i], vel[i]; P[0] += V[0] * dt; P[1] += V[1] * dt
                if P[0] < X0 + rb: P[0] = X0 + rb; V[0] = abs(V[0]); ev.append((fi / FPS, note(i * 3 + (fi // 3) % 5, 261.63), 0.18))
                if P[0] > X1 - rb: P[0] = X1 - rb; V[0] = -abs(V[0]); ev.append((fi / FPS, note(i * 3 + (fi // 3) % 5, 261.63), 0.18))
                if P[1] < Y0 + rb: P[1] = Y0 + rb; V[1] = abs(V[1]); ev.append((fi / FPS, note(i * 3 + (fi // 3) % 5, 261.63), 0.18))
                if P[1] > Y1 - rb: P[1] = Y1 - rb; V[1] = -abs(V[1]); ev.append((fi / FPS, note(i * 3 + (fi // 3) % 5, 261.63), 0.18))
                gx0, gx1 = int((P[0] - rb - X0) // cell), int((P[0] + rb - X0) // cell); gy0, gy1 = int((P[1] - rb - Y0) // cell), int((P[1] + rb - Y0) // cell)
                own[max(0, gy0):min(gh, gy1 + 1), max(0, gx0):min(gw, gx1 + 1)] = i
        painted = own >= 0
        base = bg.copy(); grid = np.zeros((gh, gw, 3), np.uint8)
        for i in range(nb): grid[own == i] = pal[i]
        big = cv2.resize(grid, (gw * cell, gh * cell), interpolation=cv2.INTER_NEAREST); m = cv2.resize(painted.astype(np.uint8), (gw * cell, gh * cell), interpolation=cv2.INTER_NEAREST)[..., None]
        reg = base[Y0:Y0 + gh * cell, X0:X0 + gw * cell]; reg[:] = np.where(m > 0, big, (reg * 0.55 + 22).astype(np.uint8))
        fr = base
        cv2.rectangle(fr, (X0 - 6, Y0 - 6), (X0 + gw * cell + 6, Y0 + gh * cell + 6), (255, 255, 255), 6, cv2.LINE_AA)
        for i in range(nb):
            x, y = int(pos[i][0]), int(pos[i][1]); cv2.circle(fr, (x, y), rb + 5, (20, 20, 30), -1, cv2.LINE_AA); cv2.circle(fr, (x, y), rb, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(fr, (x, y), rb - 8, cols[i], -1, cv2.LINE_AA)
        cnt = [int((own == i).sum()) for i in range(nb)]; tot = gw * gh
        t = fi / FPS; done = t >= dur
        if done and winner is None: winner = int(np.argmax(cnt))
        bx = 80; bw = 920
        for i in range(nb):
            ww = int(bw * cnt[i] / tot); cv2.rectangle(fr, (bx, 1620), (bx + ww, 1670), cols[i], -1); bx += ww
        cv2.rectangle(fr, (80, 1620), (1000, 1670), (255, 255, 255), 3, cv2.LINE_AA)
        lead = int(np.argmax(cnt)); pct = int(100 * cnt[lead] / tot)
        if done and conf is None: conf = Confetti(seed=4)
        if conf: conf.draw(fr)
        txt = f"{p['names'][winner]} WINS!" if done else p['ask']
        items = _title_items(p, [(f"{p['names'][lead]} {pct}%", 540, 1730, 60, cols[lead]), (txt, 540, 1805, 46 if not done else 70, (255, 255, 255) if not done else cols[winner])])
        w.write(text_frame(fr, items)); fi += 1
        if done and t - dur > 2.3: break
    _tail(w, ev, meta, name, dur)


MECH['paint'] = sim_paint


# ---------------------------------------------------------------- marble race down zig-zag ramps (camera follows the leader)
def _race_world(seed, n):
    rnd = random.Random(seed * 7 + 1); segs = []; pegs = []
    for i in range(n):
        y0 = 560 + i * 380
        if i % 2 == 0: segs.append((90, y0, 720 + rnd.uniform(-40, 40), y0 + 150))
        else: segs.append((990, y0, 360 + rnd.uniform(-40, 40), y0 + 150))
        for _ in range(4): pegs.append((rnd.uniform(160, 920), y0 + 210 + rnd.uniform(-30, 60)))
    return segs, pegs, 560 + n * 380 + 100


def _race_sim(seed, nb, n, tmax=40.0):
    rnd = random.Random(seed); segs, pegs, yend = _race_world(seed, n); rb = 25.0
    balls = [[330 + i * (420.0 / max(1, nb - 1)) + rnd.uniform(-10, 10), 120.0 - i * 5, rnd.uniform(-60, 60), 0.0] for i in range(nb)]
    frames = []; sub = 6; dt = 1.0 / (FPS * sub); g = 1500.0; winner = None; hits = []
    for fi in range(int(tmax * FPS)):
        for _ in range(sub):
            for b in balls:
                b[3] += g * dt; b[0] += b[2] * dt; b[1] += b[3] * dt
                if b[0] < 90 + rb * 0.4: b[0] = 90 + rb * 0.4; b[2] = abs(b[2]) * 0.4
                if b[0] > 990 - rb * 0.4: b[0] = 990 - rb * 0.4; b[2] = -abs(b[2]) * 0.4
                for (x0, y0, x1, y1) in segs:
                    dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy; u = max(0, min(1, ((b[0] - x0) * dx + (b[1] - y0) * dy) / L2)); qx, qy = x0 + u * dx, y0 + u * dy
                    ex, ey = b[0] - qx, b[1] - qy; d = math.hypot(ex, ey)
                    if d < rb + 6:
                        nx, ny = (ex / d, ey / d) if d > 1e-6 else (0, -1)
                        b[0] = qx + nx * (rb + 6); b[1] = qy + ny * (rb + 6); vn = b[2] * nx + b[3] * ny
                        if vn < 0:
                            b[2] -= 1.3 * vn * nx; b[3] -= 1.3 * vn * ny
                            if vn < -250: hits.append((fi, balls.index(b)))
                for (px, py) in pegs:
                    ex, ey = b[0] - px, b[1] - py; d = math.hypot(ex, ey)
                    if d < rb + 12:
                        nx, ny = ex / d, ey / d; b[0] = px + nx * (rb + 12); b[1] = py + ny * (rb + 12); vn = b[2] * nx + b[3] * ny
                        if vn < 0:
                            b[2] -= 1.6 * vn * nx; b[3] -= 1.6 * vn * ny
                            if vn < -250: hits.append((fi, balls.index(b)))
            for a in range(nb):
                for c in range(a + 1, nb):
                    A, B = balls[a], balls[c]; dx, dy = B[0] - A[0], B[1] - A[1]; d = math.hypot(dx, dy)
                    if 0 < d < 2 * rb:
                        nx, ny = dx / d, dy / d; ov = (2 * rb - d) / 2; A[0] -= nx * ov; A[1] -= ny * ov; B[0] += nx * ov; B[1] += ny * ov
                        vr = (B[2] - A[2]) * nx + (B[3] - A[3]) * ny
                        if vr < 0: A[2] += vr * nx; A[3] += vr * ny; B[2] -= vr * nx; B[3] -= vr * ny
        frames.append([(b[0], b[1]) for b in balls])
        if winner is None:
            for i, b in enumerate(balls):
                if b[1] > yend: winner = (fi, i); break
        if winner is not None and fi - winner[0] > int(2.4 * FPS): break
    return (frames, hits, winner, segs, pegs, yend) if winner else None


def sim_race(name, p):
    nb, nr = len(p['hues']), p['ramps']; seed = p['seed']
    while True:
        res = _race_sim(seed, nb, nr)
        if res and p.get('min_s', 16) * FPS <= res[2][0] <= p.get('max_s', 28) * FPS: break
        seed += 1
    frames, hits, winner, segs, pegs, yend = res; print('seed', seed, 'win', round(winner[0] / FPS, 1), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["marble race", "ball race", "marble run", "which color wins"])
    cols = [hsv(h, p.get('sat', 180), 255) for h in p['hues']]; bgs = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cam = 0.0; conf = None
    hit_f = {}
    for (f, i) in hits: hit_f.setdefault(f, []).append(i)
    for fi, bs in enumerate(frames):
        lead = max(range(nb), key=lambda i: bs[i][1]); target = 0.55 * bs[lead][1] + 0.45 * (sum(b[1] for b in bs) / nb) - 800; cam += (target - cam) * 0.12
        fr = np.roll(bgs, int(cam) % 90, axis=0).copy()
        def sy(y): return int(y - cam)
        for (x0, y0, x1, y1) in segs:
            if sy(max(y0, y1)) < -40 or sy(min(y0, y1)) > H + 40: continue
            cv2.line(fr, (int(x0), sy(y0)), (int(x1), sy(y1)), (255, 255, 255), 30, cv2.LINE_AA); cv2.line(fr, (int(x0), sy(y0)), (int(x1), sy(y1)), hsv(p.get('h0', 0) + y0 / 12, 120, 255), 18, cv2.LINE_AA)
        for (px, py) in pegs:
            if -30 < sy(py) < H + 30: cv2.circle(fr, (int(px), sy(py)), 13, (255, 255, 255), -1, cv2.LINE_AA)
        for xx in (70, 1010): cv2.line(fr, (xx, 0), (xx, H), (255, 255, 255), 8, cv2.LINE_AA)
        fy = sy(yend)
        if -40 < fy < H + 40:
            for k in range(0, 940, 40): cv2.rectangle(fr, (70 + k, fy - 20), (110 + k, fy), (255, 255, 255) if (k // 40) % 2 == 0 else (20, 20, 30), -1)
            for k in range(0, 940, 40): cv2.rectangle(fr, (70 + k, fy), (110 + k, fy + 20), (20, 20, 30) if (k // 40) % 2 == 0 else (255, 255, 255), -1)
        for i, (x, y) in enumerate(bs):
            cv2.circle(fr, (int(x), sy(y)), 31, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(fr, (int(x), sy(y)), 25, cols[i], -1, cv2.LINE_AA); cv2.circle(fr, (int(x - 8), sy(y) - 8), 7, (255, 255, 255), -1, cv2.LINE_AA)
        for i in hit_f.get(fi, [])[:1]: ev.append((fi / FPS, note((fi // 2) % 10 + i, 261.63), 0.3))
        done = fi >= winner[0]
        order = sorted(range(nb), key=lambda i: -bs[i][1])
        txt = f"{p['names'][winner[1]]} WINS!" if done else f"1st: {p['names'][order[0]]}"
        items = _title_items(p, [(txt, 540, 1790, 84 if done else 60, cols[winner[1]] if done else cols[order[0]]), (p['ask'] if not done else p.get('next', ''), 540, 1865, 30, (255, 255, 255))])
        if done and conf is None: conf = Confetti(seed=5)
        if conf: conf.draw(fr)
        im = text_frame(fr, items); w.write(im)
    _tail(w, ev, meta, name, winner[0] / FPS)


MECH['race'] = sim_race


def _fx_wrap(fn):
    def run(name, p):
        FX['on'] = True; FX['n'] = 0
        try: fn(name, p)
        finally: FX['on'] = False
    run.__name__ = fn.__name__
    return run


for _n in ('sim_evolve', 'sim_domino', 'sim_rings', 'sim_poly', 'sim_paint', 'sim_race'):
    globals()[_n] = _fx_wrap(globals()[_n])
MECH.update({'evolve': sim_evolve, 'domino': sim_domino, 'rings': sim_rings, 'poly': sim_poly, 'paint': sim_paint, 'race': sim_race})


# ---------------------------------------------------------------- sand: colored sand pours into one bin
def sim_sand(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["sand", "falling sand", "sand asmr", "which color wins"])
    cell = 9; X0, Y0 = 36, 470; gw, gh = 112, 118; nb = len(p['hues']); rnd = random.Random(p['seed']); nz = np.random.default_rng(1).uniform(0.82, 1.08, (gh, gw, 1))
    cols = [np.array(hsv(h, p.get('sat', 170), 255), np.float32) for h in p['hues']]
    grid = -np.ones((gh, gw), np.int8); hgt = np.zeros(gw, np.int32); fly = []; spx = [int(gw * (0.5 + (i - (nb - 1) / 2) * 0.24)) for i in range(nb)]
    ph = [rnd.uniform(0, 6.28) for _ in range(nb)]; acc = [0.0] * nb; cnt = [0] * nb
    bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; fi = 0; target = int(gw * gh * p.get('fill', 0.36)); total = 0; done_f = None; conf = None; rate = p.get('rate', 11.0)
    pal = np.array([c for c in cols], np.float32)
    while True:
        t = fi / FPS
        if done_f is None:
            for i in range(nb):
                acc[i] += rate / nb * (1 + 0.85 * math.sin(0.9 * t + ph[i]))
                while acc[i] >= 1:
                    acc[i] -= 1; fly.append([spx[i] + rnd.randint(-1, 1), 6.0, i, rnd.uniform(0.9, 1.4)])
        nf = []
        for g_ in fly:
            g_[1] += g_[3] * 3.2
            top = gh - 1 - hgt[g_[0]]
            if g_[1] >= top:
                x = g_[0]
                for _ in range(300):
                    l = hgt[x - 1] if x > 0 else 10 ** 6; r_ = hgt[x + 1] if x < gw - 1 else 10 ** 6
                    cand = [(-1, l)] if l <= hgt[x] - 2 else []
                    if r_ <= hgt[x] - 2: cand.append((1, r_))
                    if not cand: break
                    x += rnd.choice(cand)[0]
                grid[gh - 1 - hgt[x], x] = g_[2]; hgt[x] += 1; cnt[g_[2]] += 1; total += 1
            else: nf.append(g_)
        fly = nf
        if done_f is None and total >= target: done_f = fi
        img = np.zeros((gh, gw, 3), np.float32)
        for i in range(nb): img[grid == i] = pal[i]
        img *= nz; img = np.clip(img, 0, 255).astype(np.uint8)
        big = cv2.resize(img, (gw * cell, gh * cell), interpolation=cv2.INTER_NEAREST); m = cv2.resize((grid >= 0).astype(np.uint8), (gw * cell, gh * cell), interpolation=cv2.INTER_NEAREST)[..., None]
        fr = bg.copy(); reg = fr[Y0:Y0 + gh * cell, X0:X0 + gw * cell]; reg[:] = np.where(m > 0, big, (reg * 0.45 + 14).astype(np.uint8))
        cv2.rectangle(fr, (X0 - 8, Y0 - 8), (X0 + gw * cell + 8, Y0 + gh * cell + 8), (255, 255, 255), 8, cv2.LINE_AA)
        for g_ in fly: cv2.rectangle(fr, (X0 + g_[0] * cell, Y0 + int(g_[1]) * cell), (X0 + g_[0] * cell + cell, Y0 + int(g_[1]) * cell + cell + 14), tuple(int(c) for c in cols[g_[2]]), -1)
        for i in range(nb):
            sx = X0 + spx[i] * cell
            cv2.fillConvexPoly(fr, np.array([(sx - 60, Y0 - 90), (sx + 60, Y0 - 90), (sx + 14, Y0 + 10), (sx - 14, Y0 + 10)], np.int32), tuple(int(c) for c in cols[i]), cv2.LINE_AA)
            cv2.polylines(fr, [np.array([(sx - 60, Y0 - 90), (sx + 60, Y0 - 90), (sx + 14, Y0 + 10), (sx - 14, Y0 + 10)], np.int32)], True, (255, 255, 255), 5, cv2.LINE_AA)
        lead = int(np.argmax(cnt)); done = done_f is not None
        bx = 80
        for i in range(nb):
            ww = int(920 * cnt[i] / max(1, target)); cv2.rectangle(fr, (bx, 1690), (bx + ww, 1735), tuple(int(c) for c in cols[i]), -1); bx += ww
        cv2.rectangle(fr, (80, 1690), (1000, 1735), (255, 255, 255), 3, cv2.LINE_AA)
        if done and conf is None: conf = Confetti(seed=9, cy=1100)
        if conf: conf.draw(fr)
        pct = int(100 * total / target); txt = f"{p['names'][lead]} WINS!" if done else p['ask']
        items = _title_items(p, [(f"{min(100, pct)}% FULL", 540, 1790, 56, (255, 255, 255)), (txt, 540, 1850, 40 if not done else 56, tuple(int(c) for c in cols[lead]) if done else (255, 255, 255))])
        w.write(text_frame(fr, items)); fi += 1
        for i in range(nb):
            if fi % 3 == 0 and fly: ev.append((fi / FPS, note((fi // 3) % 10 + i * 2, 220.0), 0.12))
        if done and fi - done_f > int(2.4 * FPS): break
        if fi > 40 * FPS: break
    _tail(w, ev, meta, name, (done_f or fi) / FPS)


MECH['sand'] = sim_sand


# ---------------------------------------------------------------- maze: three colors solve the same maze with different algorithms
def _maze(seed, cw, ch):
    rnd = random.Random(seed); vis = {(0, 0)}; stack = [(0, 0)]; open_ = set()
    while stack:
        x, y = stack[-1]; nb_ = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < cw and 0 <= y + dy < ch and (x + dx, y + dy) not in vis]
        if not nb_: stack.pop(); continue
        n_ = rnd.choice(nb_); open_.add(((x, y), n_)); open_.add((n_, (x, y))); vis.add(n_); stack.append(n_)
    for _ in range(p_extra(cw, ch)):   # a few extra openings -> several routes
        x, y = rnd.randrange(cw - 1), rnd.randrange(ch)
        open_.add(((x, y), (x + 1, y))); open_.add(((x + 1, y), (x, y)))
    return open_


def p_extra(cw, ch): return (cw * ch) // 14


def _solve(open_, cw, ch, algo):
    start, goal = (0, 0), (cw - 1, ch - 1); order = []; seen = {start}; par = {}
    if algo == 'bfs':
        from collections import deque
        q = deque([start])
        while q:
            c = q.popleft(); order.append(c)
            if c == goal: break
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                n_ = (c[0] + dx, c[1] + dy)
                if (c, n_) in open_ and n_ not in seen: seen.add(n_); par[n_] = c; q.append(n_)
    elif algo == 'dfs':
        st = [start]
        while st:
            c = st.pop()
            if c in order: continue
            order.append(c)
            if c == goal: break
            for dx, dy in ((-1, 0), (0, -1), (1, 0), (0, 1)):
                n_ = (c[0] + dx, c[1] + dy)
                if (c, n_) in open_ and n_ not in seen: seen.add(n_); par[n_] = c; st.append(n_)
    else:
        import heapq
        hq = [(0, 0, start)]; cost = {start: 0}; k = 0
        while hq:
            _, _, c = heapq.heappop(hq); order.append(c)
            if c == goal: break
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                n_ = (c[0] + dx, c[1] + dy)
                if (c, n_) in open_ and n_ not in cost:
                    cost[n_] = cost[c] + 1; par[n_] = c; k += 1; heapq.heappush(hq, (cost[n_] + 2.2 * (abs(goal[0] - n_[0]) + abs(goal[1] - n_[1])), k, n_))
    path = [goal]
    while path[-1] != start and path[-1] in par: path.append(par[path[-1]])
    return order, path[::-1]


def sim_maze(name, p):
    cw, ch = 13, 18; cs = 76; X0, Y0 = (W - cw * cs) // 2, 330; seed = p['seed']
    while True:
        open_ = _maze(seed, cw, ch); sols = [_solve(open_, cw, ch, a) for a in ('bfs', 'dfs', 'astar')]; lens = [len(s[0]) for s in sols]
        if 110 <= min(lens) <= 300 and len(set(lens)) == 3: break
        seed += 1
    win = int(np.argmin(lens)); sps = min(lens) / p.get('dur', 16.0); print('seed', seed, 'steps', lens, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["maze", "maze solver", "algorithm", "pathfinding"])
    cols = [hsv(h, 190, 255) for h in p['hues']]; bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; fi = 0; conf = None; tint = np.array(cols, np.float32)
    tint_img = None; done_f = None
    while True:
        t = fi / FPS; steps = int(t * sps)
        fr = bg.copy(); ov = np.zeros((H, W, 3), np.float32); mk = np.zeros((H, W), np.uint8)
        for si in range(3):
            n_vis = min(steps, len(sols[si][0]))
            for (cx_, cy_) in sols[si][0][:n_vis]:
                x, y = X0 + cx_ * cs, Y0 + cy_ * cs; cv2.rectangle(fr, (x + 3, y + 3), (x + cs - 3, y + cs - 3), tuple(int(0.55 * c + 0.45 * b_) for c, b_ in zip(cols[si], fr[y + 5, x + 5])), -1)
        for (a, b_) in open_:
            pass
        for y in range(ch):
            for x in range(cw):
                px, py = X0 + x * cs, Y0 + y * cs
                if x < cw - 1 and ((x, y), (x + 1, y)) not in open_: cv2.line(fr, (px + cs, py), (px + cs, py + cs), (255, 255, 255), 6, cv2.LINE_AA)
                if y < ch - 1 and ((x, y), (x, y + 1)) not in open_: cv2.line(fr, (px, py + cs), (px + cs, py + cs), (255, 255, 255), 6, cv2.LINE_AA)
        cv2.rectangle(fr, (X0, Y0), (X0 + cw * cs, Y0 + ch * cs), (255, 255, 255), 8, cv2.LINE_AA)
        ex, ey = X0 + (cw - 1) * cs + cs // 2, Y0 + (ch - 1) * cs + cs // 2; cv2.circle(fr, (ex, ey), 20, (255, 225, 90), -1, cv2.LINE_AA)
        for si in range(3):
            n_vis = min(steps, len(sols[si][0])); hx, hy = sols[si][0][max(0, n_vis - 1)]
            cv2.circle(fr, (X0 + hx * cs + cs // 2, Y0 + hy * cs + cs // 2), 22, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(fr, (X0 + hx * cs + cs // 2, Y0 + hy * cs + cs // 2), 15, cols[si], -1, cv2.LINE_AA)
        if steps >= min(lens) and done_f is None: done_f = fi
        done = done_f is not None
        if done:
            pts = np.array([(X0 + c[0] * cs + cs // 2, Y0 + c[1] * cs + cs // 2) for c in sols[win][1]], np.int32); cv2.polylines(fr, [pts], False, (255, 255, 255), 14, cv2.LINE_AA); cv2.polylines(fr, [pts], False, cols[win], 8, cv2.LINE_AA)
            if conf is None: conf = Confetti(seed=10)
            conf.draw(fr)
        if fi % 2 == 0 and not done: ev.append((fi / FPS, note((fi // 2) % 12 + 3, 196.0), 0.14))
        txt = f"{p['names'][win]} WINS!" if done else p['ask']
        items = _title_items(p, [(txt, 540, 1790, 84 if done else 44, cols[win] if done else (255, 255, 255))])
        if done and p.get('next'): items.append((p['next'], 540, 1865, 32, (255, 255, 255)))
        w.write(text_frame(fr, items)); fi += 1
        if done and fi - done_f > int(2.5 * FPS): break
    _tail(w, ev, meta, name, (done_f or fi) / FPS)


MECH['maze'] = sim_maze


# ---------------------------------------------------------------- orbit: a swarm of planets around a sun, collisions merge them
def sim_orbit(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["planets", "orbit", "gravity simulation", "space", "solar system"])
    rnd = random.Random(p['seed']); C = (540, 1010); GM = 2.7e7; n0 = p.get('n', 28); bodies = []
    for i in range(n0):
        r = rnd.uniform(130, 430); a = rnd.uniform(0, 6.283); v = math.sqrt(GM / r) * rnd.uniform(0.9, 1.0) * (1 if rnd.random() < 0.72 else -1)
        bodies.append([C[0] + r * math.cos(a), C[1] + r * math.sin(a), -math.sin(a) * v, math.cos(a) * v, 1.0, (p.get('h0', 0) + i * 7) % 180, []])
    bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; sub = 8; dt = 1.0 / (FPS * sub); dur = p.get('dur', 22.0); conf = None; flashes = []
    stars = [(rnd.randrange(W), rnd.randrange(H), rnd.randint(1, 3)) for _ in range(120)]
    for fi in range(int((dur + 2.5) * FPS)):
        t = fi / FPS
        if t < dur:
            for _ in range(sub):
                for b in bodies:
                    dx, dy = C[0] - b[0], C[1] - b[1]; d2 = dx * dx + dy * dy + 400; d = math.sqrt(d2); acc = GM / d2
                    b[2] += acc * dx / d * dt; b[3] += acc * dy / d * dt; b[2] *= (1 - 0.004 * dt); b[3] *= (1 - 0.004 * dt); b[0] += b[2] * dt; b[1] += b[3] * dt
                dead = set(); new = []
                for a in range(len(bodies)):
                    if a in dead: continue
                    A = bodies[a]
                    if math.hypot(A[0] - C[0], A[1] - C[1]) < 42: dead.add(a); flashes.append([A[0], A[1], 0]); ev.append((fi / FPS, 110.0, 0.4)); continue
                    for c in range(a + 1, len(bodies)):
                        if c in dead: continue
                        B = bodies[c]; ra, rb_ = 10 * math.sqrt(A[4]), 10 * math.sqrt(B[4])
                        if math.hypot(A[0] - B[0], A[1] - B[1]) < ra + rb_:
                            m = A[4] + B[4]; new.append([(A[0] * A[4] + B[0] * B[4]) / m, (A[1] * A[4] + B[1] * B[4]) / m, (A[2] * A[4] + B[2] * B[4]) / m, (A[3] * A[4] + B[3] * B[4]) / m, m, A[5] if A[4] >= B[4] else B[5], A[6][-30:]])
                            dead.add(a); dead.add(c); flashes.append([new[-1][0], new[-1][1], 0]); ev.append((fi / FPS, note(int(m * 2) % 12 + 2, 261.63), 0.4)); break
                if dead: bodies = [b for i_, b in enumerate(bodies) if i_ not in dead] + new
            for b in bodies: b[6].append((b[0], b[1])); del b[6][:-60]
        fr = bg.copy()
        for (sx, sy, sz) in stars: cv2.circle(fr, (sx, sy), sz, (255, 255, 255) if (sx + sy) % 3 else (255, 235, 180), -1)
        cv2.circle(fr, C, 38, (255, 200, 60), -1, cv2.LINE_AA); cv2.circle(fr, C, 58, (255, 170, 40), 5, cv2.LINE_AA); cv2.circle(fr, C, 80, (255, 140, 30), 2, cv2.LINE_AA)
        for b in bodies:
            tr = b[6]
            for i in range(1, len(tr)):
                a_ = i / len(tr); cv2.line(fr, (int(tr[i - 1][0]), int(tr[i - 1][1])), (int(tr[i][0]), int(tr[i][1])), tuple(int(c * a_) for c in hsv(b[5], 160, 255)), max(1, int(7 * a_ * math.sqrt(b[4]) / 1.4)), cv2.LINE_AA)
            r = int(10 * math.sqrt(b[4])); cv2.circle(fr, (int(b[0]), int(b[1])), r + 3, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(fr, (int(b[0]), int(b[1])), r, hsv(b[5], 170, 255), -1, cv2.LINE_AA)
        for f_ in flashes: f_[2] += 1; cv2.circle(fr, (int(f_[0]), int(f_[1])), 12 + f_[2] * 4, (255, 240, 160), max(1, 6 - f_[2] // 2), cv2.LINE_AA)
        flashes = [f_ for f_ in flashes if f_[2] < 10]
        done = t >= dur
        if done and conf is None: conf = Confetti(seed=11)
        if conf: conf.draw(fr)
        big = max(bodies, key=lambda b: b[4]) if bodies else None
        items = _title_items(p, [(f"{len(bodies)} PLANETS LEFT", 540, 1700, 72, (255, 255, 255)), ("SURVIVORS: " + str(len(bodies)) if done else p['ask'], 540, 1785, 40 if not done else 64, (255, 225, 90) if done else (255, 255, 255))])
        if done and p.get('next'): items.append((p['next'], 540, 1860, 32, (255, 255, 255)))
        w.write(text_frame(fr, items))
    _tail(w, ev, meta, name, dur)


MECH['orbit'] = sim_orbit


# ---------------------------------------------------------------- pinball: colored balls bounce on bumpers, first to the goal wins
def _pin_sim(seed, nb, goal, tmax=40.0):
    rnd = random.Random(seed); X0, X1, Y0, Y1 = 60, 1020, 380, 1600; bumps = [(300, 640, 62), (780, 640, 62), (540, 860, 70), (250, 1080, 56), (830, 1080, 56), (540, 1180 + 0, 48), (540, 520, 44)]
    balls = [[300 + i * 240 + rnd.uniform(-20, 20), 450.0, rnd.uniform(-200, 200), 100.0] for i in range(nb)]; score = [0] * nb; frames = []; hits = []; rb = 24.0
    sub = 6; dt = 1.0 / (FPS * sub); g = 1500.0; winner = None
    for fi in range(int(tmax * FPS)):
        for _ in range(sub):
            for i, b in enumerate(balls):
                b[3] += g * dt; b[0] += b[2] * dt; b[1] += b[3] * dt
                if b[0] < X0 + rb: b[0] = X0 + rb; b[2] = abs(b[2]) * 0.9
                if b[0] > X1 - rb: b[0] = X1 - rb; b[2] = -abs(b[2]) * 0.9
                if b[1] < Y0 + rb: b[1] = Y0 + rb; b[3] = abs(b[3]) * 0.9
                if b[1] > Y1 - rb: b[1] = Y1 - rb; b[3] = -abs(b[3]) * 0.97 - 600 * rnd.random(); hits.append((fi, -1, i)); b[2] += rnd.uniform(-250, 250)
                for k, (bx, by, br) in enumerate(bumps):
                    dx, dy = b[0] - bx, b[1] - by; d = math.hypot(dx, dy)
                    if d < br + rb:
                        nx, ny = dx / d, dy / d; b[0] = bx + nx * (br + rb); b[1] = by + ny * (br + rb); vn = b[2] * nx + b[3] * ny
                        if vn < 0:
                            b[2] -= 1.0 * vn * nx; b[3] -= 1.0 * vn * ny; b[2] += nx * 520; b[3] += ny * 520; score[i] += 25; hits.append((fi, k, i))
        frames.append(([(b[0], b[1]) for b in balls], list(score)))
        if winner is None and max(score) >= goal: winner = (fi, int(np.argmax(score)))
        if winner is not None and fi - winner[0] > int(2.4 * FPS): break
    return (frames, hits, winner, bumps) if winner else None


def sim_pinball(name, p):
    nb = len(p['hues']); goal = p.get('goal', 500); seed = p['seed']
    while True:
        res = _pin_sim(seed, nb, goal)
        if res and p.get('min_s', 15) * FPS <= res[2][0] <= p.get('max_s', 26) * FPS: break
        seed += 1
    frames, hits, winner, bumps = res; print('seed', seed, 'win', round(winner[0] / FPS, 1), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["pinball", "bumpers", "ball race", "which color wins"])
    cols = [hsv(h, 190, 255) for h in p['hues']]; bg = make_bg(*p['look']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; pulse = {}; conf = None; hit_f = {}
    for (f, k, i) in hits: hit_f.setdefault(f, []).append((k, i))
    for fi, (bs, score) in enumerate(frames):
        fr = bg.copy(); cv2.rectangle(fr, (60, 380), (1020, 1600), (255, 255, 255), 8, cv2.LINE_AA)
        for (k, i) in hit_f.get(fi, []):
            if k >= 0: pulse[k] = (fi, i); ev.append((fi / FPS, note(i * 3 + k % 5, 261.63), 0.35))
        for k, (bx, by, br) in enumerate(bumps):
            f0, i = pulse.get(k, (-99, 0)); age = fi - f0; hot = max(0.0, 1 - age / 10.0); col = cols[i] if hot > 0 else (255, 255, 255)
            cv2.circle(fr, (bx, by), int(br + 10 * hot), (30, 20, 60), -1, cv2.LINE_AA); cv2.circle(fr, (bx, by), int(br + 10 * hot), col, 10, cv2.LINE_AA); cv2.circle(fr, (bx, by), int(br * 0.55), col if hot > 0 else (200, 200, 230), -1, cv2.LINE_AA)
            if hot > 0: cv2.circle(fr, (bx, by), int(br + 10 + 40 * (1 - hot)), col, 3, cv2.LINE_AA)
        for i, (x, y) in enumerate(bs):
            cv2.circle(fr, (int(x), int(y)), 30, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(fr, (int(x), int(y)), 24, cols[i], -1, cv2.LINE_AA); cv2.circle(fr, (int(x - 8), int(y - 8)), 7, (255, 255, 255), -1, cv2.LINE_AA)
        for i in range(nb):
            ww = int(260 * min(1, score[i] / goal)); x0 = 90 + i * 300
            cv2.rectangle(fr, (x0, 1660), (x0 + 260, 1690), (60, 50, 90), -1); cv2.rectangle(fr, (x0, 1660), (x0 + ww, 1690), cols[i], -1)
        done = fi >= winner[0]
        if done and conf is None: conf = Confetti(seed=12)
        if conf: conf.draw(fr)
        items = _title_items(p, [(f"{p['names'][i]} {score[i]}", 90 + i * 300 + 130, 1730, 38, cols[i]) for i in range(nb)] + [(f"{p['names'][winner[1]]} WINS!" if done else p['ask'], 540, 1805, 76 if done else 42, cols[winner[1]] if done else (255, 255, 255))])
        w.write(text_frame(fr, items))
    _tail(w, ev, meta, name, winner[0] / FPS)


MECH['pinball'] = sim_pinball
for _n in ('sim_sand', 'sim_maze', 'sim_orbit', 'sim_pinball'):
    globals()[_n] = _fx_wrap(globals()[_n])
MECH.update({'sand': sim_sand, 'maze': sim_maze, 'orbit': sim_orbit, 'pinball': sim_pinball})


# ================================================================ v2 render kit: modern glossy look
ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
FONT = os.path.join(ASSET, 'fonts', 'Poppins-ExtraBold.ttf'); _f.clear()
FONT_B = os.path.join(ASSET, 'fonts', 'Poppins-SemiBold.ttf')
_fb = {}


def fontb(s):
    if s not in _fb: _fb[s] = ImageFont.truetype(FONT_B, s)
    return _fb[s]


PALS = {
    'aurora': ((30, 20, 78), (6, 38, 72), (130, 70, 220)),
    'sunset': ((86, 26, 70), (16, 10, 42), (255, 120, 90)),
    'ocean': ((8, 52, 100), (3, 12, 36), (40, 170, 230)),
    'candy': ((104, 56, 150), (32, 20, 76), (255, 130, 200)),
    'forest': ((10, 62, 60), (3, 20, 26), (70, 225, 150)),
    'ember': ((84, 30, 24), (22, 9, 14), (255, 160, 70)),
    'ink': ((26, 28, 52), (6, 7, 18), (90, 110, 255)),
    'black': ((8, 9, 16), (0, 0, 2), (24, 34, 80)),
}
_bg2 = {}


def make_bg2(pal, gy=0.38, grain=2.2):
    key = (pal, gy)
    if key not in _bg2:
        top, bot, gl = PALS[pal] if isinstance(pal, str) else pal
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]; xx = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
        img = np.array(top, np.float32) * (1 - yy) + np.array(bot, np.float32) * yy
        d = np.sqrt(((xx - 0.5) * 1.0) ** 2 + ((yy - gy) * 0.56) ** 2)
        img = img + np.array(gl, np.float32) * (np.exp(-(d / 0.42) ** 2) * 0.42)
        vig = 1 - 0.38 * np.clip(np.sqrt(((xx - 0.5) * 1.6) ** 2 + ((yy - 0.5) * 1.0) ** 2) - 0.25, 0, 1)
        img = img * vig + np.random.default_rng(5).normal(0, grain, (H, W, 1)).astype(np.float32)
        _bg2[key] = np.clip(img, 0, 255).astype(np.uint8)
    return _bg2[key].copy()


_sph = {}


def sphere_sprite(rgb, r):
    key = (tuple(int(c) for c in rgb), int(round(r)))
    if key in _sph: return _sph[key]
    S = int(2 * r + 8); c = S / 2.0
    y, x = np.mgrid[0:S, 0:S].astype(np.float32); dx = (x + 0.5 - c) / r; dy = (y + 0.5 - c) / r; d2 = dx * dx + dy * dy
    nz = np.sqrt(np.clip(1 - d2, 0, 1)); L = np.array([-0.45, -0.62, 0.64]); L /= np.linalg.norm(L)
    diff = np.clip(dx * L[0] + dy * L[1] + nz * L[2], 0, 1); base = np.array(rgb, np.float32)[None, None, :] / 255.0
    col = base * (0.30 + 0.80 * diff[..., None] ** 0.85)
    rim = ((1 - nz) ** 2.6)[..., None]; col = col + rim * (0.35 * base + 0.18)
    bounce = np.clip(dy * 0.9 + 0.1, 0, 1)[..., None] * (1 - nz[..., None]) * 0.35 * base; col = col + bounce
    Hh = np.array([L[0], L[1], L[2] + 1.0]); Hh /= np.linalg.norm(Hh); spec = np.clip(dx * Hh[0] + dy * Hh[1] + nz * Hh[2], 0, 1) ** 70
    col = col + spec[..., None] * 0.95
    sky = np.exp(-(((dx + 0.30) ** 2) / 0.07 + ((dy + 0.46) ** 2) / 0.022)) * 0.55; col = col + sky[..., None]
    a = np.clip((1 - np.sqrt(d2)) * r + 0.5, 0, 1)
    out = np.dstack([np.clip(col, 0, 1) * 255, a * 255]).astype(np.uint8)
    _sph[key] = out; return out


def draw_spheres(fr, items, shadow=0.38, sh_off=(8, 14), paste=True):
    """items: (x, y, r, rgb). Soft drop shadows first, then glossy sprites."""
    if shadow > 0 and items:
        lay = np.zeros((H // 4, W // 4), np.float32)
        for (x, y, r, c) in items: cv2.circle(lay, (int((x + sh_off[0]) / 4), int((y + sh_off[1]) / 4)), max(1, int(r / 4)), 1.0, -1, cv2.LINE_AA)
        lay = cv2.resize(cv2.GaussianBlur(lay, (0, 0), max(1.5, items[0][2] / 9)), (W, H), interpolation=cv2.INTER_LINEAR)
        fr[:] = (fr * (1 - shadow * lay[..., None])).astype(np.uint8)
    if paste:
        for (x, y, r, c) in items: _paste(fr, sphere_sprite(c, r), x, y)


def glow_poly(fr, pts, col, th=14, closed=True, glow=0.9, core=(255, 255, 255)):
    lay = np.zeros((H // 4, W // 4, 3), np.uint8)
    cv2.polylines(lay, [(pts // 4).astype(np.int32)], closed, col, max(1, th // 4 + 1), cv2.LINE_AA)
    g = cv2.resize(cv2.GaussianBlur(lay, (0, 0), 6), (W, H), interpolation=cv2.INTER_LINEAR)
    fr[:] = cv2.add(fr, (g * glow).astype(np.uint8))
    cv2.polylines(fr, [pts.astype(np.int32)], closed, col, th, cv2.LINE_AA)
    cv2.polylines(fr, [pts.astype(np.int32)], closed, tuple(int(0.55 * a + 0.45 * b) for a, b in zip(col, core)), max(2, th // 3), cv2.LINE_AA)


def pill(fr, x0, y0, x1, y1, col, alpha=1.0):
    x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
    if x1 <= x0 or y1 <= y0: return
    h = y1 - y0; m = np.zeros((h, x1 - x0), np.uint8); r = h // 2
    cv2.rectangle(m, (r, 0), (x1 - x0 - r, h), 255, -1); cv2.circle(m, (r, r), r, 255, -1, cv2.LINE_AA); cv2.circle(m, (x1 - x0 - r, r), r, 255, -1, cv2.LINE_AA)
    a = (m.astype(np.float32) / 255 * alpha)[..., None]; roi = fr[y0:y1, x0:x1]; roi[:] = (np.array(col, np.float32) * a + roi * (1 - a)).astype(np.uint8)


def glass_panel(fr, x0, y0, x1, y1, rad=46, fill=0.10, edge=0.30):
    m = np.zeros((H, W), np.uint8); cv2.rectangle(m, (x0 + rad, y0), (x1 - rad, y1), 255, -1); cv2.rectangle(m, (x0, y0 + rad), (x1, y1 - rad), 255, -1)
    for (cx, cy) in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad), (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)): cv2.circle(m, (cx, cy), rad, 255, -1, cv2.LINE_AA)
    a = (m.astype(np.float32) / 255 * fill)[..., None]; fr[:] = (fr * (1 - a) + 255 * a).astype(np.uint8)
    cnt, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    ov = fr.copy(); cv2.drawContours(ov, cnt, -1, (255, 255, 255), 3, cv2.LINE_AA); cv2.addWeighted(ov, edge, fr, 1 - edge, 0, fr)


def bloom(img):
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    loc = cv2.GaussianBlur(small, (0, 0), 20)
    br = np.clip((small.astype(np.int16) - loc.astype(np.int16)) * 1.6, 0, 255).astype(np.uint8)
    bl = cv2.resize(cv2.GaussianBlur(br, (0, 0), 6), (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(img, 1.0, bl, 0.45, 0)


def text_frame(img, items):
    items = list(items) + [(HANDLE, 540, 1892, 28, (200, 205, 235, 150))]
    if FX['on']:
        img = bloom(img); n = FX['n']; FX['n'] += 1
        if n < 16:
            e = 1 - (1 - n / 16.0) ** 3; items = [(it[0], it[1], (it[2] - 90 * (1 - e)) if it[2] < 330 else ((it[2] + 70 * (1 - e)) if it[2] > 1500 else it[2]), *it[3:]) for it in items]
    base = Image.fromarray(img).convert('RGBA'); sh = Image.new('RGBA', base.size, (0, 0, 0, 0)); tx = Image.new('RGBA', base.size, (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(sh), ImageDraw.Draw(tx)
    for it in items:
        t, x, y, s, c = it[:5]; a = c[3] if len(c) == 4 else 255; col = tuple(c[:3]) + (a,)
        ds.text((x, y + max(3, s // 14)), t, font=font(s), fill=(0, 0, 0, int(150 * a / 255)), anchor='mm'); dt.text((x, y), t, font=font(s), fill=col, anchor='mm')
    from PIL import ImageFilter
    sh = sh.filter(ImageFilter.GaussianBlur(5)); out = Image.alpha_composite(Image.alpha_composite(base, sh), tx).convert('RGB')
    return np.asarray(out)


def _cfs(hue, s=165, v=255): return hsv(hue, s, v)


# ---------------------------------------------------------------- v2 polygon
def sim_poly(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["bouncing ball", "polygon", "shape", "circle"])
    C = (540, 1010); R = 430.0; rb = 26.0; N = 3; N_MAX = p.get('nmax', 36); rnd = random.Random(p['seed'])
    a = rnd.uniform(0, 6.28); sp = p.get('speed', 850.0); pos = [C[0] + 10.0, C[1] + 10.0]; vel = [sp * math.cos(a), sp * math.sin(a)]
    phi = 0.0; om = p.get('omega', 0.35); bg = make_bg2(p['pal']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; trail = []; hits = 0
    fi = 0; won = None; sub = 6; dt = 1.0 / (FPS * sub); flash = 0; conf = None; sparks = []; squash = 0.0
    while True:
        for _ in range(sub):
            phi += om * dt; pos[0] += vel[0] * dt; pos[1] += vel[1] * dt; ap = R * math.cos(math.pi / N)
            for k in range(N):
                ang = phi + (2 * k + 1) * math.pi / N; nx, ny = math.cos(ang), math.sin(ang); d = (pos[0] - C[0]) * nx + (pos[1] - C[1]) * ny
                if d > ap - rb:
                    pos[0] -= nx * (d - (ap - rb)); pos[1] -= ny * (d - (ap - rb)); vn = vel[0] * nx + vel[1] * ny
                    if vn > 0:
                        vel[0] -= 2 * vn * nx; vel[1] -= 2 * vn * ny; s_ = math.hypot(*vel); vel[0] *= sp / s_; vel[1] *= sp / s_
                    hits += 1; ev.append((fi / FPS, note(hits % 15 + 2, 196.0), 0.55)); flash = 9; squash = 1.0
                    sparks += [[pos[0] + nx * rb, pos[1] + ny * rb, -nx * random.uniform(100, 500) + random.uniform(-260, 260), -ny * random.uniform(100, 500) + random.uniform(-260, 260), 1.0] for _ in range(14)]
                    if N < N_MAX: N += 1
                    elif won is None: won = fi
                    break
        trail.append((pos[0], pos[1])); trail = trail[-30:]
        hue = (p.get('h0', 0) + N * 5) % 180; col = _cfs(hue, 150)
        fr = bg.copy()
        pts = np.array([(C[0] + R * math.cos(phi + 2 * math.pi * k / N), C[1] + R * math.sin(phi + 2 * math.pi * k / N)) for k in range(N)])
        ov = fr.copy(); cv2.fillPoly(ov, [pts.astype(np.int32)], tuple(int(c * 0.55) for c in col)); fr = cv2.addWeighted(ov, 0.20, fr, 0.80, 0)
        glow_poly(fr, pts, col, th=16 + (6 if flash > 5 else 0))
        im = Image.fromarray(fr); ImageDraw.Draw(im).text((C[0], C[1] - 10), str(N), font=font(420), fill=tuple(int(c * 0.5 + 60) for c in col), anchor='mm')
        fr = cv2.addWeighted(np.asarray(im), 0.14, fr, 0.86, 0)
        lay = np.zeros_like(fr)
        for i in range(1, len(trail)):
            q = i / len(trail); cv2.line(lay, (int(trail[i - 1][0]), int(trail[i - 1][1])), (int(trail[i][0]), int(trail[i][1])), tuple(int(c * q * 0.8) for c in col), max(2, int(rb * 1.1 * q)), cv2.LINE_AA)
        fr = cv2.add(fr, cv2.GaussianBlur(lay, (0, 0), 3))
        draw_spheres(fr, [(pos[0], pos[1], rb * (1 + 0.14 * squash), tuple(min(255, int(c * 0.6 + 120)) for c in col))], shadow=0.3)
        for q in sparks:
            q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[4] -= 0.07
            if q[4] > 0: cv2.circle(fr, (int(q[0]), int(q[1])), max(1, int(4 * q[4])), (255, 255, 255), -1, cv2.LINE_AA)
        sparks = [q for q in sparks if q[4] > 0]; squash *= 0.8
        if flash > 0: fr = _shake(fr, 7 * flash / 9)
        flash = max(0, flash - 1); done = won is not None
        if done and conf is None: conf = Confetti(seed=3)
        if conf: conf.draw(fr)
        pill(fr, 250, 1578, 830, 1700, (255, 255, 255), 0.10)
        items = _title_items(p, [(f"{N} SIDES", 540, 1640, 78, (255, 255, 255)), ("IT'S A CIRCLE!" if done else p['ask'], 540, 1760, 80 if done else 40, (255, 225, 90) if done else (255, 255, 255))])
        if done and p.get('next'): items.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, items)); fi += 1
        if done and fi - won > int(2.4 * FPS): break
        if fi > 40 * FPS: break
    _tail(w, ev, meta, name, (won or fi) / FPS)


# ---------------------------------------------------------------- v2 paint (smooth gel, no blocks)
def sim_paint(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["paint", "color war", "which color wins", "territory"])
    nb = len(p['hues']); cell = 8; X0, Y0, X1, Y1 = 50, 370, 1030, 1570; gw, gh = (X1 - X0) // cell, (Y1 - Y0) // cell
    own = -np.ones((gh, gw), np.int8); rnd = random.Random(p['seed']); rb = 36
    pos = [[rnd.uniform(X0 + 120, X1 - 120), rnd.uniform(Y0 + 120, Y1 - 120)] for _ in range(nb)]; sp = p.get('speed', 950.0); vel = []
    for _ in range(nb):
        a = rnd.uniform(0, 6.28); vel.append([sp * math.cos(a), sp * math.sin(a)])
    cols = [_cfs(h, p.get('sat', 150)) for h in p['hues']]; bg = make_bg2(p['pal']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []
    sub = 4; dt = 1.0 / (FPS * sub); fi = 0; dur = p.get('dur', 22.0); winner = None; conf = None; PW, PH = gw * cell, gh * cell
    base_dark = bg[Y0:Y0 + PH, X0:X0 + PW].copy()
    while True:
        for _ in range(sub):
            for i in range(nb):
                P, V = pos[i], vel[i]; P[0] += V[0] * dt; P[1] += V[1] * dt; bounced = False
                if P[0] < X0 + rb: P[0] = X0 + rb; V[0] = abs(V[0]); bounced = True
                if P[0] > X1 - rb: P[0] = X1 - rb; V[0] = -abs(V[0]); bounced = True
                if P[1] < Y0 + rb: P[1] = Y0 + rb; V[1] = abs(V[1]); bounced = True
                if P[1] > Y1 - rb: P[1] = Y1 - rb; V[1] = -abs(V[1]); bounced = True
                if bounced: ev.append((fi / FPS, note(i * 3 + (fi // 3) % 5, 261.63), 0.18))
                cx_, cy_ = (P[0] - X0) / cell, (P[1] - Y0) / cell; rr = rb / cell; yy, xx = np.ogrid[max(0, int(cy_ - rr - 1)):min(gh, int(cy_ + rr + 2)), max(0, int(cx_ - rr - 1)):min(gw, int(cx_ + rr + 2))]
                m = (xx - cx_) ** 2 + (yy - cy_) ** 2 <= rr * rr; own[max(0, int(cy_ - rr - 1)):min(gh, int(cy_ + rr + 2)), max(0, int(cx_ - rr - 1)):min(gw, int(cx_ + rr + 2))][m] = i
        fr = bg.copy(); glass_panel(fr, X0 - 18, Y0 - 18, X1 + 18, Y1 + 18, rad=54, fill=0.07, edge=0.35)
        layer = base_dark.astype(np.float32) * 0.62
        for i in range(nb):
            m = (own == i).astype(np.float32)
            if not m.any(): continue
            big = cv2.resize(cv2.GaussianBlur(m, (0, 0), 1.1), (PW, PH), interpolation=cv2.INTER_CUBIC)
            alpha = np.clip((big - 0.5) * 7 + 0.5, 0, 1); inner = cv2.GaussianBlur(alpha, (0, 0), 9); shade = (0.78 + 0.34 * inner)[..., None]
            hl = np.clip(cv2.GaussianBlur(alpha, (0, 0), 2.5) - cv2.GaussianBlur(alpha, (0, 0), 2.5)[::1, ::1] * 0, 0, 1)
            gy_, gx_ = np.gradient(cv2.GaussianBlur(alpha, (0, 0), 5)); rim = np.clip(-(gx_ * 0.7 + gy_ * 0.7) * 22, 0, 1)[..., None]
            c = np.array(cols[i], np.float32)[None, None, :] * shade + rim * 70
            layer = layer * (1 - alpha[..., None]) + c * alpha[..., None]
        fr[Y0:Y0 + PH, X0:X0 + PW] = np.clip(layer, 0, 255).astype(np.uint8)
        draw_spheres(fr, [(pos[i][0], pos[i][1], rb * 0.78, cols[i]) for i in range(nb)], shadow=0.35)
        cnt = [int((own == i).sum()) for i in range(nb)]; tot = gw * gh; t = fi / FPS; done = t >= dur
        if done and winner is None: winner = int(np.argmax(cnt))
        lead = int(np.argmax(cnt)); pct = int(100 * cnt[lead] / tot)
        pill(fr, 70, 1625, 1010, 1685, (255, 255, 255), 0.12); bx = 70
        for i in range(nb):
            ww = int(940 * cnt[i] / tot)
            if ww > 8: pill(fr, bx, 1625, bx + ww, 1685, cols[i], 1.0)
            bx += ww
        if done and conf is None: conf = Confetti(seed=4)
        if conf: conf.draw(fr)
        txt = f"{p['names'][winner]} WINS!" if done else p['ask']
        items = _title_items(p, [(f"{p['names'][lead]}  {pct}%", 540, 1745, 56, cols[lead]), (txt, 540, 1815, 44 if not done else 68, (255, 255, 255) if not done else cols[winner])])
        w.write(text_frame(fr, items)); fi += 1
        if done and t - dur > 2.3: break
    _tail(w, ev, meta, name, dur)


# ---------------------------------------------------------------- v2 sand (fine grains, lit surface)
def sim_sand(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["sand", "falling sand", "sand asmr", "which color wins"])
    cell = 6; X0, Y0 = 36, 480; gw, gh = 168, 176; PW, PH = gw * cell, gh * cell; nb = len(p['hues']); rnd = random.Random(p['seed'])
    cols = [np.array(_cfs(h, p.get('sat', 150)), np.float32) for h in p['hues']]
    grid = -np.ones((gh, gw), np.int8); hgt = np.zeros(gw, np.int32); fly = []; spx = [int(gw * (0.5 + (i - (nb - 1) / 2) * 0.24)) for i in range(nb)]
    ph = [rnd.uniform(0, 6.28) for _ in range(nb)]; acc = [0.0] * nb; cnt = [0] * nb; bg = make_bg2(p['pal']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; fi = 0
    target = int(gw * gh * p.get('fill', 0.36)); total = 0; done_f = None; conf = None; rate = p.get('rate', 21.0)
    grain = np.random.default_rng(2).uniform(0.86, 1.12, (PH, PW, 1)).astype(np.float32)
    while True:
        t = fi / FPS
        if done_f is None:
            for i in range(nb):
                acc[i] += rate / nb * (1 + 0.85 * math.sin(0.9 * t + ph[i]))
                while acc[i] >= 1: acc[i] -= 1; fly.append([spx[i] + rnd.randint(-1, 1), 6.0, i, rnd.uniform(0.9, 1.4)])
        nf = []
        for g_ in fly:
            g_[1] += g_[3] * 4.6; top = gh - 1 - hgt[g_[0]]
            if g_[1] >= top:
                x = g_[0]
                for _ in range(400):
                    l = hgt[x - 1] if x > 0 else 10 ** 6; r_ = hgt[x + 1] if x < gw - 1 else 10 ** 6; cand = [-1] if l <= hgt[x] - 2 else []
                    if r_ <= hgt[x] - 2: cand.append(1)
                    if not cand: break
                    x += rnd.choice(cand)
                grid[gh - 1 - hgt[x], x] = g_[2]; hgt[x] += 1; cnt[g_[2]] += 1; total += 1
            else: nf.append(g_)
        fly = nf
        if done_f is None and total >= target: done_f = fi
        fr = bg.copy(); glass_panel(fr, X0 - 16, Y0 - 16, X0 + PW + 16, Y0 + PH + 16, rad=50, fill=0.06, edge=0.35)
        m = (grid >= 0).astype(np.float32)
        if m.any():
            img = np.zeros((gh, gw, 3), np.float32)
            for i in range(nb): img[grid == i] = cols[i]
            bigc = cv2.resize(img, (PW, PH), interpolation=cv2.INTER_LINEAR); bigm = cv2.resize(cv2.GaussianBlur(m, (0, 0), 1.0), (PW, PH), interpolation=cv2.INTER_CUBIC)
            alpha = np.clip((bigm - 0.5) * 6 + 0.5, 0, 1); hm = cv2.GaussianBlur(alpha, (0, 0), 7); gy_, gx_ = np.gradient(hm); light = np.clip(0.9 + (-gx_ * 0.6 - gy_ * 0.9) * 28, 0.55, 1.35)[..., None]
            bigc = np.clip(bigc * light * grain, 0, 255); reg = fr[Y0:Y0 + PH, X0:X0 + PW].astype(np.float32)
            fr[Y0:Y0 + PH, X0:X0 + PW] = (bigc * alpha[..., None] + reg * (1 - alpha[..., None])).astype(np.uint8)
        lay = np.zeros((H, W, 3), np.uint8)
        for g_ in fly: cv2.line(lay, (X0 + g_[0] * cell + 3, Y0 + int(g_[1]) * cell - 34), (X0 + g_[0] * cell + 3, Y0 + int(g_[1]) * cell + 6), tuple(int(c * 0.85) for c in cols[g_[2]]), 5, cv2.LINE_AA)
        fr = cv2.add(fr, lay); fr = cv2.add(fr, (cv2.GaussianBlur(lay, (0, 0), 6) * 0.8).astype(np.uint8))
        for i in range(nb):
            sx = X0 + spx[i] * cell; pts = np.array([(sx - 64, Y0 - 100), (sx + 64, Y0 - 100), (sx + 16, Y0 + 6), (sx - 16, Y0 + 6)], np.int32); c = tuple(int(v) for v in cols[i])
            cv2.fillConvexPoly(fr, pts, tuple(int(v * 0.72) for v in c), cv2.LINE_AA); cv2.fillConvexPoly(fr, np.array([(sx - 64, Y0 - 100), (sx - 30, Y0 - 100), (sx - 4, Y0 + 6), (sx - 16, Y0 + 6)], np.int32), c, cv2.LINE_AA)
            cv2.polylines(fr, [pts], True, (255, 255, 255), 3, cv2.LINE_AA)
        lead = int(np.argmax(cnt)); done = done_f is not None
        pill(fr, 70, 1700, 1010, 1750, (255, 255, 255), 0.12); bx = 70
        for i in range(nb):
            ww = int(940 * cnt[i] / max(1, target))
            if ww > 8: pill(fr, bx, 1700, min(1010, bx + ww), 1750, tuple(int(v) for v in cols[i]), 1.0)
            bx += ww
        if done and conf is None: conf = Confetti(seed=9, cy=1100)
        if conf: conf.draw(fr)
        pct = int(100 * total / target); txt = f"{p['names'][lead]} WINS!" if done else p['ask']
        items = _title_items(p, [(f"{min(100, pct)}% FULL", 540, 1795, 50, (255, 255, 255)), (txt, 540, 1850, 38 if not done else 56, tuple(int(v) for v in cols[lead]) if done else (255, 255, 255))])
        w.write(text_frame(fr, items)); fi += 1
        if fi % 3 == 0 and fly and done_f is None: ev.append((fi / FPS, note((fi // 3) % 10, 220.0), 0.12))
        if done and fi - done_f > int(2.4 * FPS): break
        if fi > 45 * FPS: break
    _tail(w, ev, meta, name, (done_f or fi) / FPS)


for _n in ('sim_poly', 'sim_paint', 'sim_sand'):
    globals()[_n] = _fx_wrap(globals()[_n])
MECH.update({'poly': sim_poly, 'paint': sim_paint, 'sand': sim_sand})


# ---------------------------------------------------------------- v2 marble race
def sim_race(name, p):
    nb, nr = len(p['hues']), p['ramps']; seed = p['seed']
    while True:
        res = _race_sim(seed, nb, nr)
        if res and p.get('min_s', 16) * FPS <= res[2][0] <= p.get('max_s', 28) * FPS: break
        seed += 1
    frames, hits, winner, segs, pegs, yend = res; print('seed', seed, 'win', round(winner[0] / FPS, 1), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["marble race", "ball race", "marble run", "which color wins"])
    cols = [_cfs(h, p.get('sat', 150)) for h in p['hues']]; bgs = make_bg2(p['pal'], gy=0.45); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cam = 0.0; conf = None
    rnd = random.Random(2); bok = [(rnd.uniform(0, W), rnd.uniform(0, yend + 600), rnd.uniform(40, 140), rnd.uniform(0.2, 0.6)) for _ in range(34)]
    hit_f = {}
    for (f, i) in hits: hit_f.setdefault(f, []).append(i)
    for fi, bs in enumerate(frames):
        lead = max(range(nb), key=lambda i: bs[i][1]); target = 0.55 * bs[lead][1] + 0.45 * (sum(b[1] for b in bs) / nb) - 800; cam += (target - cam) * 0.12
        fr = bgs.copy(); sy = lambda y: int(y - cam)
        lay = np.zeros((H // 4, W // 4, 3), np.uint8)
        for (bx, by, br, bk) in ([] if p.get('neon') else bok):
            yy = by - cam * 0.35
            if -200 < yy < H + 200: cv2.circle(lay, (int(bx / 4), int(yy / 4)), int(br / 4), tuple(int(c * bk) for c in PALS[p['pal']][2]), -1, cv2.LINE_AA)
        fr = cv2.add(fr, cv2.resize(cv2.GaussianBlur(lay, (0, 0), 5), (W, H), interpolation=cv2.INTER_LINEAR) // 2)
        for xx in (() if p.get('neon') else (50, 1030)):
            cv2.rectangle(fr, (xx - 14, 0), (xx + 14, H), (255, 255, 255), -1); fr[:, max(0, xx - 14):xx + 14] = (fr[:, max(0, xx - 14):xx + 14] * 0.35 + bgs[:, max(0, xx - 14):xx + 14] * 0.65).astype(np.uint8)
        sh = np.zeros((H // 4, W // 4), np.float32)
        for (x0, y0, x1, y1) in segs:
            if sy(max(y0, y1)) < -60 or sy(min(y0, y1)) > H + 60: continue
            cv2.line(sh, (int(x0 / 4), int((sy(y0) + 22) / 4)), (int(x1 / 4), int((sy(y1) + 22) / 4)), 1.0, 9, cv2.LINE_AA)
        sh = cv2.resize(cv2.GaussianBlur(sh, (0, 0), 3), (W, H), interpolation=cv2.INTER_LINEAR); fr = (fr * (1 - 0.4 * sh[..., None])).astype(np.uint8)
        if p.get('neon'):
            glo = np.zeros((H // 2, W // 2, 3), np.uint8)
            for (x0, y0, x1, y1) in segs:
                if sy(max(y0, y1)) < -60 or sy(min(y0, y1)) > H + 60: continue
                c = _cfs(p.get('h0', 0) + y0 / 9, 200)
                cv2.line(glo, (int(x0 / 2), int(sy(y0) / 2)), (int(x1 / 2), int(sy(y1) / 2)), c, 7, cv2.LINE_AA)
            fr = cv2.add(fr, cv2.resize(cv2.GaussianBlur(glo, (0, 0), 7), (W, H), interpolation=cv2.INTER_LINEAR))
            for (x0, y0, x1, y1) in segs:
                if sy(max(y0, y1)) < -60 or sy(min(y0, y1)) > H + 60: continue
                c = _cfs(p.get('h0', 0) + y0 / 9, 200)
                cv2.line(fr, (int(x0), sy(y0)), (int(x1), sy(y1)), c, 9, cv2.LINE_AA); cv2.line(fr, (int(x0), sy(y0)), (int(x1), sy(y1)), (255, 255, 255), 3, cv2.LINE_AA)
        else:
          for (x0, y0, x1, y1) in segs:
            if sy(max(y0, y1)) < -60 or sy(min(y0, y1)) > H + 60: continue
            c = _cfs(p.get('h0', 0) + y0 / 14, 130)
            cv2.line(fr, (int(x0), sy(y0)), (int(x1), sy(y1)), tuple(int(v * 0.55) for v in c), 38, cv2.LINE_AA); cv2.line(fr, (int(x0), sy(y0) - 4), (int(x1), sy(y1) - 4), c, 30, cv2.LINE_AA)
            cv2.line(fr, (int(x0), sy(y0) - 10), (int(x1), sy(y1) - 10), tuple(min(255, int(v * 0.5 + 130)) for v in c), 8, cv2.LINE_AA)
        vis = [(px, sy(py), 13, (225, 232, 255)) for (px, py) in pegs if -30 < sy(py) < H + 30 and not p.get('neon')]
        fy = sy(yend)
        if -60 < fy < H + 60:
            for k in range(0, 960, 48):
                for j in range(2): cv2.rectangle(fr, (60 + k, fy - 48 + j * 48), (108 + k, fy + j * 48), (245, 245, 250) if ((k // 48) + j) % 2 == 0 else (25, 25, 40), -1)
        draw_spheres(fr, vis + [(x, sy(y), 25, cols[i]) for i, (x, y) in enumerate(bs)], shadow=0.32)
        for i in hit_f.get(fi, [])[:1]: ev.append((fi / FPS, note((fi // 2) % 10 + i, 261.63), 0.3))
        done = fi >= winner[0]; order = sorted(range(nb), key=lambda i: -bs[i][1])
        if done and conf is None: conf = Confetti(seed=5)
        if conf: conf.draw(fr)
        lc = cols[winner[1]] if done else cols[order[0]]
        pill(fr, 250, 1700, 830, 1792, (255, 255, 255), 0.12)
        txt = f"{p['names'][winner[1]]} WINS!" if done else f"1st: {p['names'][order[0]]}"
        items = _title_items(p, [(txt, 540, 1746, 62 if not done else 66, lc), (p['ask'] if not done else p.get('next', ''), 540, 1846, 30, (255, 255, 255, 230))])
        w.write(text_frame(fr, items))
    _tail(w, ev, meta, name, winner[0] / FPS)


# ---------------------------------------------------------------- v2 rings
def sim_rings(name, p):
    nb, nr = p['balls'], p['rings']; seed = p['seed']
    while True:
        res = _rings_sim(seed, nb, nr)
        if res and p.get('min_s', 14) * FPS <= res[2][0] <= p.get('max_s', 26) * FPS: break
        seed += 1
    frames, events_, winner, radii, gap = res; print('seed', seed, 'win', round(winner[0] / FPS, 1), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["rings escape", "ball race", "which color wins"])
    bg = make_bg2(p['pal']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; C = (540, 1000); cols = [_cfs(h, p.get('sat', 150)) for h in p['hues']]; conf = None; trails = [[] for _ in range(nb)]
    by_f = {}
    for (f, i, k) in events_: by_f.setdefault(f, []).append((i, k))
    for fi, (bs, ph) in enumerate(frames):
        fr = bg.copy(); lay = np.zeros((H // 2, W // 2, 3), np.uint8)
        for k, rr in enumerate(radii):
            col = _cfs(k * 26 + p.get('h0', 0), 170)
            start = math.degrees(ph[k]) + math.degrees(gap) / 2; end = math.degrees(ph[k]) + 360 - math.degrees(gap) / 2
            cv2.ellipse(lay, (C[0] // 2, C[1] // 2), (int(rr / 2), int(rr / 2)), 0, start, end, col, 9, cv2.LINE_AA)
        g = cv2.resize(cv2.GaussianBlur(lay, (0, 0), 5), (W, H), interpolation=cv2.INTER_LINEAR); fr = cv2.add(fr, (g * 0.9).astype(np.uint8))
        for k, rr in enumerate(radii):
            col = _cfs(k * 26 + p.get('h0', 0), 170); start = math.degrees(ph[k]) + math.degrees(gap) / 2; end = math.degrees(ph[k]) + 360 - math.degrees(gap) / 2
            cv2.ellipse(fr, C, (int(rr), int(rr)), 0, start, end, col, 16, cv2.LINE_AA); cv2.ellipse(fr, C, (int(rr), int(rr)), 0, start, end, tuple(min(255, int(v * 0.4 + 150)) for v in col), 5, cv2.LINE_AA)
            for a_ in (start, end): cv2.circle(fr, (int(C[0] + rr * math.cos(math.radians(a_))), int(C[1] + rr * math.sin(math.radians(a_)))), 8, col, -1, cv2.LINE_AA)
        tl = np.zeros_like(fr)
        for i, (x, y, k, out) in enumerate(bs):
            trails[i].append((x, y)); trails[i] = trails[i][-22:]
            for j in range(1, len(trails[i])):
                q = j / len(trails[i]); cv2.line(tl, (int(trails[i][j - 1][0]), int(trails[i][j - 1][1])), (int(trails[i][j][0]), int(trails[i][j][1])), tuple(int(c * q * 0.8) for c in cols[i]), max(2, int(18 * q)), cv2.LINE_AA)
        fr = cv2.add(fr, cv2.GaussianBlur(tl, (0, 0), 2))
        draw_spheres(fr, [(x, y, 22, cols[i]) for i, (x, y, k, out) in enumerate(bs)], shadow=0.3)
        for (i, k) in by_f.get(fi, []): ev.append((fi / FPS, note(k * 2 + i, 261.63), 0.5))
        done = fi >= winner[0]
        if done and conf is None: conf = Confetti(seed=6)
        if conf: conf.draw(fr)
        for i in range(nb):
            x0 = 80 + i * 320; pill(fr, x0, 1568, x0 + 300, 1626, (255, 255, 255), 0.10); pill(fr, x0, 1568, x0 + max(58, int(300 * min(bs[i][2], nr) / nr)), 1626, cols[i], 1.0)
        txt = f"{p['names'][winner[1]]} WINS!" if done else p['ask']
        items = _title_items(p, [(txt, 540, 1730, 42 if not done else 84, (255, 255, 255) if not done else cols[winner[1]])] + [(f"{p['names'][i]} {min(bs[i][2], nr)}/{nr}", 80 + i * 320 + 150, 1597, 28, (255, 255, 255)) for i in range(nb)])
        if done and p.get('next'): items.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, items))
    _tail(w, ev, meta, name, winner[0] / FPS)


# ---------------------------------------------------------------- v2 pinball
def sim_pinball(name, p):
    nb = len(p['hues']); goal = p.get('goal', 500); seed = p['seed']
    while True:
        res = _pin_sim(seed, nb, goal)
        if res and p.get('min_s', 15) * FPS <= res[2][0] <= p.get('max_s', 26) * FPS: break
        seed += 1
    frames, hits, winner, bumps = res; print('seed', seed, 'win', round(winner[0] / FPS, 1), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["pinball", "bumpers", "ball race", "which color wins"])
    cols = [_cfs(h, p.get('sat', 150)) for h in p['hues']]; bg = make_bg2(p['pal']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; pulse = {}; conf = None; hit_f = {}; trails = [[] for _ in range(nb)]
    for (f, k, i) in hits: hit_f.setdefault(f, []).append((k, i))
    for fi, (bs, score) in enumerate(frames):
        fr = bg.copy(); glass_panel(fr, 50, 370, 1030, 1610, rad=60, fill=0.07, edge=0.4)
        for (k, i) in hit_f.get(fi, []):
            if k >= 0: pulse[k] = (fi, i); ev.append((fi / FPS, note(i * 3 + k % 5, 261.63), 0.35))
        items = []; glow = np.zeros((H // 4, W // 4, 3), np.uint8)
        for k, (bx, by, br) in enumerate(bumps):
            f0, i = pulse.get(k, (-99, 0)); hot = max(0.0, 1 - (fi - f0) / 12.0); c = cols[i] if hot > 0 else (150, 158, 190)
            cv2.circle(glow, (bx // 4, by // 4), int((br + 22) / 4), tuple(int(v * (0.25 + 0.75 * hot)) for v in c), -1, cv2.LINE_AA)
        fr = cv2.add(fr, cv2.resize(cv2.GaussianBlur(glow, (0, 0), 7), (W, H), interpolation=cv2.INTER_LINEAR))
        for k, (bx, by, br) in enumerate(bumps):
            f0, i = pulse.get(k, (-99, 0)); hot = max(0.0, 1 - (fi - f0) / 12.0); c = cols[i] if hot > 0 else (150, 158, 190)
            cv2.circle(fr, (bx, by), int(br + 12 + 6 * hot), tuple(int(v * 0.6) for v in c), 8, cv2.LINE_AA); cv2.circle(fr, (bx, by), int(br + 12 + 6 * hot), c, 3, cv2.LINE_AA)
            items.append((bx, by, br * (1 + 0.06 * hot), tuple(int(0.5 * a + 0.5 * b) for a, b in zip(c, (235, 238, 255)))))
        lay = np.zeros_like(fr)
        for i, (x, y) in enumerate(bs):
            trails[i].append((x, y)); trails[i] = trails[i][-16:]
            for j in range(1, len(trails[i])):
                q = j / len(trails[i]); cv2.line(lay, (int(trails[i][j - 1][0]), int(trails[i][j - 1][1])), (int(trails[i][j][0]), int(trails[i][j][1])), tuple(int(c * q * 0.7) for c in cols[i]), max(2, int(20 * q)), cv2.LINE_AA)
        fr = cv2.add(fr, cv2.GaussianBlur(lay, (0, 0), 2))
        draw_spheres(fr, items + [(x, y, 24, cols[i]) for i, (x, y) in enumerate(bs)], shadow=0.35)
        for i in range(nb):
            x0 = 80 + i * 320; pill(fr, x0, 1648, x0 + 300, 1700, (255, 255, 255), 0.10); pill(fr, x0, 1648, x0 + max(52, int(300 * min(1, score[i] / goal))), 1700, cols[i], 1.0)
        done = fi >= winner[0]
        if done and conf is None: conf = Confetti(seed=12)
        if conf: conf.draw(fr)
        its = _title_items(p, [(f"{p['names'][i]} {score[i]}", 80 + i * 320 + 150, 1674, 28, (255, 255, 255)) for i in range(nb)] + [(f"{p['names'][winner[1]]} WINS!" if done else p['ask'], 540, 1775, 76 if done else 40, cols[winner[1]] if done else (255, 255, 255))])
        if done and p.get('next'): its.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
    _tail(w, ev, meta, name, winner[0] / FPS)


for _n in ('sim_race', 'sim_rings', 'sim_pinball'):
    globals()[_n] = _fx_wrap(globals()[_n])
MECH.update({'race': sim_race, 'rings': sim_rings, 'pinball': sim_pinball})


# ---------------------------------------------------------------- v2 domino
def sim_domino(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["dominoes", "domino chain reaction", "domino spiral", "asmr"])
    cx, cy = 540, 1000; pts = []; r0, r1, sp = 40.0, 440.0, p.get('space', 34.0); b = p.get('pitch', 56.0) / (2 * math.pi); r = r1; a0 = 0.0
    while r > r0:
        pts.append((cx + r * math.cos(a0), cy + r * math.sin(a0), a0)); a0 += sp / max(r, 1.0); r -= b * (sp / max(r, 1.0))
    n = len(pts); delay = p.get('delay', 0.055); fall = 0.24; L = 62.0; Wd = 40.0; bg = make_bg2(p['pal']); w = Writer(f'{OUT}/{name}_s.mp4'); events = []; conf = None
    total = int((1.2 + n * delay + fall + 2.2) * FPS); cyc = p.get('cyc', 2.0)
    cols = [_cfs((i * 180.0 / n * cyc + p.get('h0', 0)) % 180, 140) for i in range(n)]
    for fi in range(total):
        t = fi / FPS; fr = bg.copy(); polys = []; shl = np.zeros((H // 2, W // 2), np.uint8)
        for i, (x, y, a) in enumerate(pts):
            k = (t - (1.2 + i * delay)) / fall; ang = 0.0 if k <= 0 else min(1.0, k); tang = a + math.pi / 2 + math.pi; dx, dy = math.cos(tang), math.sin(tang)
            length = 12 + (L - 12) * math.sin(ang * math.pi / 2); nx, ny = -dy, dx
            P = np.array([(x + nx * Wd / 2, y + ny * Wd / 2), (x - nx * Wd / 2, y - ny * Wd / 2), (x - nx * Wd / 2 + dx * length, y - ny * Wd / 2 + dy * length), (x + nx * Wd / 2 + dx * length, y + ny * Wd / 2 + dy * length)])
            cv2.fillConvexPoly(shl, ((P + np.array([5, 8])) / 2).astype(np.int32), 255, cv2.LINE_AA); polys.append((P, ang, dx, dy, i))
        sh = cv2.resize(cv2.GaussianBlur(shl, (0, 0), 3), (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255; fr = (fr * (1 - 0.45 * sh[..., None])).astype(np.uint8)
        for P, ang, dx, dy, i in polys:
            base = cols[i]; dark = tuple(int(v * 0.62) for v in base); lit = tuple(min(255, int(v * 0.55 + 105)) for v in base)
            cv2.fillConvexPoly(fr, P.astype(np.int32), dark if ang < 1.0 else tuple(int(v * 0.5 + 40) for v in base), cv2.LINE_AA)
            c = P.mean(axis=0); Q = (P - c) * 0.78 + c - np.array([dx, dy]) * 2
            cv2.fillConvexPoly(fr, Q.astype(np.int32), base if ang < 1.0 else tuple(int(v * 0.85) for v in base), cv2.LINE_AA)
            cv2.line(fr, tuple(int(v) for v in Q[0]), tuple(int(v) for v in Q[3]), lit, 2, cv2.LINE_AA)
        fallen = sum(1 for i in range(n) if t > 1.2 + i * delay + fall)
        if fallen >= n and conf is None: conf = Confetti(seed=7)
        if conf: conf.draw(fr)
        pill(fr, 330, 1600, 750, 1690, (255, 255, 255), 0.10)
        items = _title_items(p, [(f"{int(100 * fallen / n)}%", 540, 1645, 70, (255, 255, 255)), (p['ask'] if fallen < n else "ALL DOWN!", 540, 1760, 42 if fallen < n else 84, (255, 255, 255) if fallen < n else (255, 225, 90))])
        if fallen >= n and p.get('next'): items.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, items))
    for i in range(n): events.append((1.2 + i * delay, note(int(i * 0.5) % 25, 220.0), 0.35))
    _tail(w, events, meta, name, 1.2 + n * delay)


# ---------------------------------------------------------------- v2 maze
def sim_maze(name, p):
    cw, ch = 13, 18; cs = 76; X0, Y0 = (W - cw * cs) // 2, 330; seed = p['seed']
    while True:
        open_ = _maze(seed, cw, ch); sols = [_solve(open_, cw, ch, a) for a in ('bfs', 'dfs', 'astar')]; lens = [len(s[0]) for s in sols]
        if 110 <= min(lens) <= 300 and len(set(lens)) == 3: break
        seed += 1
    win = int(np.argmin(lens)); sps = min(lens) / p.get('dur', 16.0); print('seed', seed, 'steps', lens, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["maze", "maze solver", "algorithm", "pathfinding"])
    cols = [_cfs(h, p.get('sat', 150)) for h in p['hues']]; bg = make_bg2(p['pal']); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; fi = 0; conf = None; done_f = None
    wall = np.zeros((H, W), np.uint8)
    for y in range(ch):
        for x in range(cw):
            px, py = X0 + x * cs, Y0 + y * cs
            if x < cw - 1 and ((x, y), (x + 1, y)) not in open_: cv2.line(wall, (px + cs, py), (px + cs, py + cs), 255, 8, cv2.LINE_AA)
            if y < ch - 1 and ((x, y), (x, y + 1)) not in open_: cv2.line(wall, (px, py + cs), (px + cs, py + cs), 255, 8, cv2.LINE_AA)
    cv2.rectangle(wall, (X0, Y0), (X0 + cw * cs, Y0 + ch * cs), 255, 10, cv2.LINE_AA)
    wsm = cv2.GaussianBlur(wall, (0, 0), 7).astype(np.float32) / 255; wsh = np.roll(np.roll(wall, 6, 0), 6, 1); wsh = cv2.GaussianBlur(wsh, (0, 0), 5).astype(np.float32) / 255
    while True:
        t = fi / FPS; steps = int(t * sps); fr = bg.copy(); glass_panel(fr, X0 - 22, Y0 - 22, X0 + cw * cs + 22, Y0 + ch * cs + 22, rad=44, fill=0.05, edge=0.35)
        tiles = np.zeros((H, W, 3), np.float32); tm = np.zeros((H, W), np.float32)
        for si in range(3):
            n_vis = min(steps, len(sols[si][0]))
            for (cx_, cy_) in sols[si][0][:n_vis]:
                x, y = X0 + cx_ * cs, Y0 + cy_ * cs; cv2.rectangle(tiles, (x + 5, y + 5), (x + cs - 5, y + cs - 5), tuple(float(v) for v in cols[si]), -1, cv2.LINE_AA); cv2.rectangle(tm, (x + 5, y + 5), (x + cs - 5, y + cs - 5), 1.0, -1, cv2.LINE_AA)
        tmb = cv2.GaussianBlur(tm, (0, 0), 3); fr = (fr * (1 - 0.82 * tmb[..., None]) + tiles * 0.82 * (tmb[..., None] > 0) * np.clip(tmb[..., None] * 1.3, 0, 1)).astype(np.uint8)
        fr = (fr * (1 - 0.5 * wsh[..., None])).astype(np.uint8); fr = cv2.add(fr, (np.stack([wsm] * 3, -1) * np.array([60, 80, 110]) ).astype(np.uint8)); fr[wall > 128] = (232, 240, 255)
        ex, ey = X0 + (cw - 1) * cs + cs // 2, Y0 + (ch - 1) * cs + cs // 2; ph_ = 1 + 0.12 * math.sin(t * 6)
        cv2.circle(fr, (ex, ey), int(34 * ph_), (255, 225, 120), 3, cv2.LINE_AA)
        hs = [(X0 + sols[si][0][max(0, min(steps, len(sols[si][0])) - 1)][0] * cs + cs // 2, Y0 + sols[si][0][max(0, min(steps, len(sols[si][0])) - 1)][1] * cs + cs // 2, 22, cols[si]) for si in range(3)]
        draw_spheres(fr, hs + [(ex, ey, 20, (255, 215, 90))], shadow=0.35)
        if steps >= min(lens) and done_f is None: done_f = fi
        done = done_f is not None
        if done:
            pp = np.array([(X0 + c[0] * cs + cs // 2, Y0 + c[1] * cs + cs // 2) for c in sols[win][1]]); glow_poly(fr, pp, cols[win], th=12, closed=False)
            if conf is None: conf = Confetti(seed=10)
            conf.draw(fr)
        if fi % 2 == 0 and not done: ev.append((fi / FPS, note((fi // 2) % 12 + 3, 196.0), 0.14))
        txt = f"{p['names'][win]} WINS!" if done else p['ask']
        items = _title_items(p, [(txt, 540, 1790, 84 if done else 44, cols[win] if done else (255, 255, 255))])
        if done and p.get('next'): items.append((p['next'], 540, 1865, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, items)); fi += 1
        if done and fi - done_f > int(2.5 * FPS): break
    _tail(w, ev, meta, name, (done_f or fi) / FPS)


# ---------------------------------------------------------------- v2 orbit
_sun = {}


def _sun_sprite(r):
    if r in _sun: return _sun[r]
    S = int(r * 6); c = S / 2; y, x = np.mgrid[0:S, 0:S].astype(np.float32); d = np.hypot(x + 0.5 - c, y + 0.5 - c) / r
    core = np.clip(1.25 - d, 0, 1) ** 1.2; corona = np.exp(-(d / 1.9) ** 2) * 0.9
    col = np.stack([core * 255 + corona * 255, core * 235 + corona * 150, core * 160 + corona * 40], -1); a = np.clip(core + corona, 0, 1)
    out = np.dstack([np.clip(col, 0, 255), a * 255]).astype(np.uint8); _sun[r] = out; return out


def sim_orbit(name, p):
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["planets", "orbit", "gravity simulation", "space", "solar system"])
    rnd = random.Random(p['seed']); C = (540, 1010); GM = 2.7e7; n0 = p.get('n', 28); bodies = []
    for i in range(n0):
        r = rnd.uniform(130, 430); a = rnd.uniform(0, 6.283); v = math.sqrt(GM / r) * rnd.uniform(0.9, 1.0) * (1 if rnd.random() < 0.72 else -1)
        bodies.append([C[0] + r * math.cos(a), C[1] + r * math.sin(a), -math.sin(a) * v, math.cos(a) * v, 1.0, (p.get('h0', 0) + i * 7) % 180])
    bg = make_bg2(p['pal'], gy=0.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; sub = 8; dt = 1.0 / (FPS * sub); dur = p.get('dur', 22.0); conf = None; flashes = []
    stars = [(rnd.randrange(W), rnd.randrange(H), rnd.uniform(0.8, 2.6), rnd.uniform(0, 6.28)) for _ in range(150)]; trail = np.zeros((H, W, 3), np.float32); last = {}
    for fi in range(int((dur + 2.5) * FPS)):
        t = fi / FPS
        if t < dur:
            for _ in range(sub):
                for b in bodies:
                    dx, dy = C[0] - b[0], C[1] - b[1]; d2 = dx * dx + dy * dy + 400; d = math.sqrt(d2); acc = GM / d2
                    b[2] += acc * dx / d * dt; b[3] += acc * dy / d * dt; b[2] *= (1 - 0.004 * dt); b[3] *= (1 - 0.004 * dt); b[0] += b[2] * dt; b[1] += b[3] * dt
                dead = set(); new = []
                for a in range(len(bodies)):
                    if a in dead: continue
                    A = bodies[a]
                    if math.hypot(A[0] - C[0], A[1] - C[1]) < 42: dead.add(a); flashes.append([A[0], A[1], 0]); ev.append((fi / FPS, 110.0, 0.4)); continue
                    for c in range(a + 1, len(bodies)):
                        if c in dead: continue
                        B = bodies[c]; ra, rb_ = 10 * math.sqrt(A[4]), 10 * math.sqrt(B[4])
                        if math.hypot(A[0] - B[0], A[1] - B[1]) < ra + rb_:
                            m = A[4] + B[4]; new.append([(A[0] * A[4] + B[0] * B[4]) / m, (A[1] * A[4] + B[1] * B[4]) / m, (A[2] * A[4] + B[2] * B[4]) / m, (A[3] * A[4] + B[3] * B[4]) / m, m, A[5] if A[4] >= B[4] else B[5]])
                            dead.add(a); dead.add(c); flashes.append([new[-1][0], new[-1][1], 0]); ev.append((fi / FPS, note(int(m * 2) % 12 + 2, 261.63), 0.4)); break
                if dead: bodies = [b for i_, b in enumerate(bodies) if i_ not in dead] + new
        trail *= 0.92
        for b in bodies:
            key = id(b); pp = last.get(key)
            if pp: cv2.line(trail, (int(pp[0]), int(pp[1])), (int(b[0]), int(b[1])), tuple(float(v) * 0.9 for v in _cfs(b[5], 170)), max(2, int(5 * math.sqrt(b[4]))), cv2.LINE_AA)
            last[key] = (b[0], b[1])
        fr = bg.copy()
        for (sx, sy, sz, ph0) in stars:
            br = 150 + 100 * math.sin(t * 2 + ph0); cv2.circle(fr, (sx, sy), max(1, int(sz)), (int(br), int(br), int(min(255, br + 20))), -1, cv2.LINE_AA)
        fr = cv2.add(fr, np.clip(trail, 0, 255).astype(np.uint8)); fr = cv2.add(fr, (cv2.GaussianBlur(np.clip(trail, 0, 255).astype(np.uint8), (0, 0), 8) * 0.7).astype(np.uint8))
        _paste(fr, _sun_sprite(44), C[0], C[1])
        draw_spheres(fr, [(b[0], b[1], 10 * math.sqrt(b[4]) + 2, _cfs(b[5], 150)) for b in bodies], shadow=0.0)
        for f_ in flashes:
            f_[2] += 1; cv2.circle(fr, (int(f_[0]), int(f_[1])), 12 + f_[2] * 4, (255, 240, 170), max(1, 6 - f_[2] // 2), cv2.LINE_AA)
        flashes = [f_ for f_ in flashes if f_[2] < 10]; done = t >= dur
        if done and conf is None: conf = Confetti(seed=11)
        if conf: conf.draw(fr)
        pill(fr, 270, 1640, 810, 1740, (255, 255, 255), 0.10)
        items = _title_items(p, [(f"{len(bodies)} PLANETS LEFT", 540, 1690, 60, (255, 255, 255)), ("SURVIVORS: " + str(len(bodies)) if done else p['ask'], 540, 1790, 40 if not done else 64, (255, 225, 90) if done else (255, 255, 255))])
        if done and p.get('next'): items.append((p['next'], 540, 1860, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, items))
    _tail(w, ev, meta, name, dur)


for _n in ('sim_domino', 'sim_maze', 'sim_orbit'):
    globals()[_n] = _fx_wrap(globals()[_n])
MECH.update({'domino': sim_domino, 'maze': sim_maze, 'orbit': sim_orbit})


# ---------------------------------------------------------------- v2 audio: public-domain melodies, bell/marimba FM, pad, glass tinks, hall reverb
_TUNES = {
    'ode': [4, 4, 5, 7, 7, 5, 4, 2, 0, 0, 2, 4, 4, 2, 2, 4, 4, 5, 7, 7, 5, 4, 2, 0, 0, 2, 4, 2, 0, 0],
    'twinkle': [0, 0, 7, 7, 9, 9, 7, 5, 5, 4, 4, 2, 2, 0, 7, 7, 5, 5, 4, 4, 2, 7, 7, 5, 5, 4, 4, 2, 0, 0, 7, 7, 9, 9, 7, 5, 5, 4, 4, 2, 2, 0],
    'macdonald': [7, 7, 7, 0, 9, 9, 7, 4, 4, 2, 2, 0, 7, 7, 7, 0, 9, 9, 7, 4, 4, 2, 2, 0],
    'jingle': [4, 4, 4, 4, 4, 4, 4, 7, 0, 2, 4, 5, 5, 5, 5, 5, 4, 4, 4, 4, 2, 2, 4, 2, 7],
    'canon': [12, 11, 9, 7, 5, 4, 5, 2, 12, 11, 9, 7, 5, 4, 5, 2, 4, 5, 7, 5, 4, 2, 4, 2, 0],
    'mary': [4, 2, 0, 2, 4, 4, 4, 2, 2, 2, 4, 7, 7, 4, 2, 0, 2, 4, 4, 4, 4, 2, 2, 4, 2, 0],
}
_TKEYS = sorted(_TUNES)


def _bell(f, v, dur=1.6):
    L = int(dur * SR); t = np.arange(L, dtype=np.float32) / SR
    idx = 0.55 * np.exp(-t * 6.0); env = np.minimum(1.0, t / 0.012) * np.exp(-t * 2.2)
    w = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.5 * t)) * env
    w += 0.22 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 6.5)
    w += 0.3 * np.sin(2 * np.pi * f * 0.5 * t) * np.exp(-t * 4.0)
    return (w * v * 0.55).astype(np.float32)


def _tink(v):
    L = int(0.12 * SR); t = np.arange(L, dtype=np.float32) / SR; f = np.random.uniform(2300, 3600)
    w = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.76 * t)) * np.exp(-t * 55.0)
    return (w * v * 0.10).astype(np.float32)


def _tap(v):
    L = int(0.07 * SR); t = np.arange(L, dtype=np.float32) / SR; f = np.random.uniform(900, 1300)
    w = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.4 * t)) * np.exp(-t * 70.0)
    return (w * v * 0.16).astype(np.float32)


def _thump(v):
    L = int(0.35 * SR); t = np.arange(L, dtype=np.float32) / SR
    w = np.sin(2 * np.pi * (48 + 60 * np.exp(-t * 28)) * t) * np.exp(-t * 11.0)
    return (w * v * 0.7).astype(np.float32)


def make_audio_piano(events, dur, path, chord_at=None):
    from scipy.signal import fftconvolve, butter, lfilter
    n = int((dur + 2.2) * SR); buf = np.zeros(n, np.float32); rnd = np.random.default_rng(abs(hash(os.path.basename(path))) % 2 ** 31)
    tune = _TUNES[_TKEYS[abs(hash(os.path.basename(path))) % len(_TKEYS)]]; ni = 0; base = 261.63 * (2 ** (rnd.choice([0, 0, 2, 5]) / 12.0))
    evs = sorted(events, key=lambda e: e[0]); prev_t = -1
    def add(i, w):
        e = min(n, i + len(w))
        if e > i: buf[i:e] += w[:e - i]
    for t, f, v in evs:
        i = int(t * SR)
        if f < 150: add(i, _thump(0.5 * min(1.0, v + 0.3))); continue
        add(i, _tap(min(0.8, 0.4 + 0.4 * v)))
        if t - prev_t < 0.3: continue
        prev_t = t; semi = tune[ni % len(tune)]; ni += 1; ff = base * 2 ** (semi / 12.0) * (2 if semi < 3 and ni % 8 == 0 else 1)
        add(i, _bell(ff, min(0.8, 0.4 + 0.4 * v)))
    # soft pad: I - vi - IV - V chords, slow, quiet
    prog = [(0, 4, 7), (-3, 0, 4), (-7, -3, 0), (-5, -1, 2)]; bar = 2.4; t = 0.0; k = 0
    while t < dur + 1.0:
        for s in prog[k % 4]:
            ff = base / 2 * 2 ** (s / 12.0); L = int((bar + 0.8) * SR); tt = np.arange(L, dtype=np.float32) / SR
            env = np.minimum(1, tt / 0.7) * np.minimum(1, (bar + 0.8 - tt) / 0.8)
            w = (np.sin(2 * np.pi * ff * tt) + 0.4 * np.sin(2 * np.pi * ff * 2.003 * tt)) * env * 0.07; add(int(t * SR), w.astype(np.float32))
        t += bar; k += 1
    if chord_at is not None:
        for kk, s in enumerate([0, 4, 7, 12, 16]): add(int((chord_at + kk * 0.12) * SR), _bell(base * 2 ** (s / 12.0), 0.28, 2.6))
    r = np.random.default_rng(3); m = int(1.8 * SR); ir = (r.standard_normal(m) * np.exp(-np.arange(m) / SR * 2.6)).astype(np.float32)
    b, a = butter(2, 5500 / (SR / 2), 'low'); ir = lfilter(b, a, ir).astype(np.float32)
    wet = fftconvolve(buf, ir)[:n]; wet /= (np.abs(wet).max() + 1e-6) / (np.abs(buf).max() + 1e-6)
    out = buf * 0.75 + wet * 0.8; hp_b, hp_a = butter(2, 40 / (SR / 2), 'high'); out = lfilter(hp_b, hp_a, out); lp_b, lp_a = butter(3, 3200 / (SR / 2), 'low'); out = lfilter(lp_b, lp_a, out)
    out = np.tanh(out * 1.1) / np.tanh(1.1); out = out / (np.abs(out).max() + 1e-6) * 0.6
    wavfile.write(path, SR, (out * 32000).astype(np.int16))


# ================================================================ v3 mechanics: laser fan (light rays inside a circle)
def _laser_sim(seed, nb, dur, speed):
    rnd = np.random.default_rng(seed); R = 440.0; r = 12.0; n = int(dur * FPS)
    ang = rnd.uniform(0, 6.283, nb); rad = rnd.uniform(0, 250, nb); pos = np.stack([rad * np.cos(ang), rad * np.sin(ang)], 1)
    va = rnd.uniform(0, 6.283, nb); vel = np.stack([np.cos(va), np.sin(va)], 1) * speed * (0.85 + 0.3 * rnd.random(nb))[:, None]
    out = []; hits = []; sub = 4
    for f in range(n):
        for _ in range(sub):
            pos += vel / FPS / sub
            for i in range(nb):
                d = np.hypot(*pos[i])
                if d + r > R:
                    nrm = pos[i] / d; vel[i] -= 2 * np.dot(vel[i], nrm) * nrm; pos[i] = nrm * (R - r - 0.5); hits.append((f, i))
        out.append(pos.copy())
    return out, hits


def sim_laser(name, p):
    nb = len(p['hues']); dur = p.get('dur', 22.0); frames, hits = _laser_sim(p['seed'], nb, dur, p.get('speed', 560.0)); n = len(frames)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["laser", "rays", "geometry", "hypnotic", "which color wins"])
    cols = [_cfs(h, p.get('sat', 200)) for h in p['hues']]; bg = make_bg2(p['pal'], grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []
    cx, cy, R = 540, 990, 440; S = 2 * R + 60; acc = [np.zeros((S, S, 3), np.uint8) for _ in range(nb)]; hist = [[] for _ in range(nb)]; hit_f = {}
    for (f, i) in hits: hit_f.setdefault(f, []).append(i)
    ox, oy = cx - S // 2, cy - S // 2; win_f = n - int(2.6 * FPS); winner = None; conf = None; K = p.get('rays', 26)
    for fi in range(n):
        for i in hit_f.get(fi, []): ev.append((fi / FPS, note(i * 2 + 3 + fi % 3, 261.63), 0.4))
        tmp = np.zeros((S, S, 3), np.uint8)
        for i in range(nb):
            x, y = frames[fi][i]; px, py = int(x + S // 2), int(y + S // 2)
            if fi % 2 == 0: hist[i].append((px, py))
            hist[i] = hist[i][-K:]
            lay = np.zeros((S, S, 3), np.uint8)
            for (hx, hy) in hist[i]: cv2.line(lay, (px, py), (hx, hy), tuple(int(c * 0.30) for c in cols[i]), 1, cv2.LINE_AA)
            acc[i] = cv2.add((acc[i] * 0.90).astype(np.uint8), lay)
        if fi == win_f:
            cnt = [int((a.max(2) > 40).sum()) for a in acc]; winner = int(np.argmax(cnt))
        fr = bg.copy(); disc = np.zeros((S, S), np.uint8); cv2.circle(disc, (S // 2, S // 2), R, 255, -1, cv2.LINE_AA)
        comp = np.zeros((S, S, 3), np.uint8)
        for i in range(nb): comp = cv2.add(comp, acc[i])
        
        reg = fr[oy:oy + S, ox:ox + S].astype(np.int16); base = (reg * 0.10).astype(np.int16)
        m = (disc[..., None] > 0)
        reg = np.where(m, np.clip(base + comp.astype(np.int16), 0, 255), reg); fr[oy:oy + S, ox:ox + S] = reg.astype(np.uint8)
        rim = np.zeros((S, S, 3), np.uint8); cv2.circle(rim, (S // 2, S // 2), R, (235, 240, 255), 4, cv2.LINE_AA)
        fr[oy:oy + S, ox:ox + S] = cv2.add(fr[oy:oy + S, ox:ox + S], rim); fr[oy:oy + S, ox:ox + S] = cv2.add(fr[oy:oy + S, ox:ox + S], cv2.GaussianBlur(rim, (0, 0), 9))
        draw_spheres(fr, [(frames[fi][i][0] + cx, frames[fi][i][1] + cy, 14, cols[i]) for i in range(nb)], shadow=0.0)
        done = winner is not None
        if done and conf is None: conf = Confetti(seed=12)
        if conf: conf.draw(fr)
        its = _title_items(p, [(f"{p['names'][winner]} FILLED THE MOST!" if done else p['ask'], 540, 1700, 62 if done else 40, cols[winner] if done else (255, 255, 255))])
        if done and p.get('next'): its.append((p['next'], 540, 1790, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
    _tail(w, ev, meta, name, win_f / FPS)


MECH['laser'] = _fx_wrap(sim_laser)


# ================================================================ v3: multiplying balls in a circle ("will it fill?")
SPAWN_P = 0.28


def _mult_sim(seed, cap, speed, tmax=26.0):
    rnd = np.random.default_rng(seed); R = 440.0; n = int(tmax * FPS); r0 = 15.0
    pos = np.array([[0.0, -200.0]]); va = rnd.uniform(0, 6.283); vel = np.array([[np.cos(va), np.sin(va)]]) * speed
    cool = np.zeros(1); out = []; hits = []; cnts = []; sub = 4; full_f = None
    for f in range(n):
        r = max(7.0, r0 - 8.0 * len(pos) / cap)
        for _ in range(sub):
            pos += vel / FPS / sub; cool -= 1.0 / FPS / sub
            d = np.hypot(pos[:, 0], pos[:, 1]); o = d + r > R
            if o.any():
                for i in np.where(o)[0]:
                    nrm = pos[i] / d[i]; vel[i] -= 2 * np.dot(vel[i], nrm) * nrm; pos[i] = nrm * (R - r - 0.5); hits.append((f, i, d[i]))
                    if len(pos) < cap and cool[i] <= 0 and rnd.random() < SPAWN_P:
                        a = rnd.uniform(0, 6.283); pos = np.vstack([pos, pos[i] - nrm * 2 * r]); vel = np.vstack([vel, [np.cos(a) * speed, np.sin(a) * speed]]); cool = np.append(cool, 0.0); cool[i] = 0.12
            if len(pos) > 1:
                dx = pos[:, None, :] - pos[None, :, :]; dd = np.hypot(dx[..., 0], dx[..., 1]) + np.eye(len(pos)) * 1e9; ii, jj = np.where((dd < 2 * r) & (np.arange(len(pos))[:, None] < np.arange(len(pos))[None, :]))
                for a_, b_ in zip(ii, jj):
                    nrm = dx[a_, b_] / dd[a_, b_]; rel = np.dot(vel[a_] - vel[b_], nrm)
                    if rel < 0: vel[a_] -= rel * nrm; vel[b_] += rel * nrm
                    ov = 2 * r - dd[a_, b_]; pos[a_] += nrm * ov / 2; pos[b_] -= nrm * ov / 2
        vel *= (speed / np.maximum(np.hypot(vel[:, 0], vel[:, 1]), 1e-6))[:, None]
        out.append(pos.copy()); cnts.append(len(pos))
        if full_f is None and len(pos) >= cap: full_f = f
        if full_f is not None and f > full_f + int(3.2 * FPS): break
    return out, hits, cnts, full_f, r


def sim_multiply(name, p):
    cap = p.get('cap', 150); seed = p['seed']
    frames, hits, cnts, full_f, _r = _mult_sim(seed, cap, p.get('speed', 620.0)); n = len(frames); print('frames', n, 'full', full_f, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["multiplying balls", "ball simulation", "circle", "will it fill"])
    bg = make_bg2(p['pal'], grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cx, cy, R = 540, 1000, 440; S = 2 * R + 80; conf = None
    hit_f = {}
    for (f, i, d) in hits: hit_f.setdefault(f, []).append(i)
    for f_, ii in hit_f.items():
        ev.append((f_ / FPS, note(len(ev) % 9 + 2, 261.63), 0.35))
    trails = {}
    for fi in range(n):
        ps = frames[fi]; m = len(ps); r = max(7.0, 15.0 - 8.0 * m / cap)
        fr = bg.copy(); reg = fr[cy - S // 2:cy + S // 2, cx - S // 2:cx + S // 2]
        disc = np.zeros((S, S), np.uint8); cv2.circle(disc, (S // 2, S // 2), R, 255, -1, cv2.LINE_AA); reg[:] = np.where(disc[..., None] > 0, (reg * 0.15).astype(np.uint8), reg)
        lay = np.zeros((S, S, 3), np.uint8); items = []
        for i in range(m):
            hue = (i * 7 + fi * 0.5) % 180; c = _cfs(hue, 190)
            tr = trails.setdefault(i, []); tr.append((ps[i][0] + S // 2, ps[i][1] + S // 2)); trails[i] = tr[-10:]
            for j in range(1, len(trails[i])): cv2.line(lay, tuple(int(v) for v in trails[i][j - 1]), tuple(int(v) for v in trails[i][j]), tuple(int(cc * j / len(trails[i]) * 0.55) for cc in c), max(2, int(r * 1.2 * j / len(trails[i]))), cv2.LINE_AA)
            items.append((ps[i][0] + cx, ps[i][1] + cy, r, c))
        reg[:] = cv2.add(reg, cv2.GaussianBlur(lay, (0, 0), 2)); fr[cy - S // 2:cy + S // 2, cx - S // 2:cx + S // 2] = reg
        draw_spheres(fr, items, shadow=0.0)
        rim = np.zeros((S, S, 3), np.uint8); hotc = _cfs((fi * 2) % 180, 120); cv2.circle(rim, (S // 2, S // 2), R, hotc, 5, cv2.LINE_AA)
        fr[cy - S // 2:cy + S // 2, cx - S // 2:cx + S // 2] = cv2.add(fr[cy - S // 2:cy + S // 2, cx - S // 2:cx + S // 2], cv2.add(rim, cv2.GaussianBlur(rim, (0, 0), 10)))
        done = full_f is not None and fi >= full_f
        if done and conf is None: conf = Confetti(seed=12)
        if conf: conf.draw(fr)
        its = _title_items(p, [(f"BALLS: {m}", 540, 1680, 70, (255, 255, 255)), ("FULL!" if done else p['ask'], 540, 1775, 60 if done else 40, (255, 235, 150) if done else (255, 255, 255))])
        if done and p.get('next'): its.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
    _tail(w, ev, meta, name, (full_f or n - 1) / FPS)


MECH['multiply'] = _fx_wrap(sim_multiply)


# ================================================================ v3: hydraulic press crushes balls into more balls
def _press_sim(seed, cap, speed, tmax=24.0):
    rnd = np.random.default_rng(seed); R = 440.0; n = int(tmax * FPS); r = 9.0
    a = rnd.uniform(0, 6.283, 4); pos = np.array([[-200.0, -60.0], [100.0, 80.0], [-40.0, 200.0], [220.0, -150.0]]); vel = np.stack([np.cos(a), np.sin(a)], 1) * speed; gen_ = np.zeros(4, int)
    out = []; crush = []; gaps = []; stages = [(0, [0], 150), (5.0, [-160, 160], 110), (9.0, [-250, 0, 250], 90), (13.0, [-300, -100, 100, 300], 85)]
    period = 1.5; sub = 3
    for f in range(n):
        t = f / FPS; st = [s_ for s_ in stages if t >= s_[0]][-1]; xs = st[1]; hw = st[2]; ph = (t % period) / period
        close = 1.0 if ph < 0.22 else max(0.0, 1 - (ph - 0.22) / 0.4) if ph < 0.62 else 0.0
        if ph < 0.22: close = math.sin(ph / 0.22 * math.pi / 2)
        yp = 400 - (400 - 26) * close; gaps.append((xs, yp, close, hw))
        for _ in range(sub):
            pos += vel / FPS / sub; d = np.hypot(pos[:, 0], pos[:, 1]); o = d + r > R
            if o.any():
                nrm = pos[o] / d[o][:, None]; vel[o] -= 2 * (vel[o] * nrm).sum(1)[:, None] * nrm; pos[o] = nrm * (R - r - 0.5)
        if close > 0.97 and ph < 0.3 and (not crush or crush[-1][0] != int(t / period)):
            kill = np.zeros(len(pos), bool)
            for cx_ in xs: kill |= (np.abs(pos[:, 0] - cx_) < hw) & (np.abs(pos[:, 1]) < yp + 20)
            if kill.any() and len(pos) < cap:
                k = np.where(kill)[0]; newp = []; newv = []; newg = []
                for i in k:
                    for _j in range(3 if len(pos) + len(newp) < cap - 3 else 0):
                        aa = rnd.uniform(0, 6.283); newp.append(pos[i] + rnd.normal(0, 6, 2)); newv.append([np.cos(aa) * speed, np.sin(aa) * speed]); newg.append(gen_[i] + 1)
                keep = ~kill
                if newp:
                    pos = np.vstack([pos[keep]] + [np.array(newp)]); vel = np.vstack([vel[keep], np.array(newv)]); gen_ = np.concatenate([gen_[keep], np.array(newg)])
                crush.append((int(t / period), f, len(k)))
            elif not crush or crush[-1][0] != int(t / period): crush.append((int(t / period), f, 0))
        out.append((pos.copy(), gen_.copy()))
    return out, gaps, crush


def sim_press(name, p):
    cap = p.get('cap', 320); frames, gaps, crush = _press_sim(p['seed'], cap, p.get('speed', 520.0)); n = len(frames)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["hydraulic press", "crush", "multiplying balls", "asmr"])
    bg = make_bg2(p['pal'], grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cx, cy, R = 540, 1000, 440; S = 2 * R + 80
    for (_k, f, kc) in crush: ev.append((f / FPS, 60.0, 0.9))
    last = None
    for f in range(n):
        if f % 4 == 0 and f > 0: ev.append((f / FPS, note(f // 4 % 12 + 2, 261.63), 0.12))
    conf = None; end_f = n - 1
    for fi in range(n):
        ps, gn = frames[fi]; xs, yp, close, hw = gaps[fi]; m = len(ps)
        fr = bg.copy(); y0, y1, x0, x1 = cy - S // 2, cy + S // 2, cx - S // 2, cx + S // 2
        reg = fr[y0:y1, x0:x1]; disc = np.zeros((S, S), np.uint8); cv2.circle(disc, (S // 2, S // 2), R, 255, -1, cv2.LINE_AA)
        reg[:] = np.where(disc[..., None] > 0, (reg * 0.12).astype(np.uint8), reg); fr[y0:y1, x0:x1] = reg
        items = [(ps[i][0] + cx, ps[i][1] + cy, 9, _cfs((gn[i] * 27 + 5) % 180, 200)) for i in range(m)]
        draw_spheres(fr, items, shadow=0.0)
        clip = np.zeros((H, W), np.uint8); cv2.circle(clip, (cx, cy), R + 6, 255, -1)
        layer = fr.copy()
        for xc in xs:
            for sgn in (-1, 1):
                ya = int(cy + sgn * yp); ytop = int(cy + sgn * 480)
                xa, xb = cx + xc - hw, cx + xc + hw
                cv2.rectangle(layer, (xa + hw // 3, min(ya, ytop)), (xb - hw // 3, max(ya, ytop)), (62, 68, 86), -1)
                pa, pb = (ya - 34, ya) if sgn == -1 else (ya, ya + 34)
                cv2.rectangle(layer, (xa, pa), (xb, pb), (82, 88, 104), -1, cv2.LINE_AA)
                for k in range(xa, xb, 24): cv2.line(layer, (k, pa + 2), (k + 12, pb - 2), (60, 210, 255), 5, cv2.LINE_AA)
                cv2.rectangle(layer, (xa, pa), (xb, pb), (190, 196, 210), 2, cv2.LINE_AA)
        fr = np.where(clip[..., None] > 0, layer, fr)
        rim = np.zeros((S, S, 3), np.uint8); cv2.circle(rim, (S // 2, S // 2), R, (235, 240, 255), 4, cv2.LINE_AA)
        fr[y0:y1, x0:x1] = cv2.add(fr[y0:y1, x0:x1], cv2.add(rim, cv2.GaussianBlur(rim, (0, 0), 8)))
        full = m >= cap - 2
        if full and conf is None: conf = Confetti(seed=12); end_f = min(end_f, fi + int(3 * FPS))
        if conf: conf.draw(fr)
        its = _title_items(p, [(f"BALLS: {m}", 540, 1680, 70, (255, 255, 255)), ("MAX!" if full else p['ask'], 540, 1775, 60 if full else 40, (255, 235, 150) if full else (255, 255, 255))])
        if full and p.get('next'): its.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
        if fi >= end_f: break
    _tail(w, ev, meta, name, None)


MECH['press'] = _fx_wrap(sim_press)


# ---- merge: 2048-style ball merging in a glass box
def _merge_sim(seed, tmax=26.0, top=9):
    rng = np.random.RandomState(seed); BW, BH = 720.0, 1000.0
    RAD = [20 * 1.42 ** k for k in range(top + 1)]
    P = []   # [x, y, vx, vy, lvl]
    frames = []; mer = []; best = 0; spawn_t = 0.0; dt = 1 / 30 / 6; step = 0
    for f in range(int(tmax * FPS)):
        for sub in range(6):
            t = (f * 6 + sub) * dt
            if t >= spawn_t and len(P) < 200:
                lv = int(rng.choice([0, 0, 0, 1, 1, 2])); P.append([rng.uniform(-BW / 2 + 60, BW / 2 - 60), -BH / 2 + 40, 0.0, 0.0, lv]); spawn_t = t + 0.11
            for p in P:
                p[3] += 1500 * dt; p[0] += p[2] * dt; p[1] += p[3] * dt
                r = RAD[p[4]]
                if p[0] < -BW / 2 + r: p[0] = -BW / 2 + r; p[2] *= -0.2
                if p[0] > BW / 2 - r: p[0] = BW / 2 - r; p[2] *= -0.2
                if p[1] > BH / 2 - r: p[1] = BH / 2 - r; p[3] *= -0.2; p[2] *= 0.98
            dead = set(); new = []
            for _ in range(2):
                for i in range(len(P)):
                    if i in dead: continue
                    for j in range(i + 1, len(P)):
                        if j in dead: continue
                        a, b = P[i], P[j]; dx, dy = b[0] - a[0], b[1] - a[1]; d = (dx * dx + dy * dy) ** 0.5; rr = RAD[a[4]] + RAD[b[4]]
                        if d < rr and d > 1e-6:
                            if a[4] == b[4] and a[4] < top and d < rr * 0.98:
                                dead.add(i); dead.add(j); new.append([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.0, 0.0, a[4] + 1]); mer.append((f, a[4] + 1)); best = max(best, a[4] + 1); break
                            nx, ny = dx / d, dy / d; o = (rr - d) / 2; ma, mb = RAD[a[4]] ** 2, RAD[b[4]] ** 2; wa, wb = mb / (ma + mb), ma / (ma + mb)
                            a[0] -= nx * o * 2 * wa; a[1] -= ny * o * 2 * wa; b[0] += nx * o * 2 * wb; b[1] += ny * o * 2 * wb
                            rv = (b[2] - a[2]) * nx + (b[3] - a[3]) * ny
                            if rv < 0: a[2] += nx * rv * wa; a[3] += ny * rv * wa; b[2] -= nx * rv * wb; b[3] -= ny * rv * wb
            if dead: P = [p for k, p in enumerate(P) if k not in dead] + new
        frames.append(([(p[0], p[1], p[4]) for p in P], best))
        if best >= top: 
            for _ in range(int(3 * FPS)): frames.append((frames[-1][0], best))
            break
    return frames, mer, RAD


def sim_merge(name, p):
    top = p.get('top', 9); frames, mer, RAD = _merge_sim(p['seed'], top=top); n = len(frames)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["merge", "2048", "ball merge", "asmr"])
    bg = make_bg2(p['pal'], grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cx, cy, BW, BH = 540, 1000, 720, 1000
    for (f, lv) in mer: ev.append((f / FPS, note(lv % 12 + 2, 261.63), 0.2))
    conf = None; end_f = n - 1
    for fi in range(n):
        ps, best = frames[fi]; fr = bg.copy()
        x0, y0 = cx - BW // 2 - 6, cy - BH // 2 - 6
        box = np.zeros((H, W, 3), np.uint8); cv2.rectangle(box, (x0, y0), (x0 + BW + 12, y0 + BH + 12), (235, 240, 255), 4, cv2.LINE_AA)
        fr = cv2.add(fr, cv2.add(box, cv2.GaussianBlur(box, (0, 0), 8)))
        items = [(px + cx, py + cy, RAD[l], _cfs((l * 22 + 10) % 180, 200)) for (px, py, l) in ps]
        draw_spheres(fr, items, shadow=0.0)
        full = best >= top
        if full and conf is None: conf = Confetti(seed=12); end_f = min(end_f, fi + int(3 * FPS))
        if conf: conf.draw(fr)
        its = _title_items(p, [(f"LEVEL: {best + 1}/{top + 1}", 540, 1680, 70, (255, 255, 255)), ("MAX LEVEL!" if full else p['ask'], 540, 1775, 60 if full else 40, (255, 235, 150) if full else (255, 255, 255))])
        if full and p.get('next'): its.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
        if fi >= end_f: break
    _tail(w, ev, meta, name, None)


MECH['merge'] = _fx_wrap(sim_merge)


# ---- tubes: color-sort puzzle solved automatically
def _tubes_solve(seed, ncol=5, cap=4, empty=2):
    import collections
    rng = np.random.RandomState(seed)
    while True:
        pool = [c for c in range(ncol) for _ in range(cap)]; rng.shuffle(pool)
        st = tuple(tuple(pool[i * cap:(i + 1) * cap]) for i in range(ncol)) + tuple(() for _ in range(empty))
        # BFS for shortest solution
        goal = lambda s: all(len(t) == 0 or (len(t) == cap and len(set(t)) == 1) for t in s)
        q = collections.deque([(st, [])]); seen = {st}; sol = None
        while q and len(seen) < 300000:
            s, mv = q.popleft()
            if goal(s): sol = mv; break
            for i in range(len(s)):
                if not s[i]: continue
                top = s[i][-1]; k = 1
                while k < len(s[i]) and s[i][-1 - k] == top: k += 1
                for j in range(len(s)):
                    if i == j or len(s[j]) >= cap or (s[j] and s[j][-1] != top): continue
                    if not s[j] and k == len(s[i]): continue
                    n = min(k, cap - len(s[j]))
                    ns = list(s); ns[i] = s[i][:-n]; ns[j] = s[j] + (top,) * n; ns = tuple(ns)
                    if ns not in seen: seen.add(ns); q.append((ns, mv + [(i, j, n)]))
        if sol and 14 <= len(sol) <= 26: return st, sol


def sim_tubes(name, p):
    st0, sol = _tubes_solve(p['seed'], p.get('ncol', 5), 4, 2); cap = 4
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["color sort", "water sort", "puzzle", "asmr"])
    bg = make_bg2(p['pal'], grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []
    nt = len(st0); TW, TH = 100, 520; gap = 28; x0 = 540 - (nt * TW + (nt - 1) * gap) // 2; ty = 900
    xs = [x0 + i * (TW + gap) + TW // 2 for i in range(nt)]; BH = TH // cap
    hues = p.get('hues', [170, 10, 60, 100, 130, 30, 80])
    def col(c): return _cfs(hues[c], 200)
    state = [list(t) for t in st0]; MV = 24; hold = 20; frames_state = []
    def draw_tube(fr, i, content, lift=0):
        xa = xs[i] - TW // 2; yb = ty + TH - lift
        for k, c in enumerate(content):
            y1 = yb - k * BH; cv2.rectangle(fr, (xa + 6, y1 - BH + 3), (xa + TW - 6, y1 - 3), col(c), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (xa, yb - TH), (xa + TW, yb), (235, 240, 255), 3, cv2.LINE_AA)
    def base(extra=None):
        fr = bg.copy(); lay = np.zeros_like(fr)
        for i in range(nt): draw_tube(lay, i, state[i])
        return lay
    total = len(sol); n_done = 0
    for _ in range(hold): w.write(text_frame(cv2.add(bg, base()), _title_items(p, [("MOVES: 0", 540, 1680, 70, (255, 255, 255)), (p['ask'], 540, 1775, 40, (255, 255, 255))])))
    for mi, (i, j, n) in enumerate(sol):
        c = state[i][-1]; src_top = (xs[i], ty + TH - len(state[i]) * BH); dst_top = (xs[j], ty + TH - (len(state[j]) + n) * BH)
        for f in range(MV):
            u = f / (MV - 1); lay = np.zeros_like(bg)
            tmp = [list(t) for t in state]; tmp[i] = tmp[i][:-n]
            for k in range(nt): draw_tube(lay, k, tmp[k])
            ax, ay = src_top[0] + (dst_top[0] - src_top[0]) * u, src_top[1] + (dst_top[1] - src_top[1]) * u - 260 * np.sin(np.pi * u)
            for q in range(n): cv2.rectangle(lay, (int(ax - TW // 2 + 6), int(ay + q * BH - BH + 3)), (int(ax + TW // 2 - 6), int(ay + q * BH - 3)), col(c), -1, cv2.LINE_AA)
            fr = cv2.add(bg, lay); fr = cv2.add(fr, cv2.GaussianBlur(lay, (0, 0), 6) // 2)
            w.write(text_frame(fr, _title_items(p, [(f"MOVES: {mi + 1}", 540, 1680, 70, (255, 255, 255)), (p['ask'], 540, 1775, 40, (255, 255, 255))])))
        state[i] = state[i][:-n]; state[j] = state[j] + [c] * n
        ev.append(((20 + (mi + 1) * MV) / FPS, note(mi % 12 + 2, 261.63), 0.25))
    conf = Confetti(seed=12)
    for f in range(int(3 * FPS)):
        lay = base(); fr = cv2.add(bg, lay); fr = cv2.add(fr, cv2.GaussianBlur(lay, (0, 0), 6) // 2); conf.draw(fr)
        its = _title_items(p, [("SORTED!", 540, 1680, 80, (255, 235, 150)), (f"{total} moves", 540, 1775, 50, (255, 255, 255))])
        if p.get('next'): its.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
    _tail(w, ev, meta, name, None)


MECH['tubes'] = _fx_wrap(sim_tubes)


# ---- spiral: balls race along a spiral track to the center
def _spiral_sim(seed, nb, turns=4.0, R0=430.0, rin=40.0, tmax=24.0):
    rng = np.random.RandomState(seed)
    # arc length parametrisation
    th = np.linspace(0, turns * 2 * np.pi, 4000); r = R0 - (R0 - rin) * th / th[-1]
    ds = np.hypot(np.diff(r * np.cos(th)), np.diff(r * np.sin(th))); S = np.concatenate([[0], np.cumsum(ds)]); L = S[-1]
    s = np.zeros(nb); v = np.full(nb, 300.0); tgt = np.full(nb, 300.0); done = [None] * nb; frames = []; laps = []
    prev_turn = np.zeros(nb, int); dt = 1 / FPS
    for f in range(int(tmax * FPS)):
        for i in range(nb):
            if done[i] is not None: continue
            if f % 20 == 0: tgt[i] = rng.uniform(170, 470)     # speed bursts and slow-downs
            v[i] += (tgt[i] - v[i]) * 0.08; s[i] += v[i] * dt
            tn = int(np.interp(s[i], S, th) / (2 * np.pi))
            if tn > prev_turn[i]: laps.append((f, i, tn)); prev_turn[i] = tn
            if s[i] >= L: s[i] = L; done[i] = f
        thv = np.interp(s, S, th); rv = R0 - (R0 - rin) * thv / th[-1]
        frames.append((rv * np.cos(thv), rv * np.sin(thv), s / L))
        if all(d is not None for d in done): break
    if any(d is None for d in done): return _spiral_sim(seed + 1, nb, turns, R0, rin, tmax)
    win = int(np.argmin(done)); return frames, laps, win, done, (th, R0, rin)


def sim_spiral(name, p):
    nb = len(p['names']); frames, laps, win, done, (TH, R0, RIN) = _spiral_sim(p['seed'], nb); n = len(frames)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["spiral race", "ball race", "which color wins", "asmr"])
    bg = make_bg2(p['pal'], grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cx, cy = 540, 960
    for (f, i, tn) in laps: ev.append((f / FPS, note((tn * 2 + i) % 12 + 2, 261.63), 0.2))
    ev.append((done[win] / FPS, 60.0, 0.9))
    cols = [_cfs(p['hues'][i], 200) for i in range(nb)]
    tr = np.zeros((H, W, 3), np.uint8); r = R0 - (R0 - RIN) * TH / TH[-1]
    pts = np.stack([cx + r * np.cos(TH), cy + r * np.sin(TH)], 1).astype(np.int32)
    cv2.polylines(tr, [pts.reshape(-1, 1, 2)], False, (200, 120, 255), 12, cv2.LINE_AA)
    glow = cv2.GaussianBlur(tr, (0, 0), 14); trk = cv2.add(tr // 2, glow)
    conf = None; end_f = n - 1; fin_f = done[win]
    for fi in range(n):
        xs, ys, prog = frames[fi]; fr = cv2.add(bg, trk)
        items = [(cx + xs[i], cy + ys[i], 22, cols[i]) for i in range(nb)]
        draw_spheres(fr, items, shadow=0.0)
        lead = int(np.argmax(prog)); fin = fi >= fin_f
        if fin and conf is None: conf = Confetti(seed=12); end_f = min(n - 1, fi + int(3 * FPS))
        if conf: conf.draw(fr)
        txt = f"{p['names'][win]} WINS!" if fin else f"1st: {p['names'][lead]}"
        its = _title_items(p, [(txt, 540, 1700, 70, cols[win] if fin else (255, 255, 255)), (p['ask'], 540, 1790, 40, (255, 255, 255))])
        if fin and p.get('next'): its.append((p['next'], 540, 1850, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
        if fi >= end_f: break
    _tail(w, ev, meta, name, None)


MECH['spiral'] = _fx_wrap(sim_spiral)


# ================================================================ v4: multiplying balls inside a SHAPE (competitor top format)
def _shape_pts(kind, R):
    t = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    if kind == 'heart':
        x = 16 * np.sin(t) ** 3; y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)); s = R / 17.5; return np.stack([x * s, y * s + R * 0.05], 1)
    if kind == 'star':
        k = np.arange(10); a = -np.pi / 2 + k * np.pi / 5; rr = np.where(k % 2 == 0, R, R * 0.46); return np.stack([rr * np.cos(a), rr * np.sin(a) + R * 0.05], 1)
    if kind == 'flower':
        rr = R * (0.62 + 0.38 * np.cos(6 * t)) ; return np.stack([rr * np.cos(t), rr * np.sin(t)], 1)
    if kind == 'clover':
        rr = R * (0.55 + 0.45 * np.abs(np.cos(2 * t))); return np.stack([rr * np.cos(t), rr * np.sin(t)], 1)
    if kind == 'drop':
        rr = R * 0.5 * (1 - np.sin(t)) ; x = R * 0.78 * np.sin(t) * np.cos(t / 2) ** 2 * 1.0; y = -R * np.cos(t) * 0.95 + R * 0.05; return np.stack([x * 1.0, y], 1)
    if kind == 'diamond':
        return np.array([[0, -R], [R * 0.8, 0], [0, R], [-R * 0.8, 0]], float)
    if kind == 'hexagon':
        a = np.arange(6) * np.pi / 3; return np.stack([R * np.cos(a), R * np.sin(a)], 1)
    if kind == 'moon':
        a = np.linspace(-np.pi * 0.85, np.pi * 0.85, 200); outer = np.stack([R * np.cos(a), R * np.sin(a)], 1)
        b = np.linspace(np.pi * 0.7, -np.pi * 0.7, 200); inner = np.stack([R * 0.42 + R * 0.78 * np.cos(b) * 0.9, R * 0.78 * np.sin(b)], 1); return np.vstack([outer, inner])
    return np.stack([R * np.cos(t), R * np.sin(t)], 1)


_EMO = {}


def _emoji_rgba(ch, size):
    from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
    f = _F.truetype('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', 109); im = _I.new('RGBA', (136, 128), (0, 0, 0, 0)); _D.Draw(im).text((0, 0), ch, font=f, embedded_color=True)
    bb = im.getbbox(); im = im.crop(bb); sc = size / max(im.size); im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), _I.LANCZOS); return np.asarray(im)


def _shape_field(kind, R, S):
    if kind.startswith('emo:'):
        im = _emoji_rgba(kind[4:], int(2 * R * 0.98)); h, w_ = im.shape[:2]; rgb = np.zeros((S, S, 3), np.uint8); al = np.zeros((S, S), np.uint8)
        y0, x0 = (S - h) // 2, (S - w_) // 2; rgb[y0:y0 + h, x0:x0 + w_] = im[..., :3]; al[y0:y0 + h, x0:x0 + w_] = im[..., 3]; _EMO[kind] = (rgb, al)
        m = (cv2.GaussianBlur(al, (0, 0), 2.0) > 110).astype(np.uint8) * 255; m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); pts = max(cs, key=cv2.contourArea)[:, 0, :].astype(np.int32)
        ins = cv2.distanceTransform((m > 127).astype(np.uint8), cv2.DIST_L2, 5); out = cv2.distanceTransform((m <= 127).astype(np.uint8), cv2.DIST_L2, 5)
        sdf = cv2.GaussianBlur(ins - out, (0, 0), 2.5); gy, gx = np.gradient(sdf); return m, sdf, gx, gy, pts
    m = np.zeros((S, S), np.uint8); pts = (_shape_pts(kind, R) + S / 2).astype(np.int32); cv2.fillPoly(m, [pts], 255, cv2.LINE_AA)
    ins = cv2.distanceTransform((m > 127).astype(np.uint8), cv2.DIST_L2, 5); out = cv2.distanceTransform((m <= 127).astype(np.uint8), cv2.DIST_L2, 5)
    sdf = cv2.GaussianBlur(ins - out, (0, 0), 2.5); gy, gx = np.gradient(sdf); return m, sdf, gx, gy, pts


def _mshape_sim(seed, kind, cap, speed, tmax=24.0, R=440, S=960, tail=2.6, n0=1):
    rnd = np.random.default_rng(seed); m, sdf, gx, gy, pts = _shape_field(kind, R, S); n = int(tmax * FPS); r0 = 15.0
    cx0 = S // 2; ys, xs = np.where(sdf > 60); k = rnd.integers(len(xs)); pos = np.array([[xs[k] - cx0, ys[k] - cx0]], float)
    if n0 > 1:
        kk = rnd.integers(len(xs), size=n0); pos = np.stack([xs[kk] - cx0, ys[kk] - cx0], 1).astype(float)
    va = rnd.uniform(0, 6.283, len(pos)); vel = np.stack([np.cos(va), np.sin(va)], 1) * speed; cool = np.zeros(len(pos)); out = []; hits = []; full_f = None; sub = 4
    def samp(a, p):
        ix = np.clip((p[:, 0] + cx0).astype(int), 0, S - 1); iy = np.clip((p[:, 1] + cx0).astype(int), 0, S - 1); return a[iy, ix]
    for f in range(n):
        r = max(7.0, r0 - 8.0 * len(pos) / cap)
        for _ in range(sub):
            pos += vel / FPS / sub; cool -= 1.0 / FPS / sub
            d = samp(sdf, pos); o = d < r
            if o.any():
                gxx = samp(gx, pos); gyy = samp(gy, pos); nl = np.hypot(gxx, gyy) + 1e-9
                for i in np.where(o)[0]:
                    nrm = np.array([gxx[i], gyy[i]]) / nl[i]; vn = np.dot(vel[i], nrm)
                    if vn < 0: vel[i] -= 2 * vn * nrm
                    pos[i] += nrm * min(r - d[i] + 0.5, 12); hits.append((f, i, 0))
                    if len(pos) < cap and cool[i] <= 0 and rnd.random() < SPAWN_P:
                        a = rnd.uniform(0, 6.283); pos = np.vstack([pos, pos[i] + nrm * 2 * r]); vel = np.vstack([vel, [np.cos(a) * speed, np.sin(a) * speed]]); cool = np.append(cool, 0.0); cool[i] = 0.12
            if len(pos) > 1:
                dx = pos[:, None, :] - pos[None, :, :]; dd = np.hypot(dx[..., 0], dx[..., 1]) + np.eye(len(pos)) * 1e9; ii, jj = np.where((dd < 2 * r) & (np.arange(len(pos))[:, None] < np.arange(len(pos))[None, :]))
                for a_, b_ in zip(ii, jj):
                    nrm = dx[a_, b_] / dd[a_, b_]; rel = np.dot(vel[a_] - vel[b_], nrm)
                    if rel < 0: vel[a_] -= rel * nrm; vel[b_] += rel * nrm
                    ov = 2 * r - dd[a_, b_]; pos[a_] += nrm * ov / 2; pos[b_] -= nrm * ov / 2
        vel *= (speed / np.maximum(np.hypot(vel[:, 0], vel[:, 1]), 1e-6))[:, None]
        out.append(pos.copy())
        if full_f is None and len(pos) >= cap: full_f = f
        if full_f is not None and f > full_f + int(tail * FPS): break
    return out, hits, full_f, (m, sdf, pts)


def sim_mshape(name, p):
    cap = p.get('cap', 110); seed = p['seed']; kind = p['shape']; R, S = 440, 960
    frames, hits, full_f, (mask, sdf, pts) = _mshape_sim(seed, kind, cap, p.get('speed', 700.0), R=R, S=S); n = len(frames); print('frames', n, 'full', full_f, 'secs', n / FPS, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["multiplying balls", "ball simulation", kind, "wait for the end"])
    bg = make_bg2(p['pal'], grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cx, cy = 540, 960; conf = None; hit_f = {}
    for (f, i, d) in hits: hit_f.setdefault(f, []).append(i)
    for f_, ii in hit_f.items(): ev.append((f_ / FPS, note(len(ev) % 9 + 2, 261.63), 0.35))
    trails = {}; y0, x0 = cy - S // 2, cx - S // 2
    for fi in range(n):
        ps = frames[fi]; m = len(ps); r = max(7.0, 15.0 - 8.0 * m / cap)
        fr = bg.copy(); reg = fr[y0:y0 + S, x0:x0 + S]
        reg[:] = np.where(mask[..., None] > 127, (reg * 0.15).astype(np.uint8), reg)
        lay = np.zeros((S, S, 3), np.uint8); items = []
        for i in range(m):
            hue = (i * 7 + fi * 0.5) % 180; c = _cfs(hue, 190)
            tr = trails.setdefault(i, []); tr.append((ps[i][0] + S // 2, ps[i][1] + S // 2)); trails[i] = tr[-10:]
            for j in range(1, len(trails[i])): cv2.line(lay, tuple(int(v) for v in trails[i][j - 1]), tuple(int(v) for v in trails[i][j]), tuple(int(cc * j / len(trails[i]) * 0.55) for cc in c), max(2, int(r * 1.2 * j / len(trails[i]))), cv2.LINE_AA)
            items.append((ps[i][0] + cx, ps[i][1] + cy, r, c))
        reg[:] = cv2.add(reg, cv2.GaussianBlur(lay, (0, 0), 2)); fr[y0:y0 + S, x0:x0 + S] = reg
        draw_spheres(fr, items, shadow=0.0)
        rim = np.zeros((S, S, 3), np.uint8); hotc = _cfs((fi * 2) % 180, 120); cv2.polylines(rim, [pts], True, hotc, 5, cv2.LINE_AA)
        fr[y0:y0 + S, x0:x0 + S] = cv2.add(fr[y0:y0 + S, x0:x0 + S], cv2.add(rim, cv2.GaussianBlur(rim, (0, 0), 10)))
        done = full_f is not None and fi >= full_f
        if done and conf is None: conf = Confetti(seed=12)
        if conf: conf.draw(fr)
        its = _title_items(p, [(f"BALLS: {m}", 540, 1680, 70, (255, 255, 255)), ("FULL!" if done else p['ask'], 540, 1775, 60 if done else 40, (255, 235, 150) if done else (255, 255, 255))])
        if done and p.get('next'): its.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
    _tail(w, ev, meta, name, (full_f or n - 1) / FPS)


MECH['mshape'] = _fx_wrap(sim_mshape)


# ---------------------------------------------------------------- soft: shiny marble/gold/chrome blobs squeeze through a hole ("X% SOFT")
_soft_cache = {}
YH, PWID, PHT, HWID, HHT = 1250, 400, 100, 150, 38


def _marble_tex():
    if 'tex' not in _soft_cache:
        r = np.random.default_rng(3); n = cv2.resize(r.random((10, 10)).astype(np.float32), (512, 512), interpolation=cv2.INTER_CUBIC)
        n2 = cv2.resize(r.random((24, 24)).astype(np.float32), (512, 512), interpolation=cv2.INTER_CUBIC)
        u = np.linspace(0, 12.0, 512, dtype=np.float32)[None, :] + n * 5 + n2 * 1.5
        v = np.abs(np.sin(u * 1.3 + np.linspace(0, 3, 512, dtype=np.float32)[:, None]))
        _soft_cache['tex'] = np.clip(0.93 - 0.30 * (1 - v) ** 6 - 0.10 * (1 - np.abs(np.sin(u * 3.1 + n2 * 4))) ** 10 - 0.05 * n2, 0.5, 1.0)
    return _soft_cache['tex']


def _soft_bg():
    if 'bg' in _soft_cache: return _soft_cache['bg'].copy()
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]; xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    g = 150 + 80 * (1 - yy) ** 1.2 + 26 * np.exp(-((xx - 0.62 - 0.55 * (yy - 0.25)) / 0.10) ** 2) + 18 * np.exp(-((xx - 0.30 - 0.55 * (yy - 0.25)) / 0.07) ** 2)
    g = g * (1 - 0.25 * np.clip(np.hypot((xx - 0.5) * 1.5, (yy - 0.45)) - 0.45, 0, 1))
    img = np.stack([g, g + 3, g + 8], -1).astype(np.float32); tex = _marble_tex()
    # pedestal body (cylinder)
    X = np.arange(W, dtype=np.float32)[None, :]; Y = np.arange(H, dtype=np.float32)[:, None]
    ux = (X - 540) / PWID; inb = np.abs(ux) <= 1
    ytop = YH + PHT * np.sqrt(np.clip(1 - ux ** 2, 0, 1))
    body = inb & (Y >= ytop)
    shade = 0.50 + 0.50 * np.clip(0.55 - 0.75 * ux + 0.25 * np.sqrt(np.clip(1 - ux ** 2, 0, 1)), 0, 1.2)
    mt = tex[(Y.astype(int) % 512), ((X + 100).astype(int) % 512)]
    col = np.stack([220 * mt, 222 * mt, 228 * mt], -1) * shade[..., None]
    img = np.where(body[..., None], col, img)
    # gold bands
    for off, th in ((130, 26), (300, 12)):
        band = inb & (Y >= ytop + off) & (Y < ytop + off + th)
        gs = np.clip(0.4 + 0.9 * (1 - np.abs(ux + 0.35)) ** 2, 0.25, 1.3)
        gold = np.stack([235 * gs, 190 * gs, 70 * gs], -1) * (0.75 + 0.25 * np.sin((Y - ytop - off) / th * np.pi))[..., None]
        img = np.where(band[..., None], gold, img)
    # top surface
    top = (((X - 540) / PWID) ** 2 + ((Y - YH) / PHT) ** 2) <= 1
    ts = 0.92 + 0.08 * (1 - ux)
    img = np.where(top[..., None], np.stack([236 * ts * mt, 238 * ts * mt, 242 * ts * mt], -1), img)
    img = np.clip(img, 0, 255).astype(np.uint8)
    # hole + rims
    hole = np.zeros((H, W), np.uint8); cv2.ellipse(hole, (540, YH), (HWID, HHT), 0, 0, 360, 255, -1, cv2.LINE_AA)
    dark = np.clip(30 + 25 * (1 - np.linspace(0, 1, H, dtype=np.float32)[:, None] * 0), 0, 255)
    img = np.where(hole[..., None] > 0, np.stack([np.full((H, W), 14), np.full((H, W), 14), np.full((H, W), 18)], -1).astype(np.uint8), img)
    cv2.ellipse(img, (540, YH), (HWID + 8, HHT + 5), 0, 0, 360, (205, 150, 50), 9, cv2.LINE_AA)
    cv2.ellipse(img, (540, YH), (HWID + 8, HHT + 5), 0, 0, 360, (255, 225, 140), 3, cv2.LINE_AA)
    cv2.ellipse(img, (540, YH), (PWID, PHT), 0, 0, 180, (205, 150, 50), 6, cv2.LINE_AA)
    _soft_cache['bg'] = img
    _soft_cache['rim'] = None
    return img.copy()


def _soft_obj(fr, cx, cy, a, b, mat, pe=2.0, clipy=None, rot=0.0):
    a = max(8.0, a); b = max(8.0, b)
    x0, x1 = int(max(0, cx - a - 4)), int(min(W, cx + a + 5)); y0, y1 = int(max(0, cy - b - 4)), int(min(H, cy + b + 5))
    if clipy is not None: y1 = int(min(y1, clipy))
    if x1 <= x0 or y1 <= y0: return
    X = np.arange(x0, x1, dtype=np.float32)[None, :]; Y = np.arange(y0, y1, dtype=np.float32)[:, None]
    ux = (X - cx) / a; uy = (Y - cy) / b; r = np.abs(ux) ** pe + np.abs(uy) ** pe
    rr = np.clip(r, 0, 1); z = np.clip(1 - rr, 0, 1) ** (1 / pe)
    nx = np.sign(ux) * np.abs(ux) ** (pe - 1); ny = np.sign(uy) * np.abs(uy) ** (pe - 1); nz = np.maximum(z, 1e-3) ** (pe - 1)
    nn = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2) + 1e-6; nx, ny, nz = nx / nn, ny / nn, nz / nn
    L = np.array([-0.45, -0.62, 0.64], np.float32); L /= np.linalg.norm(L)
    dif = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1); Hh = L + np.array([0, 0, 1], np.float32); Hh /= np.linalg.norm(Hh)
    nh = np.clip(nx * Hh[0] + ny * Hh[1] + nz * Hh[2], 0, 1)
    rfy = 2 * nz * ny; env = 0.30 + 0.70 / (1 + np.exp(-(-rfy) * 5)); env = env + 0.10 * np.sin(rfy * 7)
    if mat == 'gold':
        tint = np.array([235, 182, 70], np.float32); c = tint[None, None, :] * (0.25 + 0.55 * dif[..., None] + 0.55 * env[..., None] * 0.9) + 255 * (nh ** 60)[..., None] * 0.95
    elif mat == 'chrome':
        tint = np.array([222, 228, 240], np.float32); c = tint[None, None, :] * (0.15 + 0.35 * dif[..., None] + 0.85 * env[..., None]) + 255 * (nh ** 70)[..., None] * 0.9
    elif mat == 'rose':
        tint = np.array([236, 150, 128], np.float32); c = tint[None, None, :] * (0.25 + 0.55 * dif[..., None] + 0.55 * env[..., None] * 0.9) + 255 * (nh ** 60)[..., None] * 0.9
    else:
        tex = _marble_tex(); mt = tex[((Y - cy + 256).astype(int) % 512), ((X - cx + 256).astype(int) % 512)]
        tint = np.array([226, 229, 238], np.float32); c = tint[None, None, :] * (0.22 + 0.80 * dif[..., None]) * mt[..., None] + 255 * (nh ** 40)[..., None] * 0.35 + 22 * env[..., None]
    edge = np.clip((1 - r ** (1 / pe)) * min(a, b) / 2.0, 0, 1)
    c = c * (0.55 + 0.45 * np.clip(z * 3, 0, 1))[..., None]
    reg = fr[y0:y1, x0:x1].astype(np.float32); al = edge[..., None]
    fr[y0:y1, x0:x1] = np.clip(reg * (1 - al) + np.clip(c, 0, 255) * al, 0, 255).astype(np.uint8)


def _sstep(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def sim_soft(name, p):
    soft = p['soft'] / 100.0; objs = p['objs']; passes = soft >= 0.45
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["soft", "squishy", "3d", "satisfying", "asmr", "oddly satisfying", "squeeze"])
    bg = _soft_bg(); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []
    Tf = 0.55; Tsq = 0.28; Tq = 2.7 - 1.5 * soft if passes else 0.0; Tb = 1.25 if not passes else 0.0; Tout = 0.7 if not passes else 0.5
    seg = Tf + Tsq + Tq + Tb + Tout + 0.35; t0 = 0.6
    total = t0 + seg * len(objs) + 1.4; nF = int(total * FPS)
    for fi in range(nF):
        t = fi / FPS; fr = bg.copy(); k = int((t - t0) // seg) if t >= t0 else -1
        if 0 <= k < len(objs):
            o = objs[k]; tl = t - t0 - k * seg; a0, b0, pe, mat = o['a'], o['b'], o.get('pe', 2.0), o['mat']
            cxo = 540.0; clip = YH + HHT * 0.55; cyo = None
            ycon = YH - b0 + 6
            if tl < Tf:
                s = tl / Tf; cyo = -b0 - 60 + (ycon + b0 + 60) * s * s; a, b = a0, b0
                if tl + 1 / FPS >= Tf: ev.append((t + 0.02, note(14 + k, 261.63), 0.30))
            elif tl < Tf + Tsq:
                tau = (tl - Tf) / Tsq; sq = 0.20 * (0.35 + 0.65 * soft) * math.sin(math.pi * tau)
                a, b = a0 * (1 + sq * 0.9), b0 * (1 - sq); cyo = YH + 6 - b
            elif passes and tl < Tf + Tsq + Tq:
                tau = (tl - Tf - Tsq) / Tq; u = _sstep(tau); wv = min(1.0, math.sin(math.pi * u) * 1.7)
                ax = a0 - (a0 - 0.97 * HWID) * wv; ax *= 1 + 0.03 * math.sin(28 * tl) * math.exp(-3 * tau) * 0; b = a0 * b0 / ax
                wob = 1 + 0.025 * math.sin(40 * tau) * wv; a, b = ax * wob, b / wob
                cyo = YH - b + 6 + u * (2 * b + 40)
                if int(tl * 9) != int((tl - 1 / FPS) * 9): ev.append((t, note(3 + int(8 * u), 261.63), 0.07))
                if tau > 0.97: ev.append((t + 0.02, 60.0, 0.8))
            elif not passes and tl < Tf + Tsq + Tb:
                tau = (tl - Tf - Tsq) / Tb; hgt = 330 * (1 - tau) ** 1.6 * abs(math.sin(math.pi * tau * 2.6)); a, b = a0, b0
                cyo = ycon - hgt
                if abs(math.sin(math.pi * tau * 2.6)) < 0.06 and int(tl * 10) != int((tl - 1 / FPS) * 10): ev.append((t, note(12 + k, 261.63), 0.2))
            elif not passes and tl < Tf + Tsq + Tb + Tout:
                tau = (tl - Tf - Tsq - Tb) / Tout; cxo = 540 + (900 * tau * tau); cyo = ycon; a, b = a0, b0; clip = None
            else:
                cyo = None
            if cyo is not None:
                _soft_obj(fr, cxo, cyo, a, b, mat, pe, clipy=clip)
                cv2.ellipse(fr, (540, YH), (HWID + 8, HHT + 5), 0, 0, 180, (205, 150, 50), 9, cv2.LINE_AA)
                cv2.ellipse(fr, (540, YH), (HWID + 8, HHT + 5), 0, 0, 180, (255, 225, 140), 3, cv2.LINE_AA)
        its = [(f"{p['soft']}% SOFT", 540, 330, 130, (28, 28, 36)), (p['ask'], 540, 470, 44, (60, 60, 72))]
        if t > total - 1.3 and p.get('next'): its.append((p['next'], 540, 1800, 36, (40, 40, 52)))
        w.write(text_frame(fr, its))
    _tail(w, ev, meta, name, None)


MECH['soft'] = sim_soft


# ---------------------------------------------------------------- mobj: multiplying balls inside an OBJECT (emoji), then a mosaic wave reveals the picture
def sim_mobj(name, p):
    cap = p.get('cap', 260); kind = 'emo:' + p['emoji']; R, S = 440, 960
    frames, hits, full_f, (mask, sdf, pts) = _mshape_sim(p['seed'], kind, cap, p.get('speed', 520.0), R=R, S=S, tail=3.4, n0=p.get('n0', 1)); n = len(frames); print('frames', n, 'full', full_f, 'secs', n / FPS, flush=True)
    rgb, al = _EMO[kind]; meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["multiplying balls", "mosaic", "ball simulation", "wait for the end", p['label'].lower()])
    bg = make_bg2(p.get('pal', 'black'), grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; cx, cy = 540, 960; conf = None; y0, x0 = cy - S // 2, cx - S // 2; hit_f = {}
    for (f, i, d) in hits: hit_f.setdefault(f, []).append(i)
    for f_, ii in hit_f.items(): ev.append((f_ / FPS, note(len(ev) % 9 + 2, 261.63), 0.35))
    trails = {}; WAVE = 2.0 * FPS
    for fi in range(n):
        ps = frames[fi]; m = len(ps); r = max(7.0, 15.0 - 8.0 * m / cap)
        q = 0.0 if full_f is None or fi < full_f else min(1.0, (fi - full_f) / WAVE)
        fr = bg.copy(); reg = fr[y0:y0 + S, x0:x0 + S]
        reg[:] = np.where(mask[..., None] > 127, (reg * 0.15).astype(np.uint8), reg)
        if q > 0:
            a_ = (np.clip((q - 0.35) / 0.65, 0, 1) * 0.85 * (al.astype(np.float32) / 255))[..., None]; reg[:] = np.clip(reg * (1 - a_) + rgb * a_, 0, 255).astype(np.uint8)
        if p.get('teaser') and fi < 16:
            a_ = ((1 - fi / 16.0) * (al.astype(np.float32) / 255))[..., None]; reg[:] = np.clip(reg * (1 - a_) + rgb * a_, 0, 255).astype(np.uint8)
        lay = np.zeros((S, S, 3), np.uint8); items = []
        for i in range(m):
            hue = (i * 7 + fi * 0.5) % 180; c = _cfs(hue, 190); px, py = ps[i][0] + S // 2, ps[i][1] + S // 2; rr_ = r
            if q > 0:
                front = (q * 1.5 - 0.25) * 1.4 * S; proj = (px + py) - 0.2 * S
                if proj < front:
                    ix, iy = int(np.clip(px, 0, S - 1)), int(np.clip(py, 0, S - 1)); c = tuple(int(v) for v in rgb[iy, ix]) if al[iy, ix] > 60 else c; rr_ = r + min(10.0, (front - proj) / 40.0)
            tr = trails.setdefault(i, []); tr.append((px, py)); trails[i] = tr[-10:]
            if q == 0:
                for j in range(1, len(trails[i])): cv2.line(lay, tuple(int(v) for v in trails[i][j - 1]), tuple(int(v) for v in trails[i][j]), tuple(int(cc * j / len(trails[i]) * 0.55) for cc in c), max(2, int(r * 1.2 * j / len(trails[i]))), cv2.LINE_AA)
            items.append((ps[i][0] + cx, ps[i][1] + cy, rr_, c))
        reg[:] = cv2.add(reg, cv2.GaussianBlur(lay, (0, 0), 2)); fr[y0:y0 + S, x0:x0 + S] = reg
        draw_spheres(fr, items, shadow=0.0)
        rim = np.zeros((S, S, 3), np.uint8); cv2.polylines(rim, [pts.reshape(-1, 1, 2)], True, _cfs((fi * 2) % 180, 120), 5, cv2.LINE_AA)
        fr[y0:y0 + S, x0:x0 + S] = cv2.add(fr[y0:y0 + S, x0:x0 + S], cv2.add(rim, cv2.GaussianBlur(rim, (0, 0), 10)))
        if p.get('bar'):
            frac = min(1.0, m / cap); bx0, bx1, by = 140, 940, 345
            cv2.rectangle(fr, (bx0, by - 16), (bx1, by + 16), (40, 44, 70), -1, cv2.LINE_AA)
            cv2.rectangle(fr, (bx0, by - 16), (int(bx0 + (bx1 - bx0) * frac), by + 16), _cfs(int(20 + 90 * frac), 200), -1, cv2.LINE_AA)
            cv2.rectangle(fr, (bx0, by - 16), (bx1, by + 16), (230, 235, 255), 2, cv2.LINE_AA)
        done = q >= 1.0
        if q > 0.6 and conf is None: conf = Confetti(seed=12)
        if conf: conf.draw(fr)
        top = p['q']; its = [(top, 540, 170, int(min(56, 1000 / (0.64 * len(top)))), (255, 255, 255)), (("Wait for the mosaic wave!" if fi >= 16 or not p.get('teaser') else "Can they fill it?") if not done else p['reveal'], 540, 262, 40 if not done else 52, (255, 235, 150))]
        its += [((f"FILLED {int(100 * min(1.0, m / cap))}%" if p.get('bar') else f"BALLS: {m}"), 540, 1680, 70, (255, 255, 255)), (p['ask'] if not done else "Comment what is next!", 540, 1775, 40, (255, 255, 255))]
        if done and p.get('next'): its.append((p['next'], 540, 1845, 32, (255, 255, 255, 220)))
        w.write(text_frame(fr, its))
    _tail(w, ev, meta, name, (full_f or n - 1) / FPS)


MECH['mobj'] = _fx_wrap(sim_mobj)


# ---------------------------------------------------------------- boss: one giant ball vs 100 tiny balls (instant action from frame 0)
def _boss_sim(seed, nt=100, hp0=70, pk=0.45, pd=0.30, R=430.0, tmax=13.0):
    rnd = np.random.default_rng(seed); sub = 3; dt = 1.0 / (FPS * sub)
    ang = rnd.uniform(0, 6.283, nt); rad = R * 0.85 * np.sqrt(rnd.uniform(0, 1, nt)); tp = np.stack([rad * np.cos(ang), rad * np.sin(ang)], 1)
    va = rnd.uniform(0, 6.283, nt); tv = np.stack([np.cos(va), np.sin(va)], 1) * 380.0; alive = np.ones(nt, bool)
    bp = np.array([-250.0, 200.0]); ba = rnd.uniform(0, 6.283); bv = np.array([math.cos(ba), math.sin(ba)]) * 520.0; hp = hp0
    frames = []; hits = []; t = 0.0; rt = 12.0; cool = np.zeros(nt)
    while True:
        evs = []
        for _ in range(sub):
            rb = 40 + 70.0 * max(hp, 0) / hp0
            idx = np.where(alive)[0]
            if len(idx):  # boss gently homes on the nearest tiny ball
                d = tp[idx] - bp; j = idx[np.argmin((d ** 2).sum(1))]; want = tp[j] - bp; wl = math.hypot(*want) or 1
                a0 = math.atan2(bv[1], bv[0]); a1 = math.atan2(want[1], want[0]); da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
                a0 += max(-1.3 * dt, min(1.3 * dt, da)); bv = np.array([math.cos(a0), math.sin(a0)]) * 520.0
            bp = bp + bv * dt
            dl = math.hypot(*bp)
            if dl > R - rb: n_ = bp / dl; bp = n_ * (R - rb); bv = bv - 2 * (bv @ n_) * n_
            tp[idx] += tv[idx] * dt
            dd = np.hypot(tp[:, 0], tp[:, 1])
            out = alive & (dd > R - 12)
            for i in np.where(out)[0]:
                n_ = tp[i] / dd[i]; tp[i] = n_ * (R - 12); tv[i] = tv[i] - 2 * (tv[i] @ n_) * n_
            cool = np.maximum(cool - dt, 0)
            dist = np.hypot(tp[:, 0] - bp[0], tp[:, 1] - bp[1])
            for i in np.where(alive & (dist < rb + 12) & (cool <= 0))[0]:
                evs.append((float(tp[i, 0]), float(tp[i, 1])))
                if rnd.uniform() < pd: hp -= 1
                if rnd.uniform() < pk: alive[i] = False
                else:
                    n_ = (tp[i] - bp) / (dist[i] or 1); tv[i] = n_ * 380.0; tp[i] = bp + n_ * (rb + 14); cool[i] = 0.25
            t += dt
            if hp <= 0 or not alive.any(): break
        frames.append((bp.copy(), 40 + 70.0 * max(hp, 0) / hp0, max(hp, 0), tp[alive].copy(), evs, t))
        if hp <= 0 or not alive.any() or t > tmax: break
    boss_wins = (hp > 0 and not alive.any()) or (hp > 0 and alive.sum() * 1.0 / nt < hp * 1.0 / hp0 and t > tmax)
    return frames, boss_wins, int(alive.sum()), max(hp, 0)


def sim_boss(name, p):
    nt = p.get('nt', 100); hp0 = p.get('hp', 70); seed = p['seed']
    while True:
        frames, bw, left, hpl = _boss_sim(seed, nt, hp0)
        secs = len(frames) / FPS
        close = (left <= 10 if not bw else hpl <= 10)
        if 9.0 <= secs <= 14.0 and close and (p.get('winner') in (None, 'boss' if bw else 'balls')): break
        seed += 1
        if seed - p['seed'] > 4000: break
    print('seed', seed, 'secs', secs, 'boss_wins', bw, 'left', left, 'hp', hpl, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["boss ball", "ball battle", "100 balls", "who wins"])
    bg = make_bg2('black', grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); C = (540, 1010); R = 430.0; ev = []; sparks = []; rnd = random.Random(4); first = None; last = None
    kk = 0
    for fi, (bp, br, hp, tp, evs, t) in enumerate(frames):
        fr = bg.copy(); lay = np.zeros((H, W, 3), np.uint8)
        cv2.circle(fr, C, int(R), (0, 0, 0), -1, cv2.LINE_AA)
        cv2.circle(lay, C, int(R + 6), _cfs((fi * 2) % 180, 140), 6, cv2.LINE_AA)
        fr = cv2.add(fr, cv2.add(lay, cv2.GaussianBlur(lay, (0, 0), 10)))
        items = []
        for k_, (x, y) in enumerate(tp): items.append((C[0] + x, C[1] + y, 12, _cfs((k_ * 11 + fi) % 180, 190)))
        items.append((C[0] + bp[0], C[1] + bp[1], br, (235, 50, 60)))
        draw_spheres(fr, items, shadow=0.0)
        bx, by = int(C[0] + bp[0]), int(C[1] + bp[1]); e = br * 0.34
        for s_ in (-1, 1):
            cv2.circle(fr, (int(bx + s_ * e), int(by - br * 0.1)), int(br * 0.2), (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(fr, (int(bx + s_ * e), int(by - br * 0.06)), int(br * 0.09), (20, 10, 20), -1, cv2.LINE_AA)
            cv2.line(fr, (int(bx + s_ * e * 1.7), int(by - br * 0.42 + s_ * 0)), (int(bx + s_ * e * 0.35), int(by - br * 0.27)), (30, 10, 20), max(3, int(br * 0.07)), cv2.LINE_AA)
        for (x, y) in evs:
            sparks.extend([[C[0] + x, C[1] + y, rnd.uniform(-380, 380), rnd.uniform(-380, 380), 1.0] for _ in range(6)])
            ev.append((t, note(kk % 10 + 2, 261.63), 0.22)); kk += 1
        for q_ in sparks:
            q_[0] += q_[2] / FPS; q_[1] += q_[3] / FPS; q_[4] -= 0.07
            if q_[4] > 0: cv2.circle(fr, (int(q_[0]), int(q_[1])), 4, (255, 255, 255), -1, cv2.LINE_AA)
        sparks = [q_ for q_ in sparks if q_[4] > 0]
        frac = hp / float(hp0); bx0, bx1, by0 = 140, 940, 345
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (40, 44, 70), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (int(bx0 + (bx1 - bx0) * frac), by0 + 16), (235, 50, 60), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (230, 235, 255), 2, cv2.LINE_AA)
        its = [("ONE BOSS vs 100 BALLS", 540, 220, 70, (255, 255, 255)), ("Who wins? Stay to the end!", 540, 285, 40, (255, 220, 120)),
               (f"BOSS HP: {hp}", 540, 1620, 80, (255, 110, 120)), (f"BALLS LEFT: {len(tp)}", 540, 1725, 56, (255, 255, 255)), ("Comment: BOSS or BALLS?", 540, 1815, 40, (255, 255, 255))]
        img = text_frame(fr, its); first = img if first is None else first; last = img; w.write(img)
    msg = "THE BOSS WINS!" if bw else "THE BALLS WIN!"
    for j in range(45):
        fr = np.array(last).copy(); fr = (fr * (0.55 if j > 3 else 1.0)).astype(np.uint8)
        w.write(text_frame(fr, [(msg, 540, 960, 120 if bw else 130, (90, 255, 160) if not bw else (255, 90, 100)), ("Follow for the next battle!", 540, 1110, 48, (255, 220, 120))]))
    for j in range(1, 10): w.write(cv2.addWeighted(last, 1 - j / 10.0, first, j / 10.0, 0))
    tot = len(frames) + 45 + 9
    ev += [(len(frames) / FPS + q * 0.05, 400 + q * 70, 0.5) for q in range(8)]
    _tail(w, ev, meta, name, (len(frames) + 2) / FPS)


MECH['boss'] = sim_boss


# ---------------------------------------------------------------- mixer: hundreds of balls, a spinning arm blends the colour bands
def sim_mixer(name, p):
    from scipy.spatial import cKDTree
    n = p.get('n', 340); r = 13.0; R = 430.0; C = (540, 1010); rng = np.random.default_rng(p['seed']); K = 3
    cols_h = p.get('hues', [95, 15, 150]); omega = p.get('omega', 2.2); g = 1000.0
    cnt = int(math.ceil(n / 1.0)); xs = []; ys = []
    yy = R * 0.88
    while len(xs) < n:   # fill the lower part of the circle with a jittered grid
        for gy in np.arange(yy, -R * 0.2, -2 * r * 0.92):
            half = math.sqrt(max((R - r) ** 2 - gy ** 2, 1)) - r
            for gx in np.arange(-half, half, 2 * r * 0.98):
                xs.append(gx + rng.uniform(-1, 1)); ys.append(gy + rng.uniform(-1, 1))
                if len(xs) >= n: break
            if len(xs) >= n: break
        break
    n = len(xs); pos = np.stack([xs, ys], 1).astype(float); vel = np.zeros((n, 2))
    band = np.clip(((pos[:, 0] + R) / (2 * R) * K).astype(int), 0, K - 1); ccol = [_cfs(cols_h[b], 200) for b in band]
    sub = 5; dt = 1.0 / (FPS * sub); ang = 0.3; Lb = R * p.get('arm', 0.66); th = 22.0; NA = p.get('arms', 3)

    def step():
        nonlocal pos, vel, ang
        vel[:, 1] += g * dt; pos += vel * dt; ang += omega * dt
        d = np.hypot(pos[:, 0], pos[:, 1]); o = d > R - r
        if o.any():
            nn = pos[o] / d[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True); vel[o] -= 1.3 * np.maximum(vn, 0) * nn
        for k_ in range(NA):
            aa = ang + 2 * math.pi * k_ / NA; a = np.array([math.cos(aa), math.sin(aa)]); t_ = np.clip(pos @ a, 0, Lb); cp = a[None, :] * t_[:, None]; dv = pos - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); hit = dl < r + th / 2
            if hit.any():
                nn = dv[hit] / np.maximum(dl[hit, None], 1e-6); pos[hit] = cp[hit] + nn * (r + th / 2)
                vb = omega * np.stack([-pos[hit, 1], pos[hit, 0]], 1) * 0.6; sp_ = np.hypot(vb[:, 0], vb[:, 1]); vb = vb * np.minimum(1.0, 380.0 / np.maximum(sp_, 1e-6))[:, None]; vel[hit] = 0.3 * vel[hit] + 0.7 * vb
        for _ in range(2):
            pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
            if len(pr):
                i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
                np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
                rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0) * 0.55
                np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn)
        vel *= 0.9993

    def mixed():
        pr = cKDTree(pos).query_pairs(2.5 * r, output_type='ndarray')
        if not len(pr): return 0.0
        diff = (band[pr[:, 0]] != band[pr[:, 1]]).mean(); return float(min(1.0, diff / (1 - 1.0 / K)))
    for _ in range(40): step()
    pos0 = pos.copy(); m0 = mixed(); frames = []; mv = []; tmax = p.get('tmax', 12.0)
    for fi in range(int(tmax * FPS)):
        for _ in range(sub): step()
        m = mixed(); mv.append(m); frames.append((pos.copy(), ang))
        if fi > 60 and m >= 0.97: break
    base = m0; mx = [min(1.0, max(0.0, (x - base) / (0.97 - base))) for x in mv]
    for q_ in range(1, 31):
        if len(mx) - q_ >= 0: mx[-q_] = mx[-q_] + (1.0 - mx[-q_]) * (1 - (q_ - 1) / 30.0)
    print('frames', len(frames), 'secs', len(frames) / FPS, 'mix0', round(m0, 2), 'mixend', round(mv[-1], 2), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["color mixing", "satisfying mixer", "balls", "ball simulation"])
    bg = make_bg2('black', grain=1.5); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; first = None; last = None; steps = 0
    for fi, (ps, an) in enumerate(frames):
        fr = bg.copy(); lay = np.zeros((H, W, 3), np.uint8)
        cv2.circle(fr, C, int(R), (6, 6, 12), -1, cv2.LINE_AA); cv2.circle(lay, C, int(R + 6), _cfs((fi * 2) % 180, 120), 6, cv2.LINE_AA)
        fr = cv2.add(fr, cv2.add(lay, cv2.GaussianBlur(lay, (0, 0), 10)))
        draw_spheres(fr, [(C[0] + x, C[1] + y, r, ccol[k]) for k, (x, y) in enumerate(ps)], shadow=0.0)
        for k_ in range(NA):
            aa = an + 2 * math.pi * k_ / NA; p2 = (int(C[0] + math.cos(aa) * Lb), int(C[1] + math.sin(aa) * Lb))
            cv2.line(fr, C, p2, (70, 74, 96), int(th), cv2.LINE_AA); cv2.line(fr, C, p2, (200, 205, 225), 3, cv2.LINE_AA); cv2.circle(fr, p2, int(th / 2), (200, 205, 225), -1, cv2.LINE_AA)
        cv2.circle(fr, C, 30, (200, 205, 225), -1, cv2.LINE_AA); cv2.circle(fr, C, 14, (60, 64, 90), -1, cv2.LINE_AA)
        frac = mx[fi]; bx0, bx1, by0 = 140, 940, 345
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (40, 44, 70), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (int(bx0 + (bx1 - bx0) * frac), by0 + 16), _cfs(int(20 + 90 * frac), 200), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (230, 235, 255), 2, cv2.LINE_AA)
        its = [(p.get('title', "WILL THEY MIX?"), 540, 220, 76, (255, 255, 255)), (p.get('sub', "3 colors. 1 spinning wheel."), 540, 285, 40, (255, 220, 120)),
               (f"MIXED {int(100 * frac)}%", 540, 1620, 90, (255, 255, 255)), ("Guess the time before the end!", 540, 1725, 42, (255, 255, 255))]
        img = text_frame(fr, its); first = img if first is None else first; last = img; w.write(img)
        for lv in range(1, 10):
            if fi > 0 and mx[fi - 1] < lv / 10.0 <= frac: ev.append((fi / FPS, note(lv + 1, 261.63), 0.5))
    for j in range(45):
        fr = (np.array(last) * (0.55 if j > 3 else 1.0)).astype(np.uint8)
        w.write(text_frame(fr, [("PERFECT MIX!", 540, 960, 130, (90, 255, 160)), ("Follow for the next one!", 540, 1110, 48, (255, 220, 120))]))
    for j in range(1, 10): w.write(cv2.addWeighted(last, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(len(frames) / FPS + q * 0.05, 400 + q * 70, 0.5) for q in range(8)]
    _tail(w, ev, meta, name, (len(frames) + 2) / FPS)


MECH['mixer'] = sim_mixer


# ---------------------------------------------------------------- crusher: a machine hits balls, every hit splits the ball -> thousands, colour waves
def sim_crusher(name, p):
    from scipy.spatial import cKDTree
    r = p.get('r', 9.0); R = 430.0; C = (540, 1010); rng = np.random.default_rng(p['seed']); cap = p.get('cap', 1300); spd = p.get("spd", 430.0)
    hues = p.get('hues', [105, 25, 150, 60, 0, 120]); omega = p.get('omega', 1.5); NA = p.get('arms', 2); Lb = R * 0.8; th = 20.0
    pos = rng.uniform(-150, 150, (5, 2)); va = rng.uniform(0, 6.283, 5); vel = np.stack([np.cos(va), np.sin(va)], 1) * spd; cool = np.zeros(5); grp = np.zeros(5, int)
    sub = 4; dt = 1.0 / (FPS * sub); ang = 0.4; t = 0.0; tmax = p.get('tmax', 24.0); wave = p.get('wave', 3.5); frames = []; evs = []

    def step():
        nonlocal pos, vel, cool, grp, ang, t
        pos = pos + vel * dt; ang += omega * dt; t += dt; cool = np.maximum(cool - dt, 0)
        d = np.hypot(pos[:, 0], pos[:, 1]); o = d > R - r
        if o.any():
            nn = pos[o] / d[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True); vel[o] -= 2.0 * np.maximum(vn, 0) * nn
        born = []
        for k_ in range(NA):
            aa = ang + 2 * math.pi * k_ / NA; a = np.array([math.cos(aa), math.sin(aa)]); t_ = np.clip(pos @ a, -Lb, Lb); cp = a[None, :] * t_[:, None]; dv = pos - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); hit = dl < r + th / 2
            if hit.any():
                nn = dv[hit] / np.maximum(dl[hit, None], 1e-6); pos[hit] = cp[hit] + nn * (r + th / 2 + 1)
                vb = omega * np.stack([-pos[hit, 1], pos[hit, 0]], 1); ra = rng.uniform(-1.2, 1.2, len(nn)); c_, s_ = np.cos(ra), np.sin(ra)
                nr = np.stack([nn[:, 0] * c_ - nn[:, 1] * s_, nn[:, 0] * s_ + nn[:, 1] * c_], 1); vel[hit] = nr * spd + 0.15 * vb
                for i in np.where(hit)[0] if False else np.where(np.isin(np.arange(len(pos)), np.where(hit)[0]))[0]:
                    if cool[i] <= 0 and len(pos) + len(born) < cap: born.append(i); cool[i] = 0.12
        if born:
            bi = np.array(born); ang2 = rng.uniform(0, 6.283, len(bi)); nv = np.stack([np.cos(ang2), np.sin(ang2)], 1) * spd
            pos = np.vstack([pos, pos[bi] + nv * 0.02 * 0 + rng.uniform(-2, 2, (len(bi), 2))]); vel = np.vstack([vel, nv]); cool = np.concatenate([cool, np.full(len(bi), 0.12)]); grp = np.concatenate([grp, np.full(len(bi), int(t / wave) % len(hues))])
            evs.extend([t] * len(bi))
        pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
        if len(pr):
            i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
            np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
            rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0) * 1.0
            np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn)
        sp = np.hypot(vel[:, 0], vel[:, 1]); vel *= (spd / np.maximum(sp, 1.0))[:, None] ** 0.08

    full_at = None
    while t < tmax:
        for _ in range(sub): step()
        frames.append((pos.copy(), grp.copy(), ang, len(pos), t))
        if len(pos) >= cap and full_at is None: full_at = len(frames)
        if full_at is not None and len(frames) - full_at > 45: break
    print('frames', len(frames), 'secs', len(frames) / FPS, 'balls', len(pos), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["ball crusher", "multiplying balls", "every hit splits", "thousands of balls"])
    bg = np.zeros((H, W, 3), np.uint8); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; first = None; last = None
    et = np.array(evs); 
    for q_ in range(0, len(et), 3):
        ev.append((float(et[q_]), note(min(14, 2 + int(len(et[:q_]) ** 0.5 / 4)), 261.63), 0.3))
    for fi, (ps, gp, an, nb, tt) in enumerate(frames):
        fr = bg.copy(); cv2.circle(fr, C, int(R), (5, 5, 10), -1, cv2.LINE_AA); cv2.circle(fr, C, int(R + 3), (235, 235, 245), 3, cv2.LINE_AA)
        # newest balls wave: balls of the current group get the group colour, older keep theirs
        items = [(C[0] + x, C[1] + y, r, _cfs(hues[g], 215, 255)) for (x, y), g in zip(ps, gp)]
        draw_spheres(fr, items, shadow=0.0)
        for k_ in range(NA):
            aa = an + 2 * math.pi * k_ / NA; p1 = (int(C[0] - math.cos(aa) * Lb), int(C[1] - math.sin(aa) * Lb)); p2 = (int(C[0] + math.cos(aa) * Lb), int(C[1] + math.sin(aa) * Lb))
        for k_ in range(NA):
            aa = an + 2 * math.pi * k_ / NA; a_ = (math.cos(aa), math.sin(aa)); p1 = (int(C[0] - a_[0] * Lb), int(C[1] - a_[1] * Lb)); p2 = (int(C[0] + a_[0] * Lb), int(C[1] + a_[1] * Lb))
            cv2.line(fr, p1, p2, (90, 94, 112), int(th), cv2.LINE_AA); cv2.line(fr, p1, p2, (190, 195, 210), 3, cv2.LINE_AA)
        cv2.circle(fr, C, 34, (190, 195, 210), -1, cv2.LINE_AA); cv2.circle(fr, C, 16, (60, 64, 90), -1, cv2.LINE_AA)
        frac = min(1.0, nb / cap); bx0, bx1, by0 = 140, 940, 345
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (40, 44, 70), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (int(bx0 + (bx1 - bx0) * frac), by0 + 16), _cfs(int(20 + 90 * frac), 200), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (230, 235, 255), 2, cv2.LINE_AA)
        its = [(p.get('title', "EVERY HIT = 2 BALLS"), 540, 220, 72, (255, 255, 255)), (p.get('sub', "How many balls at the end?"), 540, 285, 40, (255, 220, 120)),
               (f"BALLS: {nb}", 540, 1620, 96, (255, 255, 255)), ("Guess the final number!", 540, 1725, 42, (255, 255, 255))]
        img = text_frame(fr, its); first = img if first is None else first; last = img; w.write(img)
    for j in range(36):
        fr = (np.array(last) * (0.6 if j > 3 else 1.0)).astype(np.uint8)
        w.write(text_frame(fr, [(f"{len(pos)} BALLS!", 540, 960, 140, (90, 255, 160)), ("Follow for the next one!", 540, 1110, 48, (255, 220, 120))]))
    for j in range(1, 10): w.write(cv2.addWeighted(last, 1 - j / 10.0, first, j / 10.0, 0))
    ev += [(len(frames) / FPS + q * 0.05, 400 + q * 70, 0.5) for q in range(8)]
    _tail(w, ev, meta, name, (len(frames) + 2) / FPS)


MECH['crusher'] = sim_crusher


# ---------------------------------------------------------------- crusher2: thousands of balls, colour blobs, frame + arms, zoom finale
def sim_crusher2(name, p):
    from scipy.spatial import cKDTree
    r = p.get('r', 7.5); R = 430.0; C = (540, 1010); rng = np.random.default_rng(p['seed']); cap = p.get('cap', 2400); spd = p.get('spd', 420.0)
    hues = p.get('hues', [105, 22, 150, 60, 0, 125, 95, 15]); omega = p.get('omega', 1.3); NA = p.get('arms', 3); Lb = R * 0.82; th = 20.0; FH = 150.0; cd = p.get('cd', 0.18)
    pos = rng.uniform(-120, 120, (5, 2)); va = rng.uniform(0, 6.283, 5); vel = np.stack([np.cos(va), np.sin(va)], 1) * spd; cool = np.zeros(5); grp = np.zeros(5, int)
    sub = 4; dt = 1.0 / (FPS * sub); ang = 0.4; fph = 0.2; t = 0.0; tmax = p.get('tmax', 30.0); wave = p.get('wave', 4.0); frames = []; evs = []

    def segs():
        s = []
        for k_ in range(NA):
            aa = ang + 2 * math.pi * k_ / NA; u = np.array([math.cos(aa), math.sin(aa)]); s.append((u * (FH * 1.5), u * Lb))
        cs = [FH * math.sqrt(2) * np.array([math.cos(fph + math.pi / 4 + k_ * math.pi / 2), math.sin(fph + math.pi / 4 + k_ * math.pi / 2)]) for k_ in range(4)]
        for k_ in range(4): s.append((cs[k_], cs[(k_ + 1) % 4]))
        return s

    def step():
        nonlocal pos, vel, cool, grp, ang, fph, t
        pos = pos + vel * dt; ang += omega * dt; fph -= omega * 0.7 * dt; t += dt; cool = np.maximum(cool - dt, 0)
        d = np.hypot(pos[:, 0], pos[:, 1]); o = d > R - r
        if o.any():
            nn = pos[o] / d[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True); vel[o] -= 2.0 * np.maximum(vn, 0) * nn
        hitall = np.zeros(len(pos), bool)
        for (a, b) in segs():
            ab = b - a; tt = np.clip(((pos - a) @ ab) / (ab @ ab), 0, 1); cp = a[None, :] + tt[:, None] * ab[None, :]; dv = pos - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); hit = dl < r + th / 2
            if hit.any():
                nn = dv[hit] / np.maximum(dl[hit, None], 1e-6); pos[hit] = cp[hit] + nn * (r + th / 2 + 1)
                ra = rng.uniform(-1.0, 1.0, len(nn)); c_, s_ = np.cos(ra), np.sin(ra); nr = np.stack([nn[:, 0] * c_ - nn[:, 1] * s_, nn[:, 0] * s_ + nn[:, 1] * c_], 1)
                vel[hit] = nr * spd; hitall |= hit
        cand = np.where(hitall & (cool <= 0))[0]; room = cap - len(pos)
        if len(cand) and room > 0:
            bi = cand[:room]; cool[bi] = cd; ang2 = rng.uniform(0, 6.283, len(bi)); nv = np.stack([np.cos(ang2), np.sin(ang2)], 1) * spd
            ng = np.where(rng.uniform(size=len(bi)) < 0.9, grp[bi], int(t / wave) % len(hues))
            pos = np.vstack([pos, pos[bi] + rng.uniform(-2, 2, (len(bi), 2))]); vel = np.vstack([vel, nv]); cool = np.concatenate([cool, np.full(len(bi), cd)]); grp = np.concatenate([grp, ng])
            evs.extend([t] * len(bi))
        pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
        if len(pr):
            i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
            np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
            rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0)
            np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn)
        sp = np.hypot(vel[:, 0], vel[:, 1]); vel *= (spd / np.maximum(sp, 1.0))[:, None] ** 0.08

    full_at = None
    while t < tmax:
        for _ in range(sub): step()
        frames.append((pos.copy(), grp.copy(), ang, fph, len(pos)))
        if len(pos) >= cap and full_at is None: full_at = len(frames)
        if full_at is not None and len(frames) - full_at > 40: break
    nf = len(pos); print('frames', len(frames), 'secs', len(frames) / FPS, 'balls', nf, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["ball crusher", "multiplying balls", "every hit splits", "thousands of balls", "satisfying"])
    bg = np.zeros((H, W, 3), np.uint8); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; first = None; last = None
    et = np.array(evs)
    for q_ in range(0, len(et), 4): ev.append((float(et[q_]), note(min(16, 2 + int(math.sqrt(q_) / 3)), 261.63), 0.28))
    ZF = 60
    def render(fi, zoom=1.0, fin=False):
        ps, gp, an, fp, nb = frames[min(fi, len(frames) - 1)]
        fr = bg.copy(); cv2.circle(fr, C, int(R), (5, 5, 10), -1, cv2.LINE_AA); cv2.circle(fr, C, int(R + 3), (235, 235, 245), 3, cv2.LINE_AA)
        draw_spheres(fr, [(C[0] + x, C[1] + y, r, _cfs(hues[g], 215, 255)) for (x, y), g in zip(ps, gp)], shadow=0.0)
        for (a, b) in [(sg[0], sg[1]) for sg in _segs_for(an, fp)]:
            cv2.line(fr, (int(C[0] + a[0]), int(C[1] + a[1])), (int(C[0] + b[0]), int(C[1] + b[1])), (95, 99, 118), int(th), cv2.LINE_AA)
            cv2.line(fr, (int(C[0] + a[0]), int(C[1] + a[1])), (int(C[0] + b[0]), int(C[1] + b[1])), (195, 200, 215), 3, cv2.LINE_AA)
        cv2.circle(fr, C, 22, (195, 200, 215), -1, cv2.LINE_AA); cv2.circle(fr, C, 9, (60, 64, 90), -1, cv2.LINE_AA)
        if zoom != 1.0:
            M = np.float32([[zoom, 0, C[0] - zoom * C[0]], [0, zoom, C[1] - zoom * C[1]]]); fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR)
        frac = min(1.0, nb / cap); bx0, bx1, by0 = 140, 940, 345
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (40, 44, 70), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (int(bx0 + (bx1 - bx0) * frac), by0 + 16), _cfs(int(20 + 90 * frac), 200), -1, cv2.LINE_AA)
        cv2.rectangle(fr, (bx0, by0 - 16), (bx1, by0 + 16), (230, 235, 255), 2, cv2.LINE_AA)
        its = [(p.get('title', "EVERY HIT = 2 BALLS"), 540, 220, 72, (255, 255, 255)), (p.get('sub', "How many balls at the end?"), 540, 285, 40, (255, 220, 120)),
               (f"BALLS: {nb}", 540, 1620, 96, (255, 255, 255)), ("Guess the final number!", 540, 1725, 42, (255, 255, 255))]
        if fin: its = [(f"{nb} BALLS!", 540, 1620, 110, (90, 255, 160)), ("Follow for the next one!", 540, 1735, 46, (255, 220, 120))]
        return text_frame(fr, its)

    def _segs_for(an, fp):
        s = []
        for k_ in range(NA):
            aa = an + 2 * math.pi * k_ / NA; u = np.array([math.cos(aa), math.sin(aa)]); s.append((u * (FH * 1.5), u * Lb))
        cs = [FH * math.sqrt(2) * np.array([math.cos(fp + math.pi / 4 + k_ * math.pi / 2), math.sin(fp + math.pi / 4 + k_ * math.pi / 2)]) for k_ in range(4)]
        for k_ in range(4): s.append((cs[k_], cs[(k_ + 1) % 4]))
        return s
    for fi in range(len(frames)):
        img = render(fi); first = img if first is None else first; last = img; w.write(img)
    for j in range(ZF):   # zoom finale into the packed mass
        z = 1.0 + 1.6 * (j / float(ZF)) ** 1.5; w.write(render(len(frames) - 1, zoom=z, fin=True))
    for j in range(1, 10): w.write(cv2.addWeighted(render(len(frames) - 1, zoom=2.6, fin=True), 1 - j / 10.0, first, j / 10.0, 0))
    tl = len(frames) / FPS
    ev += [(tl + q * 0.05, 330 + q * 60, 0.5) for q in range(10)]
    _tail(w, ev, meta, name, tl)


MECH['crusher2'] = sim_crusher2


# ---------------------------------------------------------------- press: two C-jaws close in the middle; ONLY crushed balls duplicate
def sim_press(name, p):
    from scipy.spatial import cKDTree
    r = p.get('r', 15.0); R = 430.0; C = (540, 1010); rng = np.random.default_rng(p['seed']); cap = p.get('cap', 1100); spd = p.get('spd', 300.0)
    hues = p.get('hues', [335, 200, 55, 280, 8, 145, 320, 215]); T = p.get('T', 1.6); Gmax, Gmin, Gc = 250.0, 8.0, 40.0; PH = 155.0; th = 43.0; FL = 125.0; cd = 0.9; wave = p.get('wave', 3.6); k = p.get('k', 2)
    n0 = p.get('n0', 5); race = p.get('race', False); pos = rng.uniform(-170, 170, (n0, 2)) if n0 < 20 else (lambda ang_, rad_: np.stack([np.cos(ang_) * rad_, np.sin(ang_) * rad_], 1))(rng.uniform(0, 6.283, n0), 380 * np.sqrt(rng.uniform(0, 1, n0))); va = rng.uniform(0, 6.283, n0); vel = np.stack([np.cos(va), np.sin(va)], 1) * spd; cool = np.zeros(n0); grp = (np.arange(n0) % 2) if race else np.zeros(n0, int)
    sub = 4; dt = 1.0 / (FPS * sub); t = 0.0; tmax = p.get('tmax', 40.0); frames = []; evs = []; cev = []

    def _sm(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
    def gap(tt):
        ph = ((tt + p.get('off', 0.0)) / T) % 1.0
        if ph < 0.32: u = 1.0 - _sm(ph / 0.32)            # fast close
        elif ph < 0.44: u = 0.0                            # held shut: crush
        elif ph < 0.80: u = _sm((ph - 0.44) / 0.36)        # slower open
        else: u = 1.0
        return Gmin + (Gmax - Gmin) * u
    def segs_g(g):
        s = []
        for sg in (-1, 1):
            xc = sg * (g + th / 2)
            s.append((np.array([xc, -PH]), np.array([xc, PH])))
            s.append((np.array([xc, -PH]), np.array([xc - sg * FL, -PH])))
            s.append((np.array([xc, PH]), np.array([xc - sg * FL, PH])))
        return s

    def step():
        nonlocal pos, vel, cool, grp, t
        pos = pos + vel * dt; t += dt; cool = np.maximum(cool - dt, 0); g = gap(t)
        d = np.hypot(pos[:, 0], pos[:, 1]); o = d > R - r
        if o.any():
            nn = pos[o] / d[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True); vel[o] -= 2.0 * np.maximum(vn, 0) * nn
        for (a, b) in segs_g(g):
            ab = b - a; tt = np.clip(((pos - a) @ ab) / (ab @ ab), 0, 1); cp = a[None, :] + tt[:, None] * ab[None, :]; dv = pos - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); hit = dl < r + th / 2
            if hit.any():
                nn = dv[hit] / np.maximum(dl[hit, None], 1e-6); pos[hit] = cp[hit] + nn * (r + th / 2 + 1)
                ra = rng.uniform(-0.8, 0.8, len(nn)); c_, s_ = np.cos(ra), np.sin(ra); nr = np.stack([nn[:, 0] * c_ - nn[:, 1] * s_, nn[:, 0] * s_ + nn[:, 1] * c_], 1)
                vel[hit] = nr * spd
        if g < Gc:      # jaws closed: every ball caught inside is crushed once and duplicates
            ins = np.where((np.abs(pos[:, 0]) < g + th / 2 + r) & (np.abs(pos[:, 1]) < PH) & (cool <= 0))[0]
            room = cap - len(pos)
            if len(ins) and room > 0:
                ins = ins[:max(1, room // k)]; cool[ins] = cd
                src = np.repeat(ins, k); a2 = rng.uniform(0, 6.283, len(src)); nv = np.stack([np.cos(a2), np.sin(a2)], 1) * spd
                ng = grp[src].copy() if race else np.full(len(src), int(t / wave) % len(hues))
                np_ = pos[src] + np.stack([rng.uniform(-3, 3, len(src)), np.sign(rng.uniform(-1, 1, len(src))) * (PH + r + 6) * 0 + rng.uniform(-3, 3, len(src))], 1)
                pos[ins, 1] = np.sign(pos[ins, 1] + 1e-3) * (PH + r + th / 2 + 4)      # crushed ball is squirted out of the open end
                vel[ins] = np.stack([rng.uniform(-0.5, 0.5, len(ins)), np.sign(pos[ins, 1])], 1) * spd
                pos = np.vstack([pos, np_]); vel = np.vstack([vel, nv]); cool = np.concatenate([cool, np.full(len(src), cd)]); grp = np.concatenate([grp, ng])
                evs.extend([t] * len(ins)); cev.extend([(t, float(pos[q_, 0]), float(pos[q_, 1]), int(grp[q_])) for q_ in ins])
        pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
        if len(pr):
            i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
            np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
            rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0)
            np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn)
        sp = np.hypot(vel[:, 0], vel[:, 1]); vel *= (spd / np.maximum(sp, 1.0))[:, None] ** 0.08

    full_at = None
    while t < tmax:
        for _ in range(sub): step()
        frames.append((pos.copy(), grp.copy(), gap(t), len(pos)))
        if len(pos) >= cap and full_at is None: full_at = len(frames)
        if full_at is not None and len(frames) - full_at > 30: break
    print('frames', len(frames), 'secs', len(frames) / FPS, 'balls', len(pos), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["hydraulic press", "ball crusher", "duplication", "satisfying", "oddly satisfying"])
    cev_t = np.array([c_[0] for c_ in cev]) if cev else np.zeros(0); prs = np.random.default_rng(11).uniform(0, 6.283, (len(cev), 7)); bg = np.zeros((H, W, 3), np.uint8); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; first = None
    et = np.array(evs)
    for q_ in range(0, len(et), 3): ev.append((float(et[q_]), note(min(16, 2 + int(math.sqrt(q_) / 3)), 261.63), 0.28))
    ZF = 60
    tc_ = 0.32 * T - p.get('off', 0.0)
    while tc_ < 0.0: tc_ += T
    while tc_ < len(frames) / FPS: ev.append((tc_, 62.0, 0.55)); ev.append((tc_, 124.0, 0.3)); ev.append((tc_, 196.0, 0.2)); tc_ += T

    def render(fi, zoom=1.0, fin=False):
        ps, gp, g, nb = frames[min(fi, len(frames) - 1)]
        fr = bg.copy()
        cv2.circle(fr, C, int(R), (0, 0, 0), -1, cv2.LINE_AA); cv2.circle(fr, C, int(R + 3), (245, 245, 250), 4, cv2.LINE_AA)
        [(cv2.circle(fr, (int(C[0] + x), int(C[1] + y)), int(r), _cfs(hues[gg], 235, 255), -1, cv2.LINE_AA), cv2.circle(fr, (int(C[0] + x - r * 0.3), int(C[1] + y - r * 0.32)), max(2, int(r * 0.32)), _cfs(hues[gg], 90, 255), -1, cv2.LINE_AA)) for (x, y), gg in zip(ps, gp)]
        GR, GL, GD = (150, 155, 166), (190, 195, 205), (95, 99, 110)
        for sg in (-1, 1):
            xo = int(C[0] + sg * (g + th))                      # outer face of the plate
            xe = 6 if sg < 0 else W - 6                          # pole runs to the screen edge, ends in a knob
            cv2.rectangle(fr, (min(xo, xe), C[1] - 9), (max(xo, xe), C[1] + 9), GR, -1); cv2.rectangle(fr, (min(xo, xe), C[1] - 9), (max(xo, xe), C[1] - 4), GL, -1)
            cv2.rectangle(fr, (xe - 9, C[1] - 24), (xe + 9, C[1] + 24), GR, -1, cv2.LINE_AA)
            for fy in (-1, 1):                                   # flanges toward the centre
                x0 = int(C[0] + sg * (g + th)); x1 = int(C[0] + sg * (g + th - FL)) if False else int(C[0] + sg * (g - FL + th))
                y0 = int(C[1] + fy * PH - 20); y1 = int(C[1] + fy * PH + 20)
                cv2.rectangle(fr, (min(x0, x1), y0), (max(x0, x1), y1), GR, -1, cv2.LINE_AA); cv2.rectangle(fr, (min(x0, x1), y0), (max(x0, x1), y0 + 6), GL, -1)
            xa, xb = int(C[0] + sg * g), xo
            cv2.rectangle(fr, (min(xa, xb), int(C[1] - PH - 20)), (max(xa, xb), int(C[1] + PH + 20)), GR, -1, cv2.LINE_AA)
            cv2.rectangle(fr, (min(xa, xb), int(C[1] - PH - 20)), (max(xa, xb), int(C[1] - PH - 14)), GL, -1)
            xs = int(C[0] + sg * (g - 2)); cv2.line(fr, (xs, int(C[1] - PH + 6)), (xs, int(C[1] + PH - 6)), (255, 190, 90), 4, cv2.LINE_AA)
            xr = int(C[0] + sg * (g + th * 0.55))
            for ry in (-PH + 24, 0, PH - 24): cv2.circle(fr, (xr, int(C[1] + ry)), 4, GD, -1, cv2.LINE_AA)
        ft = (fi + 1) / float(FPS)
        if len(cev_t) and not fin:
            lo, hi = np.searchsorted(cev_t, ft - 0.5), np.searchsorted(cev_t, ft)
            for q_ in range(lo, hi):
                te, ex, ey, eg = cev[q_]; age = ft - te; f_ = age / 0.5
                for k_ in range(7):
                    dd = 95.0 * (0.5 + 0.5 * math.sin(prs[q_, k_] * 3.1)) * (1 - (1 - f_) ** 2) + 12
                    px_, py_ = C[0] + ex + math.cos(prs[q_, k_]) * dd, C[1] + ey + math.sin(prs[q_, k_]) * dd
                    cv2.circle(fr, (int(px_), int(py_)), max(1, int(5 * (1 - f_))), _cfs(hues[eg], 120, 255), -1, cv2.LINE_AA)
            sh = float(np.sum(np.exp(-(ft - cev_t[max(0, hi - 40):hi]) / 0.07))) if hi else 0.0
            sa = min(9.0, 0.35 * sh)
            if sa > 0.4:
                M = np.float32([[1, 0, sa * math.sin(fi * 2.3)], [0, 1, sa * math.cos(fi * 3.1)]]); fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR)
        if zoom != 1.0:
            M = np.float32([[zoom, 0, C[0] - zoom * C[0]], [0, zoom, C[1] - zoom * C[1]]]); fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR)
        its = []
        if race:
            n1 = int(np.sum(gp == 0)); n2 = int(np.sum(gp == 1)); tot = max(1, n1 + n2)
            its = [(p.get('title', "WHICH COLOR WINS?"), 540, 250, p.get('tsize', 64), (255, 255, 255)), (f"RED {100 * n1 // tot}%", 340, 1640, 80, _cfs(hues[0], 200, 255)), (f"BLUE {100 * n2 // tot}%", 740, 1640, 80, _cfs(hues[1], 200, 255))]
        if fin: its = [(f"{nb} BALLS!", 540, 1620, 110, (90, 255, 160)), ("Follow for the next one!", 540, 1735, 46, (255, 220, 120))]
        if fin and race:
            n1 = int(np.sum(gp == 0)); n2 = int(np.sum(gp == 1)); its = [("RED WINS!" if n1 >= n2 else "BLUE WINS!", 540, 1620, 110, _cfs(hues[0] if n1 >= n2 else hues[1], 200, 255)), ("Follow for the next one!", 540, 1735, 46, (255, 220, 120))]
        return text_frame(fr, its)
    for fi in range(len(frames)):
        img = render(fi); first = img if first is None else first; w.write(img)
    for j in range(ZF): w.write(render(len(frames) - 1, zoom=1.0 + 1.6 * (j / float(ZF)) ** 1.5, fin=True))
    for j in range(1, 10): w.write(cv2.addWeighted(render(len(frames) - 1, zoom=2.6, fin=True), 1 - j / 10.0, first, j / 10.0, 0))
    tl = len(frames) / FPS
    ev += [(tl + q * 0.05, 330 + q * 60, 0.5) for q in range(10)]
    _tail(w, ev, meta, name, tl)


MECH['press'] = sim_press


# ---------------------------------------------------------------- rams: 4 diagonal plates close into a diamond; only crushed balls multiply
def sim_rams(name, p):
    from scipy.spatial import cKDTree
    r = p.get('r', 9.0); R = 430.0; C = (540, 1010); rng = np.random.default_rng(p['seed']); cap = p.get('cap', 1600); spd = p.get('spd', 300.0)
    hues = p.get('hues', [88, 12, 110, 60, 160, 28]); T = p.get('T', 1.7); L = 170.0; th = 34.0; Dmax, Dmin, Dc = 330.0, 62.0, 100.0; wave = p.get('wave', 3.4); k = p.get('k', 2); off = p.get('off', 0.14)
    n0 = p.get('n0', 40); ang0 = rng.uniform(0, 6.283, n0); rad0 = 380 * np.sqrt(rng.uniform(0, 1, n0))
    pos = np.stack([np.cos(ang0) * rad0, np.sin(ang0) * rad0], 1); va = rng.uniform(0, 6.283, n0); vel = np.stack([np.cos(va), np.sin(va)], 1) * spd; cool = np.zeros(n0); grp = np.zeros(n0, int)
    UD = [np.array([math.cos(math.radians(a_)), math.sin(math.radians(a_))]) for a_ in (45, 135, 225, 315)]
    sub = 4; dt = 1.0 / (FPS * sub); t = 0.0; tmax = p.get('tmax', 40.0); frames = []; evs = []; cev = []

    def _sm(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
    def dist(tt):
        ph = ((tt + off) / T) % 1.0
        if ph < 0.32: u = 1.0 - _sm(ph / 0.32)
        elif ph < 0.46: u = 0.0
        elif ph < 0.82: u = _sm((ph - 0.46) / 0.36)
        else: u = 1.0
        return Dmin + (Dmax - Dmin) * u
    def segs_d(d):
        s = []
        for u in UD:
            tg = np.array([-u[1], u[0]]); c = u * d; s.append((c - tg * L / 2, c + tg * L / 2))
        return s

    def step():
        nonlocal pos, vel, cool, grp, t
        pos = pos + vel * dt; t += dt; cool = np.maximum(cool - dt, 0); d = dist(t)
        dd = np.hypot(pos[:, 0], pos[:, 1]); o = dd > R - r
        if o.any():
            nn = pos[o] / dd[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True); vel[o] -= 2.0 * np.maximum(vn, 0) * nn
        for (a, b) in segs_d(d):
            ab = b - a; tt = np.clip(((pos - a) @ ab) / (ab @ ab), 0, 1); cp = a[None, :] + tt[:, None] * ab[None, :]; dv = pos - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); hit = dl < r + th / 2
            if hit.any():
                nn = dv[hit] / np.maximum(dl[hit, None], 1e-6); pos[hit] = cp[hit] + nn * (r + th / 2 + 1)
                ra = rng.uniform(-0.8, 0.8, len(nn)); c_, s_ = np.cos(ra), np.sin(ra); nr = np.stack([nn[:, 0] * c_ - nn[:, 1] * s_, nn[:, 0] * s_ + nn[:, 1] * c_], 1)
                vel[hit] = nr * spd
        if d < Dc:      # plates shut: balls caught in the diamond are crushed once and duplicate
            ins = np.where((np.abs(pos[:, 0]) + np.abs(pos[:, 1]) < d * 1.414 + 6) & (cool <= 0))[0]
            room = cap - len(pos)
            if len(ins) and room > 0:
                ins = ins[:max(1, room // k)]; cool[ins] = 0.9
                src = np.repeat(ins, k); a2 = rng.uniform(0, 6.283, len(src)); nv = np.stack([np.cos(a2), np.sin(a2)], 1) * spd
                ax = np.where(np.abs(pos[ins, 0]) >= np.abs(pos[ins, 1]), 0, 1); sgn = np.sign(pos[ins, ax] + 1e-3)
                gi = np.full(len(ins), int(t / wave) % len(hues)); ng = np.repeat(gi, k)
                cev.extend([(t, float(pos[q_, 0]), float(pos[q_, 1]), int(gi[n_])) for n_, q_ in enumerate(ins)]); grp[ins] = gi
                new = np.zeros((len(ins), 2)); new[np.arange(len(ins)), ax] = sgn * (L * 0.62 + th); new[np.arange(len(ins)), 1 - ax] = rng.uniform(-8, 8, len(ins))
                vv = np.zeros((len(ins), 2)); vv[np.arange(len(ins)), ax] = sgn * spd; vv[np.arange(len(ins)), 1 - ax] = rng.uniform(-0.4, 0.4, len(ins)) * spd
                np_ = pos[src] + rng.uniform(-3, 3, (len(src), 2)); pos[ins] = new; vel[ins] = vv
                pos = np.vstack([pos, np_]); vel = np.vstack([vel, nv]); cool = np.concatenate([cool, np.full(len(src), 0.9)]); grp = np.concatenate([grp, ng]); evs.extend([t] * len(ins))
        pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
        if len(pr):
            i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
            np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
            rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0)
            np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn)
        sp = np.hypot(vel[:, 0], vel[:, 1]); se = spd * max(0.3, 1.0 - 0.7 * len(pos) / cap); vel *= (se / np.maximum(sp, 1.0))[:, None] ** 0.15

    full_at = None
    while t < tmax:
        for _ in range(sub): step()
        frames.append((pos.copy(), grp.copy(), dist(t), len(pos)))
        if len(pos) >= cap and full_at is None: full_at = len(frames)
        if full_at is not None and len(frames) - full_at > 25: break
    print('frames', len(frames), 'secs', len(frames) / FPS, 'balls', len(pos), flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["hydraulic press", "ball crusher", "duplication", "satisfying", "oddly satisfying", "asmr"])
    bg = np.zeros((H, W, 3), np.uint8); bg[:] = (6, 6, 14); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; first = None
    cev_t = np.array([c_[0] for c_ in cev]) if cev else np.zeros(0); prs = np.random.default_rng(11).uniform(0, 6.283, (len(cev), 7))
    et = np.array(evs)
    for q_ in range(0, len(et), 3): ev.append((float(et[q_]), note(min(16, 2 + int(math.sqrt(q_) / 4)), 261.63), 0.26))
    tc_ = 0.32 * T - off
    while tc_ < 0.0: tc_ += T
    while tc_ < len(frames) / FPS: ev.append((tc_, 55.0, 0.6)); ev.append((tc_, 110.0, 0.32)); ev.append((tc_, 196.0, 0.2)); tc_ += T
    ZF = 36; ZC = (C[0] + 130, C[1] - 90)
    GR, GL, GD = (150, 155, 166), (200, 205, 215), (95, 99, 110)

    def render(fi, zoom=1.0, fin=False, flash=0.0):
        ps, gp, d, nb = frames[min(fi, len(frames) - 1)]
        fr = bg.copy(); cv2.circle(fr, C, int(R), (0, 0, 0), -1, cv2.LINE_AA); cv2.circle(fr, C, int(R + 3), (245, 245, 250), 4, cv2.LINE_AA)
        draw_spheres(fr, [(C[0] + x, C[1] + y, r, _cfs(hues[gg], 225, 255)) for (x, y), gg in zip(ps, gp)], shadow=0.0)
        for u in UD:       # arms to the screen edge, then the plate
            c0 = (int(C[0] + u[0] * (d + th / 2)), int(C[1] + u[1] * (d + th / 2))); c1 = (int(C[0] + u[0] * 1500), int(C[1] + u[1] * 1500))
            cv2.line(fr, c0, c1, GR, 14, cv2.LINE_AA); cv2.line(fr, c0, c1, GL, 3, cv2.LINE_AA)
        for (a, b) in segs_d(d):
            pa = (int(C[0] + a[0]), int(C[1] + a[1])); pb = (int(C[0] + b[0]), int(C[1] + b[1]))
            cv2.line(fr, pa, pb, GR, int(th), cv2.LINE_AA); cv2.line(fr, pa, pb, GL, 4, cv2.LINE_AA)
        ft = (fi + 1) / float(FPS)
        if len(cev_t) and not fin:
            lo, hi = np.searchsorted(cev_t, ft - 0.5), np.searchsorted(cev_t, ft)
            for q_ in range(lo, hi):
                te, ex, ey, eg = cev[q_]; f_ = (ft - te) / 0.5
                for k_ in range(7):
                    dd2 = 95.0 * (0.5 + 0.5 * math.sin(prs[q_, k_] * 3.1)) * (1 - (1 - f_) ** 2) + 12
                    cv2.circle(fr, (int(C[0] + ex + math.cos(prs[q_, k_]) * dd2), int(C[1] + ey + math.sin(prs[q_, k_]) * dd2)), max(1, int(5 * (1 - f_))), _cfs(hues[eg], 110, 255), -1, cv2.LINE_AA)
            sh = float(np.sum(np.exp(-(ft - cev_t[max(0, hi - 40):hi]) / 0.07))) if hi else 0.0; sa = min(9.0, 0.3 * sh)
            if sa > 0.4:
                M = np.float32([[1, 0, sa * math.sin(fi * 2.3)], [0, 1, sa * math.cos(fi * 3.1)]]); fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR)
        if zoom != 1.0:
            M = np.float32([[zoom, 0, ZC[0] - zoom * ZC[0]], [0, zoom, ZC[1] - zoom * ZC[1]]]); fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR)
        its = [(p.get('title', "HOW MANY BALLS?"), 540, 250, p.get('tsize', 100), (255, 255, 255)), (f"{nb}", 540, 1680, 110, (255, 255, 255))]
        if fin: its = [(f"{nb} BALLS!", 540, 250, 130, (90, 255, 160)), ("Follow for the next one!", 540, 1690, 50, (255, 220, 120))]
        fr = text_frame(fr, its)
        if flash > 0: fr = cv2.addWeighted(fr, 1 - flash, np.full_like(fr, 255), flash, 0)
        return fr
    for fi in range(len(frames)):
        img = render(fi); first = img if first is None else first; w.write(img)
    for j in range(ZF): w.write(render(len(frames) - 1, zoom=1.0 + 0.04 * (j / float(ZF)), fin=True))
    for j in range(1, 10): w.write(cv2.addWeighted(render(len(frames) - 1, zoom=1.04, fin=True), 1 - j / 10.0, first, j / 10.0, 0))
    tl = len(frames) / FPS
    ev += [(tl + q * 0.05, 330 + q * 60, 0.5) for q in range(10)]
    _tail(w, ev, meta, name, tl)


MECH['rams'] = sim_rams


def sim_arena(name, p):
    """Circular arena + one machine (katana/clock/claws/fan/war). Balls touched by the machine multiply."""
    from scipy.spatial import cKDTree
    mach = p['machine']; r = p.get('r', 8.0); R = 430.0; C = (540, 1010); rng = np.random.default_rng(p['seed']); cap = p.get('cap', 2200); spd = p.get('spd', 300.0)
    hues = p.get('hues', [88, 12, 110, 60, 160, 28]); wave = p.get('wave', 2.8); n0 = p.get('n0', 6); pre = p.get('pre', 2.0); war = mach == 'war'; CD = p.get('cd', 1.2); OM = p.get('om', 1.0)
    if war: hues = [175, 120, 60, 18]
    TN = ['RED', 'BLUE', 'GREEN', 'ORANGE']
    a0 = rng.uniform(0, 6.283, n0); r0 = 380 * np.sqrt(rng.uniform(0, 1, n0)); pos = np.stack([np.cos(a0) * r0, np.sin(a0) * r0], 1)
    va = rng.uniform(0, 6.283, n0); vel = np.stack([np.cos(va), np.sin(va)], 1) * spd; cool = np.zeros(n0); grp = (np.arange(n0) % 4) if war else np.zeros(n0, int)
    A = [rng.uniform(0, 6.283), rng.uniform(0, 6.283), rng.uniform(0, 6.283)]
    sub = 4; dt = 1.0 / (FPS * sub); t = 0.0; tmax = p.get('tmax', 40.0) + pre; frames = []; hits = []; cev = []
    U = lambda a_: np.array([math.cos(a_), math.sin(a_)])
    def omegas(nb):
        if mach == 'katana': return [2.4, 0, 0]
        if mach == 'clock': return [0.9, -2.1, 0]
        if mach == 'claws': return [1.5, -1.1, 0.8]
        if mach == 'fan': return [0.9 + 0.0016 * nb, 0, 0]
        return [1.3, 0, 0]
    def segs():
        s = []
        if mach == 'katana': s.append((np.zeros(2), U(A[0]) * R * p.get('blen', 0.97), 12.0))
        elif mach == 'clock': s.append((np.zeros(2), U(A[0]) * R * 0.5, 24.0)); s.append((np.zeros(2), U(A[1]) * R * 0.975, 14.0))
        elif mach == 'claws':
            for i_, (rr, sp_) in enumerate([(0.3, 3.5), (0.55, 3.0), (0.8, 2.5)]):
                for k_ in range(12):
                    s.append((U(A[i_] + sp_ * k_ / 12.0) * R * rr, U(A[i_] + sp_ * (k_ + 1) / 12.0) * R * rr, 18.0))
        elif mach == 'fan':
            for k_ in range(6): s.append((np.zeros(2), U(A[0] + k_ * math.pi / 3) * R * 0.95, 12.0))
        else:
            for k_ in range(4): s.append((np.zeros(2), U(A[0] + k_ * math.pi / 2) * R * 0.93, 16.0))
        return s

    def step():
        nonlocal pos, vel, cool, grp, t
        pos = pos + vel * dt; t += dt; cool = np.maximum(cool - dt, 0)
        for i_, o_ in enumerate(omegas(len(pos))): A[i_] += o_ * OM * dt
        dd = np.hypot(pos[:, 0], pos[:, 1]); o = dd > R - r
        if o.any():
            nn = pos[o] / dd[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True); vel[o] -= 2.0 * np.maximum(vn, 0) * nn
        hitall = np.zeros(len(pos), bool)
        for (a, b, th) in segs():
            ab = b - a; tt = np.clip(((pos - a) @ ab) / (ab @ ab), 0, 1); cp = a[None, :] + tt[:, None] * ab[None, :]; dv = pos - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); hit = dl < r + th / 2
            if hit.any():
                nn = dv[hit] / np.maximum(dl[hit, None], 1e-6); pos[hit] = cp[hit] + nn * (r + th / 2 + 1)
                ra = rng.uniform(-0.6, 0.6, len(nn)); c_, s_ = np.cos(ra), np.sin(ra); nr = np.stack([nn[:, 0] * c_ - nn[:, 1] * s_, nn[:, 0] * s_ + nn[:, 1] * c_], 1); vel[hit] = nr * spd; hitall |= hit
        room = cap - len(pos); ins = np.where(hitall & (cool <= 0))[0]
        if len(ins) and room > 0:
            ins = ins[:room]; cool[ins] = CD
            if not war: gcur = int((t - pre) / wave) % len(hues) if t > pre else 0; grp[ins] = gcur; ng = np.full(len(ins), gcur)
            else: ng = grp[ins].copy()
            a2 = rng.uniform(0, 6.283, len(ins)); nv = np.stack([np.cos(a2), np.sin(a2)], 1) * spd; np_ = pos[ins] + rng.uniform(-4, 4, (len(ins), 2))
            if t > pre:
                hits.extend([t - pre] * len(ins))
                for q_ in ins[::3][:40]: cev.append((t - pre, float(pos[q_, 0]), float(pos[q_, 1]), int(grp[q_])))
            pos = np.vstack([pos, np_]); vel = np.vstack([vel, nv]); cool = np.concatenate([cool, np.full(len(ins), CD)]); grp = np.concatenate([grp, ng])
        pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
        if len(pr):
            i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
            np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
            rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0); np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn)
            if war:
                df = grp[i] != grp[j]
                if df.any():
                    ii, jj = i[df], j[df]; fl = rng.random(len(ii)) < 0.05; sw = rng.random(len(ii)) < 0.5
                    gi_, gj_ = grp[ii].copy(), grp[jj].copy()
                    grp[jj[fl & sw]] = gi_[fl & sw]; grp[ii[fl & ~sw]] = gj_[fl & ~sw]
        sp = np.hypot(vel[:, 0], vel[:, 1]); se = spd * max(0.3, 1.0 - 0.7 * len(pos) / cap); vel *= (se / np.maximum(sp, 1.0))[:, None] ** 0.15

    full_at = None; steps = 0
    while t < tmax:
        for _ in range(sub): step()
        if t >= pre: frames.append((pos.copy(), grp.copy(), segs(), len(pos), np.bincount(grp, minlength=4) if war else None))
        if len(pos) >= cap and full_at is None: full_at = len(frames)
        if full_at is not None and len(frames) - full_at > p.get('post', 20): break
    burst_i = None
    if p.get('burst'):
        burst_i = len(frames); ps0, gp0, _, nb0, cn0 = frames[-1]; brng = np.random.default_rng(5)
        dirs = ps0 / np.maximum(np.hypot(ps0[:, 0], ps0[:, 1]), 1.0)[:, None]; vb = dirs * brng.uniform(500, 1700, len(ps0))[:, None] + brng.normal(0, 250, ps0.shape)
        pb = ps0.copy()
        for k_ in range(int(FPS * 0.8)):
            pb = pb + vb / FPS; vb = vb * 0.985
            frames.append((pb.copy(), gp0, [], nb0, cn0))
    cnt = frames[-1][4]; print('frames', len(frames), 'secs', len(frames) / FPS, 'balls', len(pos), cnt, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["ball simulation", "multiplying balls", "satisfying", "oddly satisfying", "asmr"] + p.get('tags', []))
    bg = np.zeros((H, W, 3), np.uint8); bg[:] = (6, 6, 14); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; first = None
    ct = np.array([c_[0] for c_ in cev]) if cev else np.zeros(0); prs = np.random.default_rng(11).uniform(0, 6.283, (len(cev), 5))
    last = -1.0; q_ = 0
    for ti in hits:
        q_ += 1
        if ti - last >= 0.11 and q_ % 2 == 0: ev.append((float(ti), note(min(16, 2 + int(math.sqrt(q_) / 4)), 261.63), 0.22)); last = ti
    if burst_i is not None:
        for q_ in range(8): ev.append((burst_i / FPS + q_ * 0.012, 70.0 + q_ * 45, 0.6))
        ev.append((burst_i / FPS, 523.25, 0.5)); ev.append((burst_i / FPS, 659.25, 0.5)); ev.append((burst_i / FPS, 784.0, 0.5))
    dur = len(frames) / FPS; tb = 0.0
    while tb < dur: ev.append((tb, 55.0, 0.45)); ev.append((tb, 110.0, 0.25)); ev.append((tb + 0.3, 196.0, 0.12)); tb += 0.6
    GR, GL = (150, 155, 166), (205, 210, 220)
    def render(fi, fin=False):
        ps, gp, sg, nb, cn = frames[min(fi, len(frames) - 1)]
        fr = bg.copy(); cv2.circle(fr, C, int(R), (0, 0, 0), -1, cv2.LINE_AA); cv2.circle(fr, C, int(R + 3), (245, 245, 250), 4, cv2.LINE_AA)
        draw_spheres(fr, [(C[0] + x, C[1] + y, r, _cfs(hues[gg], 225, 255)) for (x, y), gg in zip(ps, gp)], shadow=0.0)
        for (a, b, th) in sg:
            pa = (int(C[0] + a[0]), int(C[1] + a[1])); pb = (int(C[0] + b[0]), int(C[1] + b[1]))
            if mach == 'katana': cv2.line(fr, pa, pb, (230, 230, 235), int(th), cv2.LINE_AA); cv2.line(fr, pa, pb, (255, 255, 255), 4, cv2.LINE_AA)
            else: cv2.line(fr, pa, pb, GR, int(th), cv2.LINE_AA); cv2.line(fr, pa, pb, GL, 3, cv2.LINE_AA)
        cv2.circle(fr, C, 22, (70, 72, 82), -1, cv2.LINE_AA); cv2.circle(fr, C, 22, GL, 3, cv2.LINE_AA)
        ft = (fi + 1) / float(FPS)
        if len(ct) and not fin:
            lo, hi = np.searchsorted(ct, ft - 0.45), np.searchsorted(ct, ft)
            for q2 in range(lo, hi):
                te, ex, ey, eg = cev[q2]; f_ = (ft - te) / 0.45
                for k_ in range(5):
                    dd2 = 70.0 * (0.5 + 0.5 * math.sin(prs[q2, k_] * 3.1)) * (1 - (1 - f_) ** 2) + 10
                    cv2.circle(fr, (int(C[0] + ex + math.cos(prs[q2, k_]) * dd2), int(C[1] + ey + math.sin(prs[q2, k_]) * dd2)), max(1, int(4 * (1 - f_))), _cfs(hues[eg], 110, 255), -1, cv2.LINE_AA)
        its = [(p.get('title', "HOW MANY BALLS?"), 540, 250, p.get('tsize', 100), (255, 255, 255))]
        if war:
            xs = [180, 400, 640, 880]
            for k_ in range(4): its.append((f"{int(cn[k_])}", xs[k_], 1640, 62, tuple(int(c_) for c_ in cv2.cvtColor(np.uint8([[[hues[k_], 230, 255]]]), cv2.COLOR_HSV2RGB)[0, 0])))
        else: its.append((f"{nb}", 540, 1680, 110, (255, 255, 255)))
        if fin:
            if war: wn = int(np.argmax(cn)); its = [(f"{TN[wn]} WINS!", 540, 250, 130, tuple(int(c_) for c_ in cv2.cvtColor(np.uint8([[[hues[wn], 200, 255]]]), cv2.COLOR_HSV2RGB)[0, 0])), ("Follow for the next one!", 540, 1690, 50, (255, 220, 120))]
            else: its = [(f"{nb} BALLS!", 540, 250, 130, (90, 255, 160)), ("Follow for the next one!", 540, 1690, 50, (255, 220, 120))]
        return text_frame(fr, its)
    for fi in range(len(frames)):
        img = render(fi); first = img if first is None else first; w.write(img)
    for j in range(18 if p.get('burst') else 36): w.write(render(len(frames) - 1, fin=True))
    for j in range(1, 10): w.write(cv2.addWeighted(render(len(frames) - 1, fin=True), 1 - j / 10.0, first, j / 10.0, 0))
    tl = len(frames) / FPS
    ev += [(tl + q * 0.05, 330 + q * 60, 0.5) for q in range(10)]
    _tail(w, ev, meta, name, tl)


MECH['arena'] = sim_arena


def sim_grav(name, p):
    """Circular arena + one machine (katana/clock/claws/fan/war). Balls touched by the machine multiply."""
    from scipy.spatial import cKDTree
    mach = p['machine']; r = p.get('r', 8.0); R = 470.0; C = (540, 1000); rng = np.random.default_rng(p['seed']); cap = p.get('cap', 2200); spd = p.get('spd', 300.0)
    hues = p.get('hues', [88, 12, 110, 60, 160, 28]); wave = p.get('wave', 2.8); n0 = p.get('n0', 6); pre = p.get('pre', 2.0); war = mach == 'war'; CD = p.get('cd', 0.5); OM = p.get('om', 1.0); G = p.get('g', 1100.0); K = p.get('k', 2); HW = p.get('hw', 1.0); sub_ = p.get('sub', 8); OV = p.get('overflow', False); HA = p.get('hit_audio', False); burst = [False, 0.0]; glow = p.get('glow'); NOC = p.get('nocount', False)
    if war: hues = [175, 120, 60, 18]
    TN = ['RED', 'BLUE', 'GREEN', 'ORANGE']
    a0 = rng.uniform(0, 6.283, n0); r0 = 380 * np.sqrt(rng.uniform(0, 1, n0)); pos = np.stack([np.cos(a0) * r0, np.sin(a0) * r0], 1)
    va = rng.uniform(0, 6.283, n0); vel = np.stack([np.cos(va), np.sin(va)], 1) * 120; cool = np.zeros(n0); grp = (np.arange(n0) % 4) if war else np.zeros(n0, int)
    A = [rng.uniform(0, 6.283), rng.uniform(0, 6.283), rng.uniform(0, 6.283)]; lv = [0, 0.0]
    sub = sub_; dt = 1.0 / (FPS * sub); t = 0.0; tmax = p.get('tmax', 40.0) + pre; frames = []; hits = []; cev = []
    U = lambda a_: np.array([math.cos(a_), math.sin(a_)])
    def omegas(nb):
        if mach == 'katana': return [2.4, 0, 0]
        if mach == 'clock': return [0.9, -2.1, 0]
        if mach == 'claws': return [1.5, -1.1, 0.8]
        if mach == 'fan': return [0.9 + 0.0016 * nb, 0, 0]
        return [1.3, 0, 0]
    def segs():
        s = []
        if mach == 'katana': s.append((np.zeros(2), U(A[0]) * R * p.get('blen', 0.97), 12.0))
        elif mach == 'clock': s.append((np.zeros(2), U(A[0]) * R * 0.5, 24.0)); s.append((np.zeros(2), U(A[1]) * R * 0.975, 14.0))
        elif mach == 'claws':
            for i_, (rr, sp_) in enumerate([(0.42, 3.6), (0.68, 3.2), (0.93, 2.8)]):
                for k_ in range(12):
                    s.append((U(A[i_] + sp_ * k_ / 12.0) * R * rr, U(A[i_] + sp_ * (k_ + 1) / 12.0) * R * rr, 18.0))
        elif mach == 'fan':
            for k_ in range(6): s.append((np.zeros(2), U(A[0] + k_ * math.pi / 3) * R * 0.95, 12.0))
        else:
            for k_ in range(4): s.append((np.zeros(2), U(A[0] + k_ * math.pi / 2) * R * 0.93, 16.0))
        return s

    def step():
        nonlocal pos, vel, cool, grp, t
        vel[:, 1] += G * (0.45 if burst[0] else 1.0) * dt
        pos = pos + vel * dt; t += dt; cool = np.maximum(cool - dt, 0)
        for i_, o_ in enumerate(omegas(len(pos))): A[i_] += o_ * OM * dt
        dd = np.hypot(pos[:, 0], pos[:, 1]); o = (dd > R - r) & (not burst[0])
        if burst[0]:
            bx = np.abs(pos[:, 0]) > 530; pos[bx, 0] = np.sign(pos[bx, 0]) * 530; vel[bx, 0] *= -0.5
            bf = pos[:, 1] > 905; pos[bf, 1] = 905; vel[bf, 1] *= -0.3; vel[bf, 0] *= 0.9
            bt = pos[:, 1] < -1000; pos[bt, 1] = -1000; vel[bt, 1] *= -0.3
        if o.any():
            nn = pos[o] / dd[o, None]; pos[o] = nn * (R - r); vn = (vel[o] * nn).sum(1, keepdims=True); vel[o] -= 1.4 * np.maximum(vn, 0) * nn; vel[o] *= 0.985
        if not war:
            if t > pre and int((t - pre) / wave) % len(hues) != lv[0] % len(hues) and (t - pre) // wave > lv[1]: lv[0] = int((t - pre) / wave) % len(hues); lv[1] = (t - pre) // wave; lv.append(A[0]) if len(lv) == 2 else lv.__setitem__(2, A[0])
            if len(lv) > 2:
                sw = A[0] - lv[2]; ph = np.arctan2(pos[:, 1], pos[:, 0]); beh = np.mod(A[0] - ph, 2 * math.pi)
                m_ = (beh <= sw) & (grp != lv[0]); grp[m_] = lv[0]
        hitall = np.zeros(len(pos), bool)
        for (a, b, th) in segs():
            ab = b - a; tt = np.clip(((pos - a) @ ab) / (ab @ ab), 0, 1); cp = a[None, :] + tt[:, None] * ab[None, :]; dv = pos - cp; dl = np.hypot(dv[:, 0], dv[:, 1]); hit = dl < r + th * HW / 2
            if hit.any():
                nn = dv[hit] / np.maximum(dl[hit, None], 1e-6); pos[hit] = cp[hit] + nn * (r + th * HW / 2 + 1)
                ra = rng.uniform(-0.6, 0.6, len(nn)); c_, s_ = np.cos(ra), np.sin(ra); nr = np.stack([nn[:, 0] * c_ - nn[:, 1] * s_, nn[:, 0] * s_ + nn[:, 1] * c_], 1); cph = cp[hit]; vs = np.stack([-cph[:, 1], cph[:, 0]], 1) * (omegas(len(pos))[0] if mach in ('katana', 'fan', 'war', 'clock') else 1.0) * OM; vel[hit] = vel[hit] * p.get('keep', 0.0) + vs * p.get('carry', 0.9) + nr * np.maximum(p.get('kick', 260.0), p.get('push', 0.0) * np.hypot(vs[:, 0], vs[:, 1]))[:, None] + np.array([0.0, -60.0]); hitall |= hit
        room = cap - len(pos); ins = np.where(hitall & (cool <= 0))[0]
        if len(ins) and room > 0:
            ins = ins[:max(1, room // max(1, K - 1))]; cool[ins] = CD
            if not war: gcur = lv[0]; ng = np.full(len(ins), gcur)
            else: ng = grp[ins].copy()
            ins_ = np.repeat(ins, K - 1); ng = np.repeat(ng, K - 1); a2 = rng.uniform(0, 6.283, len(ins_)); nv = vel[ins_] * 0.5 + np.stack([np.cos(a2), np.sin(a2)], 1) * 140; np_ = pos[ins_] + rng.uniform(-6, 6, (len(ins_), 2))
            if t > pre:
                hits.extend([t - pre] * len(ins))
                for q_ in ins[::3][:40]: cev.append((t - pre, float(pos[q_, 0]), float(pos[q_, 1]), int(grp[q_])))
            pos = np.vstack([pos, np_]); vel = np.vstack([vel, nv]); cool = np.concatenate([cool, np.full(len(ins_), CD)]); grp = np.concatenate([grp, ng])
        pr = cKDTree(pos).query_pairs(2 * r, output_type='ndarray')
        if len(pr):
            i, j = pr[:, 0], pr[:, 1]; dv = pos[i] - pos[j]; dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6); nn = dv / dl[:, None]; ov = (2 * r - dl)[:, None] * 0.5
            np.add.at(pos, i, nn * ov); np.add.at(pos, j, -nn * ov)
            rv = ((vel[i] - vel[j]) * nn).sum(1, keepdims=True); imp = np.minimum(rv, 0) * 0.6; np.add.at(vel, i, -imp * nn); np.add.at(vel, j, imp * nn); vel[np.unique(np.concatenate([i, j]))] *= 0.992
            if war:
                df = grp[i] != grp[j]
                if df.any():
                    ii, jj = i[df], j[df]; cn_ = np.bincount(grp, minlength=4) + 1.0
                    gi_, gj_ = grp[ii].copy(), grp[jj].copy(); ri = 1.0; rj = 1.0
                    fi_ = rng.random(len(ii)) < 0.006 * ri; fj_ = rng.random(len(ii)) < 0.006 * rj
                    grp[ii[fi_]] = gj_[fi_]; grp[jj[fj_ & ~fi_]] = gi_[fj_ & ~fi_]
        if OV and not burst[0] and len(pos) >= cap:
            burst[0] = True; burst[1] = t - pre; dr_ = pos / np.maximum(np.hypot(pos[:, 0], pos[:, 1]), 1.0)[:, None]; vel = vel * 0.3 + dr_ * rng.uniform(60, 420, (len(pos), 1)) + np.array([0.0, -180.0])
        sp = np.hypot(vel[:, 0], vel[:, 1]); vel *= np.minimum(1.0, 1500.0 / np.maximum(sp, 1.0))[:, None]
        if not burst[0]: vel[sp < 30] *= 0.5

    full_at = None; steps = 0
    while t < tmax:
        for _ in range(sub): step()
        if t >= pre: frames.append((pos.copy(), grp.copy(), segs(), len(pos), np.bincount(grp, minlength=4) if war else None))
        if len(pos) >= cap and full_at is None: full_at = len(frames)
        if full_at is not None:
            if OV and not war and len(frames) - full_at > 5 * FPS: break
            if not OV and not war and len(frames) - full_at > 20: break
            if war and (len(frames) - full_at > 20) and (np.bincount(grp, minlength=4).max() >= 0.8 * len(pos) or len(frames) - full_at > 6 * FPS): break
    cnt = frames[-1][4]; print('frames', len(frames), 'secs', len(frames) / FPS, 'balls', len(pos), cnt, flush=True)
    meta = dict(title=p['yt'], description=DESC.format(hook=p['hook']), tags=TAGS + ["ball simulation", "multiplying balls", "satisfying", "oddly satisfying", "asmr"] + p.get('tags', []))
    yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32); f_ = np.exp(-((xx_ - 540) ** 2 + (yy_ - 1000) ** 2) / (2 * 520.0 ** 2))[..., None]
    bg = (np.array([5, 3, 8], np.float32) + f_ * np.array([26, 14, 30], np.float32)).astype(np.uint8)
    gl_ = np.zeros((H, W, 3), np.uint8); cv2.circle(gl_, C, int(R + 3), (255, 255, 255), 10, cv2.LINE_AA); gl_ = cv2.GaussianBlur(gl_, (0, 0), 14); bg = cv2.add(bg, (gl_ * 0.55).astype(np.uint8)); w = Writer(f'{OUT}/{name}_s.mp4'); ev = []; first = None
    ct = np.array([c_[0] for c_ in cev]) if cev else np.zeros(0); prs = np.random.default_rng(11).uniform(0, 6.283, (len(cev), 5))
    last = -1.0; q_ = 0
    for ti in hits:
        q_ += 1
        if ti - last >= 0.11 and q_ % 2 == 0: ev.append((float(ti), note(min(16, 2 + int(math.sqrt(q_) / 4)), 261.63), 0.22)); last = ti
    dur = len(frames) / FPS; tb = 0.0
    while tb < dur: ev.append((tb, 55.0, 0.45)); ev.append((tb, 110.0, 0.25)); ev.append((tb + 0.3, 196.0, 0.12)); tb += 0.6
    GR, GL = (150, 155, 166), (205, 210, 220)
    def render(fi, fin=False):
        ps, gp, sg, nb, cn = frames[min(fi, len(frames) - 1)]
        fr = bg.copy(); cv2.circle(fr, C, int(R), (3, 2, 6), -1, cv2.LINE_AA); cv2.circle(fr, C, int(R + 3), (245, 245, 250), 4, cv2.LINE_AA)
        draw_spheres(fr, [(C[0] + x, C[1] + y, r, _cfs(hues[gg], 225, 255)) for (x, y), gg in zip(ps, gp) if -30 < C[0] + x < W + 30 and -30 < C[1] + y < H + 30], shadow=0.0)
        for (a, b, th) in sg:
            pa = (int(C[0] + a[0]), int(C[1] + a[1])); pb = (int(C[0] + b[0]), int(C[1] + b[1]))
            if mach == 'katana':
                u_ = (b - a) / np.hypot(*(b - a)); n_ = np.array([-u_[1], u_[0]]); P = lambda v_: np.array([C[0] + v_[0], C[1] + v_[1]])
                ov = fr.copy()
                for k_ in range(1, 6):
                    sa, sb, _t = frames[max(0, fi - k_)][2][0]; cv2.line(ov, (int(C[0] + sa[0]), int(C[1] + sa[1])), (int(C[0] + sb[0] * 0.97), int(C[1] + sb[1] * 0.97)), (255, 255, 255), 5, cv2.LINE_AA)
                    fr = cv2.addWeighted(ov, 0.10, fr, 0.90, 0); ov = fr.copy()
                hb = P(a - u_ * 95); hf = P(a + u_ * 36)
                cv2.line(fr, tuple(hb.astype(int)), tuple(hf.astype(int)), (28, 18, 30), 15, cv2.LINE_AA)
                for q3 in range(1, 8): cc_ = hb + (hf - hb) * q3 / 8.0; cv2.circle(fr, (int(cc_[0]), int(cc_[1])), 4, (215, 45, 45), -1, cv2.LINE_AA)
                cv2.circle(fr, tuple(hf.astype(int)), 13, (235, 190, 70), -1, cv2.LINE_AA); cv2.circle(fr, tuple(hf.astype(int)), 13, (150, 110, 30), 2, cv2.LINE_AA)
                Ln = float(np.hypot(*(b - a))) - 36; ts = np.linspace(0, 1, 14); cen = [a + u_ * (36 + Ln * q_) + n_ * 16 * q_ ** 2 for q_ in ts]; hw_ = [4.2 * (1 - q_) + 0.8 for q_ in ts]
                left = [P(c_ + n_ * h_) for c_, h_ in zip(cen, hw_)]; right = [P(c_ - n_ * h_ * 0.8) for c_, h_ in zip(cen, hw_)]
                if glow is not None:
                    gl2 = np.zeros_like(fr); cv2.polylines(gl2, [np.array([P(c_) for c_ in cen], np.int32)], False, glow, 14, cv2.LINE_AA); gl2 = cv2.GaussianBlur(gl2, (0, 0), 13); fr = cv2.add(fr, gl2)
                cv2.fillPoly(fr, [np.array(left + right[::-1], np.int32)], (240, 244, 250), cv2.LINE_AA)
            else: cv2.line(fr, pa, pb, GR, int(th), cv2.LINE_AA); cv2.line(fr, pa, pb, GL, 3, cv2.LINE_AA)
        cv2.circle(fr, C, 22, (70, 72, 82), -1, cv2.LINE_AA); cv2.circle(fr, C, 22, GL, 3, cv2.LINE_AA)
        ft = (fi + 1) / float(FPS)
        if len(ct) and not fin:
            lo, hi = np.searchsorted(ct, ft - 0.45), np.searchsorted(ct, ft)
            for q2 in range(lo, hi):
                te, ex, ey, eg = cev[q2]; f_ = (ft - te) / 0.45
                for k_ in range(5):
                    dd2 = 70.0 * (0.5 + 0.5 * math.sin(prs[q2, k_] * 3.1)) * (1 - (1 - f_) ** 2) + 10
                    cv2.circle(fr, (int(C[0] + ex + math.cos(prs[q2, k_]) * dd2), int(C[1] + ey + math.sin(prs[q2, k_]) * dd2)), max(1, int(4 * (1 - f_))), _cfs(hues[eg], 110, 255), -1, cv2.LINE_AA)
        its = [(p.get('title', "HOW MANY BALLS?"), 540, 250, p.get('tsize', 100), (255, 255, 255))]
        if war:
            xs = [180, 400, 640, 880]
            for k_ in range(4): its.append((f"{int(cn[k_])}", xs[k_], 1640, 62, tuple(int(c_) for c_ in cv2.cvtColor(np.uint8([[[hues[k_], 230, 255]]]), cv2.COLOR_HSV2RGB)[0, 0])))
        elif not NOC: its.append((f"{min(nb, cap)}", 540, 1680, 110, (255, 255, 255)))
        if fin:
            if war: wn = int(np.argmax(cn)); its = [(f"{TN[wn]} WINS!", 540, 250, 130, tuple(int(c_) for c_ in cv2.cvtColor(np.uint8([[[hues[wn], 200, 255]]]), cv2.COLOR_HSV2RGB)[0, 0])), ("Follow for the next one!", 540, 1690, 50, (255, 220, 120))]
            else: its = [(f"{cap if nb >= cap - 6 else nb} BALLS!", 540, 250, 130, (90, 255, 160)), ("Follow for the next one!", 540, 1690, 50, (255, 220, 120))]
        return text_frame(fr, its)
    for fi in range(len(frames)):
        img = render(fi); first = img if first is None else first; w.write(img)
    for j in range(0 if OV else 36): w.write(render(len(frames) - 1, fin=True))
    tl = len(frames) / FPS
    ev += [(tl + q * 0.05, 330 + q * 60, 0.5) for q in range(10)]
    global AUDIO_OVERRIDE
    if HA: AUDIO_OVERRIDE = lambda e_, d_, p_: make_audio_hits(hits, d_, p_, burst[1] if burst[0] else None)
    try: _tail(w, ev, meta, name, tl)
    finally: AUDIO_OVERRIDE = None




MECH['grav'] = sim_grav

