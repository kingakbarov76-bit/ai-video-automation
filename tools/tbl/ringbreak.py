"""Ring Break: a neon ring disc is eaten away by a bouncing ball while a counter drops 2000 -> 0.
Original Tiny Bounce Lab simulation. Usage: python3 ringbreak.py out.mp4 [seed] [duration_s]"""
import sys, math, subprocess, wave, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ringbreak.mp4"
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
DUR = float(sys.argv[3]) if len(sys.argv) > 3 else 18.0
FPS = 30
W, H = 540, 960          # simulation grid, upscaled 2x to 1080x1920
CX, CY = 270, 500
R0, RMAX = 88, 262       # orb radius, full disc radius
NB = 120                 # angle bins (visualizer-like steps)
TOT = 2000
FONT = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
FONT_X = "/usr/share/fonts/truetype/google-fonts/Poppins-ExtraBold.ttf"
if not os.path.exists(FONT_X): FONT_X = FONT
rng = np.random.default_rng(SEED)

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
dx, dy = xx - CX, yy - CY
rad = np.sqrt(dx * dx + dy * dy)
ang = (np.arctan2(dy, dx) + np.pi)                         # 0..2pi
binmap = np.minimum((ang / (2 * np.pi) * NB).astype(np.int32), NB - 1)
# rainbow by angle (like a colour wheel), line pattern by radius
hue = (ang / (2 * np.pi) * 179 + SEED * 20) % 180
hsv = np.stack([hue, np.full_like(hue, 255), np.full_like(hue, 255)], -1).astype(np.uint8)
base_rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB).astype(np.float32) / 255.0
PERIOD = 3.0
lines = 0.5 + 0.5 * np.cos(rad / PERIOD * 2 * np.pi)
lines = np.clip((lines - 0.25) * 2.2, 0, 1) ** 1.2         # thin bright lines on dark gaps
shade = np.clip(1.15 - (rad - R0) / (RMAX * 1.6), 0.35, 1.15)   # a bit brighter near the orb
disc_rgb = base_rgb * lines[..., None] * shade[..., None]
rng2 = np.random.default_rng(5)
stars = np.zeros((H, W), np.float32)
for _ in range(90):
    stars[rng2.integers(0, H), rng2.integers(0, W)] = rng2.uniform(0.3, 1.0)
stars = cv2.GaussianBlur(stars, (0, 0), 0.8) * 4

Rb = np.full(NB, float(RMAX))
bin_ang = (np.arange(NB) + 0.5) / NB * 2 * np.pi - np.pi   # centre angle of each bin

def area_frac(R): return float(np.mean((np.clip(R, R0, RMAX) ** 2 - R0 ** 2)) / (RMAX ** 2 - R0 ** 2))

# ball
BR = 15
bx, by = 60.0, 230.0
vx, vy = 120.0, 260.0
G = 640.0          # pull toward the disc centre, so the ball keeps coming back to bite
FLOOR, LW, RW = 905, 18, W - 18
events = []               # (time, remaining_count) bite events for audio
T_END = DUR - 1.3         # count hits zero here, then the disc regrows (loop)
frames_n = int(DUR * FPS)
cap = []

def bite(th, amt, wid):
    d = np.abs(((bin_ang - th + np.pi) % (2 * np.pi)) - np.pi)
    Rb[:] = np.maximum(R0, Rb - amt * np.exp(-(d / wid) ** 2))

