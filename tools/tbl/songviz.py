"""Song Breakout: neon ring disc eaten away note by note while a public-domain melody plays and a counter drops 2000 -> 0.
Original Tiny Bounce Lab simulation (own palette, own synth music). Usage: python3 songviz.py out.mp4 [seed] [duration_s]"""
import sys, math, subprocess, wave, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/songviz.mp4"
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
DUR = float(sys.argv[3]) if len(sys.argv) > 3 else 22.0
FPS = 30
W, H = 540, 960
CX, CY = 270, 480
R0, RMAX = 92, 570
NB = 96
TOT = 2000
BPM = 140.0
BEAT = 60.0 / BPM
FONT_X = "/usr/share/fonts/truetype/google-fonts/Poppins-ExtraBold.ttf"
FONT = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
if not os.path.exists(FONT_X): FONT_X = FONT
rng = np.random.default_rng(SEED)

E5, G5, C5, D5, F5 = 76, 79, 72, 74, 77
CHORUS = [(E5,1),(E5,1),(E5,2),(E5,1),(E5,1),(E5,2),(E5,1),(G5,1),(C5,1.5),(D5,.5),(E5,4),
          (F5,1),(F5,1),(F5,1.5),(F5,.5),(F5,1),(E5,1),(E5,1),(E5,.5),(E5,.5),
          (E5,1),(D5,1),(D5,1),(E5,1),(D5,2),(G5,2)]
MEL = []; _b = 0.0
for rep in range(2):
    for m_, d_ in CHORUS:
        MEL.append((_b * BEAT + 0.7, m_, d_ * BEAT)); _b += d_
    if rep == 0: _b += 0.0
MEL[-1] = (MEL[-1][0], C5, 2.5)          # final note resolves to C
SONG_END = MEL[-1][0] + MEL[-1][2]
PITCHES = sorted({m for _, m, _ in MEL})

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
dx, dy = xx - CX, yy - CY
rad = np.sqrt(dx * dx + dy * dy)
th = np.arctan2(dy, dx)                                    # -pi..pi, 0 = right, +pi/2 = down
binmap = np.minimum(((th + np.pi) / (2 * np.pi) * NB).astype(np.int32), NB - 1)
# palette around the circle: top blue -> left violet -> bottom orange -> right yellow -> back through teal
u = ((np.arctan2(dx, -dy) % (2 * np.pi)) / (2 * np.pi))    # 0 at top, counter-clockwise via left
hue01 = np.interp(u, [0, .25, .5, .75, 1], [.60, .76, 1.02, 1.12, 1.60]) + (SEED % 5) * 0.02
hsv = np.stack([(hue01 % 1) * 179, np.full_like(hue01, 235), np.full_like(hue01, 255)], -1).astype(np.uint8)
base_rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB).astype(np.float32) / 255.0
PERIOD = 2.6
lines = 0.5 + 0.5 * np.cos(rad / PERIOD * 2 * np.pi)
lines = np.clip((lines - 0.2) * 2.0, 0, 1) ** 1.1
shade = np.clip(1.25 - (rad - R0) / 520.0, 0.45, 1.25)
disc_rgb = base_rgb * lines[..., None] * shade[..., None]

rng2 = np.random.default_rng(7)
stars = np.zeros((H, W), np.float32)
for _ in range(110): stars[rng2.integers(0, H), rng2.integers(0, W)] = rng2.uniform(0.3, 1.0)
stars = cv2.GaussianBlur(stars, (0, 0), 0.8) * 4

_vis = ((rad >= R0) & (rad <= RMAX))
_FULL = float(_vis.sum())
def area_frac(R):
    """share of the ring pixels that are still VISIBLE on screen, so the counter matches what the viewer sees"""
    return float(((rad >= R0) & (rad <= np.clip(R, R0, RMAX)[binmap])).sum()) / _FULL

# beat-driven "spectrum": every beat each bin gets a new target height (spatially smooth), then eases to it
frames_n = int(DUR * FPS)
T_END = min(DUR - 1.4, SONG_END)
bins_i = np.arange(NB)
def spectrum():
    a = rng.uniform(0, 1, NB)
    k = np.array([1, 2, 3, 2, 1], float); k /= k.sum()
    a = np.convolve(np.r_[a[-2:], a, a[:2]], k, mode="valid")
    a = (a - a.min()) / (a.max() - a.min() + 1e-6)
    return a ** 1.4
