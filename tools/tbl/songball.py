"""Song Ball: a glowing ball bounces INSIDE a dark orb; every bounce plays the next note of a public-domain melody
and eats the neon rings around the orb at the bounce point while the counter drops 2000 -> 0.
Original Tiny Bounce Lab simulation (own palette, own synth). Usage: python3 songball.py out.mp4 [seed] [duration_s]"""
import sys, math, subprocess, wave, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/songball.mp4"
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
FPS = 30
W, H = 540, 960
CX, CY = 270, 480
R0, RMAX = 128, 570
BR = 11                     # ball radius
RIN = R0 - BR               # ball centre touches this radius at a bounce
NB = 200
TOT = 2000
BPM = 150.0
BEAT = 60.0 / BPM
FONT_X = "/usr/share/fonts/truetype/google-fonts/Poppins-ExtraBold.ttf"
FONT = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
if not os.path.exists(FONT_X): FONT_X = FONT
rng = np.random.default_rng(SEED)

# ---- melody: Jingle Bells chorus x2 (public domain, 1857). (start_s, midi, dur_s)
E5, G5, C5, D5, F5 = 76, 79, 72, 74, 77
CHORUS = [(E5,1),(E5,1),(E5,2),(E5,1),(E5,1),(E5,2),(E5,1),(G5,1),(C5,1.5),(D5,.5),(E5,4),
          (F5,1),(F5,1),(F5,1.5),(F5,.5),(F5,1),(E5,1),(E5,1),(E5,.5),(E5,.5),
          (E5,1),(D5,1),(D5,1),(E5,1),(D5,2),(G5,2)]
T0 = 0.9                    # ball flies in during the first 0.9 s (motion from frame 1)
MEL = []; _b = 0.0
for rep in range(1):
    for m_, d_ in CHORUS:
        MEL.append((_b * BEAT + T0, m_, d_ * BEAT)); _b += d_
MEL[-1] = (MEL[-1][0], C5, 2.5)
SONG_END = MEL[-1][0] + MEL[-1][2] * 0.4
DUR = float(sys.argv[3]) if len(sys.argv) > 3 else SONG_END + 2.0
T_END = SONG_END
frames_n = int(DUR * FPS)

# ---- bounce points: constant ball speed, chord length follows the note length (so rhythm == bounces)
V = 300.0
pts = []; ang_i = rng.uniform(-math.pi, math.pi); direction = 1
for i, (t_, m_, d_) in enumerate(MEL):
    if i > 0:
        dt = t_ - MEL[i - 1][0]
        chord = min(max(V * dt, min(130.0, 60.0 + 200.0 * dt)) * rng.uniform(0.9, 1.1), 2 * RIN * 0.985)
        dlt = 2 * math.asin(chord / (2 * RIN))
        if i % 9 == 0: direction = -direction                   # only an occasional change of direction
        ang_i += dlt * direction
    a_ = (ang_i + math.pi) % (2 * math.pi) - math.pi
    pts.append((t_, a_, CX + RIN * math.cos(a_), CY + RIN * math.sin(a_)))

def ball_pos(t):
    if t <= pts[0][0]:
        u = min(1.0, max(0.0, (t - (pts[0][0] - 0.9)) / 0.9))      # fly in from near the centre to the first bounce point
        return (CX + 20) + (pts[0][2] - CX - 20) * u, (CY - 10) + (pts[0][3] - CY + 10) * u
    for i in range(len(pts) - 1):
        if pts[i][0] <= t < pts[i + 1][0]:
            u = (t - pts[i][0]) / (pts[i + 1][0] - pts[i][0])
            return pts[i][2] + (pts[i + 1][2] - pts[i][2]) * u, pts[i][3] + (pts[i + 1][3] - pts[i][3]) * u
    return pts[-1][2], pts[-1][3]

