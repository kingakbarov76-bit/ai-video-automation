"""Wave 3: premium look for the 'fit' format: wood grain, depth shadows, camera shake, wood-thock audio."""
import sys, os, math, json, subprocess, wave as wavemod
import numpy as np, cv2
import gen
from gen import W, H, FPS, text_frame, Writer, DESC, TAGS

OUT = gen.OUT


def clamp(u): return min(1.0, max(0.0, u))


def ease_out_back(u, s=1.2):
    u = clamp(u) - 1
    return 1 + (s + 1) * u ** 3 + s * u ** 2


def wood(w, h, base, seed, dark=0.22):
    rng = np.random.default_rng(seed)
    long_h = w >= h
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    perp, along = (yy, xx) if long_h else (xx, yy)
    lo = cv2.resize(rng.random((4, 6)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    rings = np.sin(perp * 0.42 + lo * 5.0 + np.sin(along * 0.006 + seed) * 1.6)
    fine = cv2.resize(rng.random((h // 2 + 1, w // 2 + 1)).astype(np.float32), (w, h)) * 0.5
    g = 0.7 * (0.5 + 0.5 * rings) + 0.3 * fine
    shade = 1.0 - dark + dark * g
    img = np.zeros((h, w, 3), np.float32)
    for c in range(3): img[:, :, c] = base[c] * shade
    return np.clip(img, 0, 255).astype(np.uint8)


def blit(fr, tex, x, y, lift=0.0, alpha=1.0):
    """paste tex at (x,y) with bevel + depth shadow; clipped to frame"""
    h, w = tex.shape[:2]
    x, y = int(round(x)), int(round(y))
    # shadow
    if alpha > 0:
        off = int(10 + lift * 34); blur = int(9 + lift * 26) | 1
        pad = blur * 2 + off + 4
        x0, y0 = x - pad, y - pad; x1, y1 = x + w + pad, y + h + pad
        cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        if cx1 > cx0 and cy1 > cy0:
            m = np.zeros((y1 - y0, x1 - x0), np.float32)
            m[pad + off:pad + off + h, pad + off:pad + off + w] = 1.0
            m = cv2.GaussianBlur(m, (blur, blur), 0) * (0.55 - 0.1 * lift) * alpha
            sub = m[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
            fr[cy0:cy1, cx0:cx1] = (fr[cy0:cy1, cx0:cx1] * (1 - sub[:, :, None])).astype(np.uint8)
    # piece
    t = tex.astype(np.float32)
    t[:4, :, :] = t[:4, :, :] * 0.6 + 255 * 0.4
    t[:, :4, :] = t[:, :4, :] * 0.6 + 255 * 0.4
    t[-5:, :, :] *= 0.62
    t[:, -5:, :] *= 0.62
    t = np.clip(t, 0, 255).astype(np.uint8)
    cx0, cy0, cx1, cy1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if cx1 > cx0 and cy1 > cy0:
        src = t[cy0 - y:cy1 - y, cx0 - x:cx1 - x]
        if alpha >= 0.999: fr[cy0:cy1, cx0:cx1] = src
        else: fr[cy0:cy1, cx0:cx1] = (fr[cy0:cy1, cx0:cx1] * (1 - alpha) + src * alpha).astype(np.uint8)


def background():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot((xx - W / 2) / (W * 0.75), (yy - H * 0.5) / (H * 0.6))
    v = np.clip(1.0 - d * 0.9, 0.0, 1.0) ** 1.4
    bg = np.zeros((H, W, 3), np.float32)
    bg[:, :, 0] = 18 + 40 * v; bg[:, :, 1] = 14 + 26 * v; bg[:, :, 2] = 24 + 32 * v
    return bg.astype(np.uint8)


def thock(dur=0.35, f0=210, vol=0.8, seed=0):
    sr = 44100; n = int(sr * dur); t = np.arange(n) / sr
    rng = np.random.default_rng(seed)
    body = np.sin(2 * np.pi * (f0 * np.exp(-t * 14) + 70) * t) * np.exp(-t * 26)
    knock = np.sin(2 * np.pi * (f0 * 2.6) * t) * np.exp(-t * 55) * 0.4
    click = rng.standard_normal(n) * np.exp(-t * 400) * 0.5
    return (body + knock + click) * vol


def chime(f, dur=1.1, vol=0.35):
    sr = 44100; n = int(sr * dur); t = np.arange(n) / sr
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2 * t) + 0.15 * np.sin(2 * np.pi * f * 3.01 * t)) * np.exp(-t * 3.2) * vol


def whoosh(dur=0.45, vol=0.25, seed=1):
    sr = 44100; n = int(sr * dur); t = np.arange(n) / sr
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(n)
    k = 60; x = np.convolve(x, np.ones(k) / k, mode='same')
    env = np.sin(np.pi * t / dur) ** 2
    return x * env * vol * 6


def mix_audio(events, dur, path):
    sr = 44100; buf = np.zeros(int(sr * dur) + sr, np.float32)
    for t0, snd in events:
        i = int(t0 * sr)
        if i < 0: continue
        n = min(len(snd), len(buf) - i); buf[i:i + n] += snd[:n].astype(np.float32)
    buf = np.tanh(buf * 1.1)[:int(sr * dur)]
    pcm = (buf * 32000).astype(np.int16)
    with wavemod.open(path, 'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes(pcm.tobytes())


VARS = {
 'a': None,
 'b': dict(cols=[(120,70,50),(190,140,80),(225,200,160),(160,90,60)], board=(70,80,95), t1="WILL 4 BLOCKS", t2="FILL THE HOLE?", t3="NAILED IT!",
           title="4 Walnut And Oak Blocks Fill The Hole", hook="Will 4 wooden blocks fill the hole?", off=[(0,-1500),(1250,0),(0,1500),(-1250,0)]),
 'h': dict(cols=[(176,72,64),(215,160,95),(150,100,60),(205,185,150)], board=None, t1='CAN 4 BLOCKS', t2='CLOSE THE HOLE?', t3='PERFECT FIT!',
           title='4 Wooden Blocks Close The Hole Perfectly', hook='Do 4 wooden blocks fit the hole?', off=[(-1250,0),(0,-1500),(1250,0),(0,1500)], fast=True),
 'k': dict(cols=[(190,140,80),(120,70,50),(176,72,64),(225,200,160)], board=(70,80,95), t1='CAN 4 PLANKS', t2='FILL THE HOLE?', t3='PERFECT FIT!',
           title='4 Wooden Planks Fill The Hole Perfectly', hook='Do 4 wooden planks fill the hole?', fast=True, nospoil=True, nocube=True,
           geom=[(0,0,200,600,-1300,0),(200,0,400,200,0,-1500),(200,200,400,200,1300,0),(200,400,400,200,0,1500)]),
 'm': dict(cols=[(190,140,80),(120,70,50),(176,72,64),(225,200,160),(150,100,60)], board=(70,80,95), t1='CAN 9 BLOCKS', t2='FILL THE HOLE?', t3='PERFECT FIT!',
           title='9 Wooden Blocks Fill The Hole Perfectly', hook='Do 9 wooden blocks fill the hole?', fast=True, nospoil=True, nocube=True, dt=0.33, dur=0.45,
           geom=[(0, 0, 300, 200, -1300, 0), (300, 0, 300, 300, 0, -1500), (0, 200, 200, 200, -1300, 0), (200, 200, 100, 200, 0, 1500), (0, 400, 300, 200, 0, 1500), (300, 300, 300, 100, 1300, 0), (300, 400, 150, 200, 0, 1500), (450, 400, 150, 100, 1300, 0), (450, 500, 150, 100, 1300, 0)]),
 'n': dict(cols=[(225,200,160),(150,100,60),(176,72,64),(215,160,95),(120,70,50),(190,140,80)], board=(60,90,70), t1='CAN 6 BLOCKS', t2='FILL THE HOLE?', t3='PERFECT FIT!',
           title='6 Wooden Blocks Fill The Hole Perfectly', hook='Do 6 wooden blocks fill the hole?', fast=True, nospoil=True, nocube=True, dt=0.4, dur=0.45,
           geom=[(0, 0, 400, 200, -1300, 0), (400, 0, 200, 300, 0, -1500), (0, 200, 200, 200, -1300, 0), (200, 200, 200, 200, 0, 1500), (0, 400, 400, 200, 0, 1500), (400, 300, 200, 300, 1300, 0)]),
 'c': dict(cols=[(215,160,95),(176,72,64),(205,185,150),(120,80,45)], board=(60,90,70), t1="4 BLOCKS.", t2="1 HOLE.", t3="SO SMOOTH!",
           title="4 Wood Blocks, 1 Hole: So Smooth", hook="4 wooden blocks, 1 hole. Do they fit?", off=[(1250,0),(0,1500),(-1250,0),(0,-1500)]),
}
def render_fit2(name, seed=1, var=None):
    V = VARS.get(var) if var else None
    FL = 0.45 if (V and V.get('fast') and not V.get('nospoil')) else 0.0
    T = (5.4 if (V and V.get('fast')) else 6.6) + FL
    L = 1000; X0 = 540 - L // 2; Y0 = 960 - L // 2
    HX0, HY0 = 540 - 300, 960 - 300; a, b = 360, 240
    bg = background()
    board = wood(L, L, V['board'] if (V and V.get('board')) else (96, 62, 40), 11, 0.30)  # BGR-ish brownish
    board = (board.astype(np.float32) * 0.55).astype(np.uint8)
    specs = [  # final x,y,w,h, off dx,dy, t_start, base colour (BGR), seed
        (HX0, HY0, a, b, -1250, 0, 0.0, (176, 72, 64), 21),       # rose wood (reddish)
        (HX0 + a, HY0, b, a, 0, -1500, 0.75, (215, 160, 95), 22),  # maple
        (HX0 + b, HY0 + a, a, b, 1250, 0, 1.5, (150, 100, 60), 23),  # walnut
        (HX0, HY0 + b, b, a, 0, 1500, 2.25, (205, 185, 150), 24),  # ash
    ]
    if V and V.get('geom'):
        specs = [(HX0 + g[0], HY0 + g[1], g[2], g[3], g[4], g[5], k * V.get('dt', 0.5), V['cols'][k % len(V['cols'])], 21 + k) for k, g in enumerate(V['geom'])]
    elif V and V.get('fast'):
        specs = [(sp[0], sp[1], sp[2], sp[3], V['off'][k][0], V['off'][k][1], [0.0, 0.5, 1.0, 1.5][k], V['cols'][k], sp[8]) for k, sp in enumerate(specs)]
    elif V:
        specs = [(sp[0], sp[1], sp[2], sp[3], V['off'][k][0], V['off'][k][1], sp[6], V['cols'][k], sp[8]) for k, sp in enumerate(specs)]
    texs = [wood(s[2], s[3], s[7], s[8], 0.28) for s in specs]
    cs = 120; ctex = wood(cs, cs, (70, 135, 85), 31, 0.25)
    cx0, cy0 = HX0 + b, HY0 + b
    DUR = V.get('dur', 0.5) if (V and V.get('fast')) else 0.6; land = [s[6] + DUR for s in specs]
    tc = (specs[-1][6] + DUR + 0.25) if (V and V.get('geom')) else (2.4 if (V and V.get('fast')) else 3.1)
    if V and V.get('fast'): T = tc + 1.7 + FL
    nfr = int(T * FPS)
    snd = []
    for k, tl in enumerate(land):
        snd.append((tl - 0.02, thock(0.35, 200 - (k % 6) * 10, 0.9, k)))
        snd.append((specs[k][6] + 0.05, whoosh(0.4, 0.12, k)))
    if not (V and V.get('nocube')): snd.append((tc + 0.30, thock(0.3, 320, 0.8, 9)))
    snd.append((tc + 0.42, chime(784.0, 1.2, 0.35))); snd.append((tc + 0.52, chime(1046.5, 1.2, 0.3)))
    snd.append((T - FL - 0.62, whoosh(0.55, 0.14, 7)))
    if FL:
        snd = [(a_ + FL, b_) for a_, b_ in snd]; snd.append((0.0, chime(1046.5, 0.6, 0.4))); snd.append((0.02, thock(0.3, 320, 0.9, 5)))
    w = Writer(f'{OUT}/{name}_s.mp4'); first = None; img = None
    shake_t = land + [tc + 0.30]
    for fi in range(nfr):
        t = fi / FPS; flash = FL and t < FL
        T_ = T - FL if FL else T
        t = (tc + 1.0) if flash else (t - FL)
        fr = bg.copy()
        # camera shake
        sx = sy = 0.0
        for ts in shake_t:
            d = t - ts
            if 0 <= d < 0.22: amp = 7 * (1 - d / 0.22); sx += amp * math.sin(d * 90); sy += amp * 0.6 * math.cos(d * 70)
        # board + hole
        blit(fr, board, X0 + sx, Y0 + sy, 0.0)
        hole = np.full((600, 600, 3), (10, 8, 14), np.uint8)
        gy, gx = np.mgrid[0:600, 0:600].astype(np.float32)
        ed = np.minimum(np.minimum(gx, 599 - gx), np.minimum(gy, 599 - gy))
        hole = (hole.astype(np.float32) * (0.55 + 0.45 * np.clip(ed / 80.0, 0, 1))[:, :, None]).astype(np.uint8)
        fr[int(HY0 + sy):int(HY0 + sy) + 600, int(HX0 + sx):int(HX0 + sx) + 600] = hole
        fade_out = 0.0 if flash else clamp((t - (T_ - 0.6)) / 0.6)
        for k, (fx, fy, pw, ph, dx, dy, ts, col, sd) in enumerate(specs):
            u = (t - ts) / DUR
            if fi == 0 and k == 0: u = 0.45
            if t < ts and fi != 0: continue
            e = ease_out_back(u, 1.0) if u < 1 else 1.0
            # exit: reverse slide
            if fade_out > 0: e = 1.0 - (fade_out ** 2)
            px = fx + dx * (1 - e) + sx; py = fy + dy * (1 - e) + sy
            lift = clamp(1 - e) * 1.0 + (0.12 if fade_out == 0 else 0)
            blit(fr, texs[k], px, py, min(1.2, lift))
        if t >= tc and not (V and V.get('nocube')):
            e = ease_out_back((t - tc) / 0.38, 1.6) if fade_out == 0 else 1.0 - fade_out ** 2
            s = clamp(e) * 1.0
            ss = max(8, int(cs * min(1.25, max(0.0, e))))
            ct = cv2.resize(ctex, (ss, ss))
            blit(fr, ct, cx0 + cs / 2 - ss / 2 + sx, cy0 + cs / 2 - ss / 2 + sy, clamp(1 - e) * 1.2)
        # shine sweep + gold outline after fit
        ts_ = tc + 0.45
        if ts_ <= t < ts_ + 0.8:
            u = (t - ts_) / 0.8; band = np.zeros((H, W), np.float32)
            xc = HX0 - 200 + u * 1000
            yy, xx = np.mgrid[HY0 - 20:HY0 + 620, HX0 - 20:HX0 + 620].astype(np.float32)
            dd = (xx - HX0 + (yy - HY0)) - (xc - HX0 + 0)
            m = np.exp(-(dd / 90.0) ** 2) * 0.35
            roi = fr[HY0 - 20:HY0 + 620, HX0 - 20:HX0 + 620].astype(np.float32)
            roi += 255 * m[:, :, None]
            fr[HY0 - 20:HY0 + 620, HX0 - 20:HX0 + 620] = np.clip(roi, 0, 255).astype(np.uint8)
        if tc + 0.4 <= t < T_ - 0.6 or flash:
            g = 0.5 + 0.5 * math.sin((t - tc) * 6)
            cv2.rectangle(fr, (HX0 - 4 + int(sx), HY0 - 4 + int(sy)), (HX0 + 604 + int(sx), HY0 + 604 + int(sy)), (255, int(200 + 30 * g), int(90 + 40 * g)), 5, cv2.LINE_AA)
        if t < tc + 0.3 or (FL == 0 and fade_out > 0.8) or (V and V.get("fast") and fade_out > 0.8): its = [(V["t1"] if V else "CAN 4 BLOCKS", 540, 245, 100, (255, 255, 255)), (V["t2"] if V else "CLOSE THE HOLE?", 540, 370, 100, (255, 214, 110))]
        else: its = [(V["t3"] if V else "PERFECT FIT!", 540, 300, 126, (130, 255, 170))]
        if flash: its = [('WAIT FOR IT...', 540, 300, 112, (255, 214, 110))]
        if (T_ - (1.4 if (V and V.get('fast')) else 2.4)) < t < T_ - 0.5 and not flash: its.append(("Follow for more", 540, 1590, 54, (255, 220, 130)))
        img = text_frame(fr, its); first = img if first is None else first; w.write(img)
    # loop crossfade not needed: exit slide returns to empty hole; frame0 shows piece mid-slide
    w.close(); dur = w.n / FPS
    wavp = f'{OUT}/{name}.wav'; mix_audio(snd, dur, wavp)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{name}_s.mp4', '-i', wavp, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/{name}.mp4'], check=True)
    os.remove(f'{OUT}/{name}_s.mp4'); os.remove(wavp)
    meta = dict(title=V["title"] if V else "4 Wooden Blocks Close The Hole Perfectly", description=DESC.format(hook=V["hook"] if V else "Do 4 wooden blocks fit the hole?"), tags=TAGS + ["wood", "perfect fit", "satisfying", "asmr", "oddly satisfying"])
    json.dump(meta, open(f'{OUT}/{name}.json', 'w'))
    print(name, 'sec', round(dur, 1))


if __name__ == '__main__':
    render_fit2(sys.argv[1], 1, sys.argv[2] if len(sys.argv) > 2 else None)