spec_now = spectrum(); spec_tgt = spectrum()
Rb = np.full(NB, float(RMAX))
events = []                                                 # beat times for audio, with the remaining count
parts = [[rng.uniform(0, W), rng.uniform(0, H), rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(0, 6.28)] for _ in range(16)]
comet = 0.0

def render(t, R, cnt, regrow):
    Rpix = R[binmap]
    m = (rad <= Rpix) & (rad >= R0 - 2)
    img = np.repeat(stars[..., None], 3, -1) * np.array([0.7, 0.8, 1.0], np.float32)
    img = img + disc_rgb * m[..., None]
    edge = np.exp(-np.clip(rad - Rpix, 0, None) / 7.0) * (rad > Rpix) * (Rpix > R0 + 2)
    img += edge[..., None] * base_rgb * 0.45
    og = np.exp(-np.clip(rad - R0, 0, None) / 22.0) * (rad > R0)
    ph = (t / BEAT) % 1.0
    pulse = 0.8 + 0.35 * math.exp(-ph * 5)
    img += og[..., None] * np.array([1.0, 0.95, 1.0], np.float32) * 0.5 * pulse
    img[rad <= R0] = np.array([0.03, 0.03, 0.05], np.float32)
    rim = np.exp(-((rad - R0) / 2.4) ** 2)
    img += rim[..., None] * 0.8
    # comet circling the orb + drifting sparkles
    ca = t * 2.2; cr = R0 + 20 + 10 * math.sin(t * 3)
    cx, cy = CX + cr * math.cos(ca), CY + cr * math.sin(ca)
    for j in range(10):
        a2 = ca - j * 0.12; r2 = cr
        px, py = CX + r2 * math.cos(a2), CY + r2 * math.sin(a2)
        d2 = np.sqrt((xx - px) ** 2 + (yy - py) ** 2)
        img += (np.exp(-(d2 / (3.5 - j * 0.25)) ** 2) * (1 - j / 10))[..., None] * np.array([1.0, 0.9, 0.3], np.float32)
    for p in parts:
        px = (p[0] + p[2] * t) % W; py = (p[1] + p[3] * t) % H
        tw = 0.5 + 0.5 * math.sin(t * 3 + p[4])
        d2 = np.sqrt((xx - px) ** 2 + (yy - py) ** 2)
        col = np.array([1.0, 0.4, 0.8], np.float32) if p[4] < 3 else np.array([0.4, 0.9, 1.0], np.float32)
        img += (np.exp(-(d2 / 2.2) ** 2) * tw)[..., None] * col * (rad > Rpix + 2)[..., None]
    img = np.clip(img, 0, 1)
    big = cv2.resize((img * 255).astype(np.uint8), (W * 2, H * 2), interpolation=cv2.INTER_CUBIC)
    pil = Image.fromarray(big); d = ImageDraw.Draw(pil)
    f_n = ImageFont.truetype(FONT_X, 108)
    d.text((CX * 2, CY * 2 + 4), str(cnt), font=f_n, fill=(255, 255, 255), anchor="mm", stroke_width=2, stroke_fill=(30, 30, 60))
    f_t = ImageFont.truetype(FONT_X, 78)
    d.text((540, 235), "JINGLE BELLS", font=f_t, fill=(255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    d.text((540, 325), "WAIT FOR THE LAST NOTE", font=ImageFont.truetype(FONT, 46), fill=(255, 215, 90), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    f_h = ImageFont.truetype(FONT, 36)
    d.text((540, 1850), "@TinyBounceLab", font=f_h, fill=(215, 215, 235), anchor="mm")
    return np.array(pil)

ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "/tmp/_rv_noaudio.mp4"], stdin=subprocess.PIPE)
last_beat = -1
bump = np.zeros(NB); nxt = 0
pitch_bin = {m: int(((-math.pi / 2 + i * 2 * math.pi / len(PITCHES)) + math.pi) / (2 * math.pi) * NB) % NB for i, m in enumerate(PITCHES)}
for fi in range(frames_n):
    t = fi / FPS
    if t < T_END:
        bi = int(t / BEAT)
        if bi != last_beat:
            last_beat = bi; spec_tgt = spectrum() * 0.35
        while nxt < len(MEL) and t >= MEL[nxt][0]:
            kb = pitch_bin[MEL[nxt][1]]
            dd = np.minimum(np.abs(bins_i - kb), NB - np.abs(bins_i - kb))
            bump = np.maximum(bump, np.exp(-(dd / 5.0) ** 2) * 1.0)
            events.append(t); nxt += 1
        bump *= 0.9
        spec_now += (spec_tgt - spec_now) * 0.3
        spec_now = np.maximum(spec_now, 0)
        target = (1 - t / T_END) ** 1.1
        base = R0 + (RMAX - R0) * math.sqrt(max(target, 0))
        amp = (RMAX - R0) * 0.34 * min(1.0, target * 3 + 0.12) * min(1.0, t / 1.5) ** 1.5      # starts as a full disc: first frame reads 2000
        base = base + amp * (1.0 - min(1.0, t / 1.5))
        Rb = np.clip(base + (spec_now + bump - 0.45) * 2 * amp, R0, RMAX)
        cnt = int(round(area_frac(Rb) * TOT))
        regrow = False; Rdraw = Rb
    else:
        uu = min(1.0, (t - T_END) / (DUR - T_END))
        if t < T_END + 0.4: Rdraw = np.full(NB, float(R0)); cnt = 0
        else:
            uu = max(0.0, (t - T_END - 0.4) / (DUR - T_END - 0.4))
            Rdraw = np.full(NB, R0 + (RMAX - R0) * min(1, uu) ** 0.7); cnt = int(round(area_frac(Rdraw) * TOT))
    ff.stdin.write(render(t, Rdraw, cnt, False).tobytes())
ff.stdin.close(); ff.wait()

# ---- own synth music: kick every beat, hat on off-beats, rising pentatonic arpeggio, pad, final chord
SR = 44100
au = np.zeros(int(DUR * SR) + SR, np.float32)
def add(t0, s):
    i = int(t0 * SR); n = min(len(s), len(au) - i)
    if n > 0: au[i:i + n] += s[:n]
def bell(t0, f, d, a=0.3):
    n = int(min(d + 0.7, 1.8) * SR); tt = np.arange(n) / SR
    env = np.exp(-tt * (3.2 if d < 1.2 else 1.8))
    s_ = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * 2 * f * tt) + 0.12 * np.sin(2 * np.pi * 3 * f * tt)) * env * a
    s_[:40] *= np.linspace(0, 1, 40)
    add(t0, s_)