# ---- static layers
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
dx, dy = xx - CX, yy - CY
rad = np.sqrt(dx * dx + dy * dy)
th = np.arctan2(dy, dx)
binmap = np.minimum(((th + np.pi) / (2 * np.pi) * NB).astype(np.int32), NB - 1)
u_ = ((np.arctan2(dx, -dy) % (2 * np.pi)) / (2 * np.pi))
_stops = np.array([[0.10, 0.28, 1.0], [0.62, 0.15, 1.0], [1.0, 0.38, 0.12], [1.0, 0.72, 0.15], [0.10, 0.28, 1.0]], np.float32)
_xs = [0, .25, .5, .75, 1.0]
base_rgb = np.stack([np.interp(u_, _xs, _stops[:, c]) for c in range(3)], -1).astype(np.float32)
lines = 0.5 + 0.5 * np.cos(rad / 2.6 * 2 * np.pi)
lines = np.clip((lines - 0.2) * 2.0, 0, 1) ** 1.1
shade = np.clip(1.25 - (rad - R0) / 520.0, 0.45, 1.25)
disc_rgb = base_rgb * lines[..., None] * shade[..., None]
rng2 = np.random.default_rng(7)
stars = np.zeros((H, W), np.float32)
for _ in range(110): stars[rng2.integers(0, H), rng2.integers(0, W)] = rng2.uniform(0.3, 1.0)
stars = cv2.GaussianBlur(stars, (0, 0), 0.8) * 4
_FULL = float(((rad >= R0) & (rad <= RMAX)).sum())
def area_frac(R): return float(((rad >= R0) & (rad <= np.clip(R, R0, RMAX)[binmap])).sum()) / _FULL
orb_in = rad <= R0
orb_col = np.zeros((H, W, 3), np.float32)
orb_col[...] = np.array([0.035, 0.03, 0.06], np.float32) + (np.clip(rad / R0, 0, 1) ** 3)[..., None] * np.array([0.08, 0.04, 0.12], np.float32)
parts = [[rng.uniform(0, W), rng.uniform(0, H), rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(0, 6.28)] for _ in range(16)]
bins_i = np.arange(NB)

def hue_col(i):
    c = cv2.cvtColor(np.uint8([[[(i * 29) % 180, 200, 255]]]), cv2.COLOR_HSV2RGB)[0, 0].astype(np.float32) / 255.0
    return c