def render(t, R, cnt, ball, regrow):
    Rpix = R[binmap]
    m = (rad <= Rpix) & (rad >= R0 - 2)
    img = stars[..., None] * np.array([0.7, 0.8, 1.0], np.float32)
    img = np.repeat(stars[..., None], 3, -1) * np.array([0.7, 0.8, 1.0], np.float32)
    img = img + disc_rgb * m[..., None]
    # soft glow just beyond the eaten edge and around the orb
    edge = np.exp(-np.clip(rad - Rpix, 0, None) / 6.0) * (rad > Rpix) * (Rpix > R0 + 2)
    img += edge[..., None] * base_rgb * 0.35
    og = np.exp(-np.clip(rad - R0, 0, None) / 16.0) * (rad > R0)
    pulse = 0.75 + 0.25 * math.sin(t * 6)
    img += og[..., None] * np.array([0.95, 0.9, 1.0], np.float32) * 0.55 * pulse
    orb = (rad <= R0)
    img[orb] = np.array([0.03, 0.03, 0.05], np.float32)
    rim = np.exp(-((rad - R0) / 2.2) ** 2)
    img += rim[..., None] * 0.7
    if ball is not None:
        d2 = np.sqrt((xx - ball[0]) ** 2 + (yy - ball[1]) ** 2)
        img += (np.exp(-np.clip(d2 - BR, 0, None) / 7.0) * (d2 > BR))[..., None] * np.array([1.0, 0.85, 0.4], np.float32) * 0.6
        img[d2 <= BR] = np.array([1.0, 0.97, 0.8], np.float32)
    img = np.clip(img, 0, 1)
    big = cv2.resize((img * 255).astype(np.uint8), (W * 2, H * 2), interpolation=cv2.INTER_CUBIC)
    pil = Image.fromarray(big); d = ImageDraw.Draw(pil)
    f_n = ImageFont.truetype(FONT_X, 150 if cnt >= 1000 else 150)
    s = str(cnt)
    d.text((CX * 2, CY * 2), s, font=f_n, fill=(255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(20, 20, 40))
    f_t = ImageFont.truetype(FONT_X, 70)
    d.text((540, 250), "CAN THE BALL DESTROY", font=f_t, fill=(255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    d.text((540, 335), "ALL 2000 RINGS?", font=f_t, fill=(255, 215, 90), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    f_s = ImageFont.truetype(FONT, 44)
    d.text((540, 1610), "rings left" if cnt > 0 else "ALL GONE!", font=f_s, fill=(255, 255, 255) if cnt > 0 else (110, 255, 160), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    f_h = ImageFont.truetype(FONT, 38)
    d.text((540, 1840), "@TinyBounceLab", font=f_h, fill=(200, 200, 220), anchor="mm")
    return np.array(pil)

ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "/tmp/_rb_noaudio.mp4"], stdin=subprocess.PIPE)
SUB = 4
last_bite = -1.0
for fi in range(frames_n):
    t = fi / FPS
    regrow = t > T_END + 0.5
    if t <= T_END + 0.5:
        # target curve: eased countdown that reaches 0 at T_END
        target = max(0.0, 1 - (t / T_END)) ** 1.15 if t < T_END else 0.0
        for _ in range(SUB):
            dt = 1 / FPS / SUB
            ddx0, ddy0 = bx - CX, by - CY; d0 = max(1.0, math.hypot(ddx0, ddy0))
            vx -= G * ddx0 / d0 * dt; vy -= G * ddy0 / d0 * dt; bx += vx * dt; by += vy * dt
            if bx < LW + BR: bx = LW + BR; vx = abs(vx)
            if bx > RW - BR: bx = RW - BR; vx = -abs(vx)
            if by > FLOOR - BR: by = FLOOR - BR; vy = -abs(vy)
            if by < 175: by = 175; vy = abs(vy)
            ddx, ddy = bx - CX, by - CY
            dist = math.hypot(ddx, ddy); th = math.atan2(ddy, ddx)
            k = min(NB - 1, int((th + np.pi) / (2 * np.pi) * NB))
            if dist < Rb[k] + BR and Rb[k] > R0 + 1:
                nx, ny = ddx / dist, ddy / dist
                vn = vx * nx + vy * ny
                if vn < 0:
                    vx -= 2 * vn * nx; vy -= 2 * vn * ny
                    sp = math.hypot(vx, vy); lim = 470
                    if sp < 330: vx *= 330 / max(sp, 1); vy *= 330 / max(sp, 1)
                    if sp > lim: vx *= lim / sp; vy *= lim / sp
                    vx += rng.uniform(-90, 90); vy += rng.uniform(-90, 90)
                bx = CX + nx * (Rb[k] + BR + 1); by = CY + ny * (Rb[k] + BR + 1)
                bite(th, rng.uniform(30, 52), rng.uniform(0.22, 0.42))
                if t - last_bite > 0.09:
                    events.append((t, int(area_frac(Rb) * TOT))); last_bite = t
        # keep the countdown on schedule: gentle global erosion if the ball is slow
        af = area_frac(Rb)
        if af > target + 0.03:
            Rb[:] = np.maximum(R0, Rb - (af - target - 0.03) * 60 * (RMAX - R0) / 60.0 / 4)
        if t >= T_END: Rb[:] = R0
        cnt = int(round(area_frac(Rb) * TOT)) if t < T_END else 0
        ball = (bx, by) if t < T_END else None
    else:
        u = (t - (T_END + 0.5)) / (DUR - T_END - 0.5)          # 0..1 regrow
        Rb2 = np.maximum(R0, R0 + (RMAX - R0) * min(1.0, u * 1.0) ** 0.7 * np.ones(NB))
        cnt = int(round(area_frac(Rb2) * TOT)); ball = None
        Rb_draw = Rb2
    fr = render(t, Rb if not regrow else Rb_draw, cnt, ball, regrow)
    ff.stdin.write(fr.tobytes())
ff.stdin.close(); ff.wait()

# ---- audio: pentatonic pings on every bite, rising as the disc empties, soft pad, final chord
SR = 44100
au = np.zeros(int(DUR * SR) + SR, np.float32)
penta = [0, 2, 4, 7, 9]
def ping(t0, f, a=0.35, d=0.35):
    n = int(d * SR); tt = np.arange(n) / SR
    s = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 9) * a
    i = int(t0 * SR); au[i:i + n] += s[:len(au) - i]
for (te, c) in events:
    prog = 1 - c / TOT
    step = int(prog * 14); f = 220 * 2 ** ((penta[step % 5] + 12 * (step // 5)) / 12)
    ping(te, f)
tt = np.arange(len(au)) / SR
pad = 0.05 * (np.sin(2 * np.pi * 110 * tt) + 0.5 * np.sin(2 * np.pi * 164.8 * tt)) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * tt))
au += pad.astype(np.float32)
for f in (261.6, 329.6, 392.0, 523.3): ping(T_END, f, 0.22, 1.2)
au = au[:int(DUR * SR)]
au = np.tanh(au * 1.3) * 0.85
with wave.open("/tmp/_rb.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((au * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/_rb_noaudio.mp4", "-i", "/tmp/_rb.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", OUT], check=True)
print("done", OUT, "bites", len(events))