def shaker(t0):
    n = int(0.07 * SR); tt = np.arange(n) / SR
    add(t0, rng.normal(0, 1, n).astype(np.float32) * np.exp(-tt * 55) * 0.05)
def kick(t0):
    n = int(0.22 * SR); tt = np.arange(n) / SR
    f = 50 + 90 * np.exp(-tt * 30); ph = 2 * np.pi * np.cumsum(f) / SR
    add(t0, np.sin(ph) * np.exp(-tt * 10) * 0.35)
for (t0, m_, d_) in MEL:
    bell(t0, 440 * 2 ** ((m_ - 69) / 12), d_)
tb = 0.7
while tb < SONG_END:
    shaker(tb); shaker(tb + BEAT / 2)
    if int(round((tb - 0.7) / BEAT)) % 2 == 0: kick(tb)
    tb += BEAT
tt = np.arange(len(au)) / SR
au += (0.025 * (np.sin(2 * np.pi * 130.8 * tt) + 0.5 * np.sin(2 * np.pi * 196 * tt))).astype(np.float32)
for f in (261.6, 329.6, 392.0, 523.3): bell(T_END - 0.05, f, 2.0, 0.16)
au = au[:int(DUR * SR)]; au = np.tanh(au * 1.4) * 0.85
with wave.open("/tmp/_rv.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((au * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/_rv_noaudio.mp4", "-i", "/tmp/_rv.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", OUT], check=True)
print("done", OUT)