def render(t, R, cnt, note_i):
    Rpix = R[binmap]
    m = (rad <= Rpix) & (rad >= R0 - 2)
    img = np.repeat(stars[..., None], 3, -1) * np.array([0.7, 0.8, 1.0], np.float32)
    img = img + disc_rgb * m[..., None]
    edge = np.exp(-np.clip(rad - Rpix, 0, None) / 7.0) * (rad > Rpix) * (Rpix > R0 + 2)
    img += edge[..., None] * base_rgb * 0.45
    og = np.exp(-np.clip(rad - R0, 0, None) / 24.0) * (rad > R0)
    img += og[..., None] * np.array([1.0, 0.92, 1.0], np.float32) * 0.42
    img[orb_in] = orb_col[orb_in]
    img += (np.exp(-((rad - R0) / 2.4) ** 2) * 0.55)[..., None]
    for p in parts:
        px = (p[0] + p[2] * t) % W; py = (p[1] + p[3] * t) % H
        d2 = np.sqrt((xx - px) ** 2 + (yy - py) ** 2)
        col = np.array([1.0, 0.4, 0.8], np.float32) if p[4] < 3 else np.array([0.4, 0.9, 1.0], np.float32)
        img += (np.exp(-(d2 / 2.2) ** 2) * (0.5 + 0.5 * math.sin(t * 3 + p[4])))[..., None] * col * (rad > Rpix + 2)[..., None]
    # ball with comet tail, inside the orb; colour changes at every bounce (local windows keep this fast)
    col = hue_col(note_i)
    def glow(px, py, sig, amp, core=None):
        x0, x1 = int(max(0, px - 40)), int(min(W, px + 41)); y0, y1 = int(max(0, py - 40)), int(min(H, py + 41))
        if x1 <= x0 or y1 <= y0: return
        d2 = np.sqrt((xx[y0:y1, x0:x1] - px) ** 2 + (yy[y0:y1, x0:x1] - py) ** 2)
        g = np.exp(-(d2 / sig) ** 2) * amp * orb_in[y0:y1, x0:x1]
        img[y0:y1, x0:x1] += g[..., None] * col
        if core:
            sel = (d2 <= core) & orb_in[y0:y1, x0:x1]
            img[y0:y1, x0:x1][sel] = np.clip(col * 0.4 + 0.7, 0, 1)
    for k in range(18, 0, -1):
        px, py = ball_pos(t - k * 0.02)
        glow(px, py, BR * (1 - k / 22.0) * 1.5, (1 - k / 19.0) ** 1.6 * 0.9)
    px, py = ball_pos(t)
    glow(px, py, BR * 2.2, 0.55)
    glow(px, py, BR * 1.2, 0.9, core=BR)
    img = np.clip(img, 0, 1)
    big = cv2.resize((img * 255).astype(np.uint8), (W * 2, H * 2), interpolation=cv2.INTER_CUBIC)
    pil = Image.fromarray(big); d = ImageDraw.Draw(pil)
    d.text((CX * 2, CY * 2 + 4), str(cnt), font=ImageFont.truetype(FONT_X, 112), fill=(255, 255, 255), anchor="mm", stroke_width=2, stroke_fill=(30, 30, 60))
    d.text((540, 235), "JINGLE BELLS", font=ImageFont.truetype(FONT_X, 78), fill=(255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    d.text((540, 325), "WAIT FOR THE LAST NOTE", font=ImageFont.truetype(FONT, 46), fill=(255, 215, 90), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    d.text((540, 1850), "@TinyBounceLab", font=ImageFont.truetype(FONT, 36), fill=(215, 215, 235), anchor="mm")
    return np.array(pil)

def spectrum():
    a = rng.uniform(0, 1, NB); k = np.array([1, 2, 1], float); k /= k.sum()
    a = np.convolve(np.r_[a[-1:], a, a[:1]], k, mode="valid")
    return ((a - a.min()) / (a.max() - a.min() + 1e-6)) ** 1.4

ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "/tmp/_sb_noaudio.mp4"], stdin=subprocess.PIPE)
spec_now = spectrum() * 0.3; spec_tgt = spec_now.copy(); bump = np.zeros(NB); nxt = 0; last_beat = -1; note_i = 0
for fi in range(frames_n):
    t = fi / FPS
    if t < T_END:
        bi = int(t / BEAT)
        if bi != last_beat: last_beat = bi; spec_tgt = spectrum() * 0.3
        while nxt < len(pts) and t >= pts[nxt][0]:
            kb = int((pts[nxt][1] + math.pi) / (2 * math.pi) * NB) % NB
            dd = np.minimum(np.abs(bins_i - kb), NB - np.abs(bins_i - kb))
            bump = np.maximum(bump, np.exp(-(dd / 2.6) ** 2)); note_i = nxt; nxt += 1
        bump *= 0.9; spec_now += (spec_tgt - spec_now) * 0.3
        tt_ = max(0.0, (t - T0) / (T_END - T0)); target = (1 - tt_) ** 1.1
        base = R0 + (RMAX - R0) * math.sqrt(max(target, 0))
        amp = (RMAX - R0) * 0.3 * min(1.0, target * 3 + 0.12) * min(1.0, tt_ * 6)       # full disc and 2000 until the song starts
        Rb = np.clip(base + (spec_now + bump - 0.4) * 2 * amp, R0, RMAX)
        if t < T0: Rb = np.full(NB, float(RMAX))
        cnt = int(round(area_frac(Rb) * TOT)) if t >= T0 else TOT
        Rdraw = Rb
    else:
        if t < T_END + 0.35: Rdraw = np.full(NB, float(R0)); cnt = 0
        else:
            uu = max(0.0, (t - T_END - 0.35) / (DUR - T_END - 0.35))
            Rdraw = np.full(NB, R0 + (RMAX - R0) * min(1, uu) ** 0.7); cnt = int(round(area_frac(Rdraw) * TOT))
    ff.stdin.write(render(t, Rdraw, cnt, note_i).tobytes())
ff.stdin.close(); ff.wait()

# ---- own synth: bell on every bounce (exact bounce times), sleigh shaker + soft kick, pad, final chord
SR = 44100
au = np.zeros(int(DUR * SR) + SR, np.float32)
def add(t0, s):
    i = int(t0 * SR); n = min(len(s), len(au) - i)
    if n > 0: au[i:i + n] += s[:n]
def bell(t0, f, d, a=0.3):
    n = int(min(d + 0.7, 1.8) * SR); tt = np.arange(n) / SR
    env = np.exp(-tt * (3.2 if d < 1.2 else 1.8))
    s_ = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * 2 * f * tt) + 0.12 * np.sin(2 * np.pi * 3 * f * tt)) * env * a
    s_[:40] *= np.linspace(0, 1, 40); add(t0, s_)
def shaker(t0):
    n = int(0.07 * SR); tt = np.arange(n) / SR
    add(t0, rng.normal(0, 1, n).astype(np.float32) * np.exp(-tt * 55) * 0.05)
def kick(t0):
    n = int(0.22 * SR); tt = np.arange(n) / SR
    add(t0, np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-tt * 30)) / SR) * np.exp(-tt * 10) * 0.35)
for (t0, m_, d_) in MEL: bell(t0, 440 * 2 ** ((m_ - 69) / 12), d_)
tb = T0
while tb < SONG_END:
    shaker(tb); shaker(tb + BEAT / 2)
    if int(round((tb - T0) / BEAT)) % 2 == 0: kick(tb)
    tb += BEAT
tt = np.arange(len(au)) / SR
au += (0.025 * (np.sin(2 * np.pi * 130.8 * tt) + 0.5 * np.sin(2 * np.pi * 196 * tt))).astype(np.float32)
for f in (261.6, 329.6, 392.0, 523.3): bell(T_END - 0.05, f, 2.0, 0.16)
au = au[:int(DUR * SR)]; au = np.tanh(au * 1.4) * 0.85
with wave.open("/tmp/_sb.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((au * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/_sb_noaudio.mp4", "-i", "/tmp/_sb.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", OUT], check=True)
print("done", OUT, "dur", DUR)
