"""Wave 9: two balls (half-cycle offset), denser melody. Glossy ball hops down 5 colour pads (pentatonic melody) and arcs back to pad 0. End frame == start frame."""
import sys, os, math, json, subprocess
import numpy as np, cv2
import gen, wave5, wave4
from gen import W, H, FPS, text_frame, Writer
from wave3 import thock, mix_audio, clamp
OUT = gen.OUT
R = 56; wave5.R = R
CYC = 2.0; NCYC = 3
PADS = [(270, 700), (810, 930), (270, 1160), (810, 1390), (540, 1620)]      # pad top-centre
COLS = [(235, 80, 90), (250, 150, 55), (250, 215, 70), (80, 210, 130), (80, 150, 250)]
FREQ = [523.25, 587.33, 659.25, 783.99, 880.0]
HITS = [0.0, 0.35, 0.70, 1.05, 1.40]               # contact times inside a cycle (pad0 at 0 / 2.0)
PW, PH = 270, 56

def background():
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = np.array([10, 60, 70], np.float32) * (1 - y) + np.array([6, 22, 34], np.float32) * y
    img = np.broadcast_to(img, (H, W, 3)).copy()
    rng = np.random.RandomState(7)
    ov = img.copy()
    for _ in range(26):
        cx, cy, r = rng.randint(0, W), rng.randint(0, H), rng.randint(40, 150)
        c = rng.choice([0, 1, 2]); col = [(40, 170, 170), (60, 110, 220), (200, 80, 160)][c]
        cv2.circle(ov, (cx, cy), r, col, -1, cv2.LINE_AA)
    ov = cv2.GaussianBlur(ov, (0, 0), 35)
    return np.clip(img * 0.8 + ov * 0.25, 0, 255).astype(np.uint8)

def ball_pos(s):
    s = s % CYC
    pts = [(HITS[i], PADS[i]) for i in range(5)] + [(CYC, PADS[0])]
    for i in range(5):
        t0, (x0, y0) = pts[i]; t1, (x1, y1) = pts[i + 1]
        if t0 <= s < t1:
            u = (s - t0) / (t1 - t0); hgt = 160 if i < 4 else 560
            x = x0 + (x1 - x0) * u
            if i == 4: x = x0 + (x1 - x0) * u + 120 * math.sin(math.pi * u) * 0     # straight arc back
            y = (y0 + (y1 - y0) * u) - R - 4 * hgt * u * (1 - u)
            return x, y, i
    return PADS[0][0], PADS[0][1] - R, 0

def tex_for(c):
    t = np.zeros((256, 256, 3), np.float32); yy = np.linspace(0, 1, 256, dtype=np.float32)[:, None]
    band = 1 + 0.16 * np.sin(yy * 40) + 0.0 * np.zeros((256, 256), np.float32)
    for k in range(3): t[..., k] = np.broadcast_to(c[k] * band, (256, 256))
    return np.clip(t, 0, 255).astype(np.uint8)

def render(name):
    bg = background(); texs = [tex_for(c) for c in COLS]
    T = CYC * NCYC; nfr = int(T * FPS); off = 0.17
    snd = []
    for k in range(-1, NCYC + 1):
        for i in range(5):
            for dl in (0.0, 1.0):
                tm = k * CYC + HITS[i] + dl - off - 0.01
                if -0.01 <= tm < T:
                    snd.append((tm, wave4.marimba(FREQ[i] * (1.0 if dl == 0 else 1.0), 0.9, 0.38))); snd.append((tm, thock(0.15, 300 + 20 * i, 0.2, i + 3)))
    w = Writer(f'{OUT}/{name}_s.mp4')
    for fi in range(nfr):
        t = fi / FPS; s = (t + off) % CYC; fr = bg.copy()
        rings = []
        for i, (px, py) in enumerate(PADS):
            since = min((s - HITS[i]) % CYC, (s - HITS[i] - 1.0) % CYC)
            sink = 16 * math.exp(-since * 14) if since < 0.5 else 0
            glow = math.exp(-since * 6) if since < 0.7 else 0
            x0, y0 = int(px - PW / 2), int(py + sink)
            col = COLS[i]; dark = tuple(int(c * 0.55) for c in col)
            cv2.rectangle(fr, (x0, y0 + 18), (x0 + PW, y0 + PH + 18), dark, -1, cv2.LINE_AA)
            cv2.rectangle(fr, (x0, y0), (x0 + PW, y0 + PH), tuple(int(min(255, c + 40 * glow)) for c in col), -1, cv2.LINE_AA)
            cv2.rectangle(fr, (x0 + 10, y0 + 8), (x0 + PW - 10, y0 + 18), tuple(int(min(255, c + 70)) for c in col), -1, cv2.LINE_AA)
            if since < 0.45: rings.append((px, py, col, since / 0.45))
        for px, py, col, g in rings:
            ov = fr.copy(); cv2.ellipse(ov, (int(px), int(py + 4)), (int(PW / 2 + 160 * g), int(24 + 50 * g)), 0, 0, 360, col, 5, cv2.LINE_AA)
            fr = cv2.addWeighted(ov, 0.7 * (1 - g), fr, 1 - 0.7 * (1 - g), 0)
        # ball with ghost trail
        for dl in (0.0, 1.0):
          for j in (6, 4, 2, 0):
            sj = s - dl - 0.018 * j; bx, by, seg = ball_pos(sj)
            colidx = seg
            sp, al = wave5.sphere(texs[colidx], (sj * 9) % (2 * math.pi)); x0, y0 = int(bx - R), int(by - R)
            ys0, xs0 = max(0, y0), max(0, x0); ye, xe = min(H, y0 + 2 * R), min(W, x0 + 2 * R)
            if ye > ys0 and xe > xs0:
                sub = sp[ys0 - y0:ye - y0, xs0 - x0:xe - x0]; aa = al[ys0 - y0:ye - y0, xs0 - x0:xe - x0, None] * (1.0 if j == 0 else 0.18)
                roi = fr[ys0:ye, xs0:xe].astype(np.float32); fr[ys0:ye, xs0:xe] = np.clip(roi * (1 - aa) + sub * aa, 0, 255).astype(np.uint8)
        items = [("2 BALLS. 1 LOOP.", 540, 190, 108, (255, 255, 255)), ("SPOT THE RESTART!", 540, 310, 96, (130, 240, 230))]
        w.write(text_frame(fr, items))
    w.close(); dur = w.n / FPS
    wavp = f'{OUT}/{name}.wav'; mix_audio(snd, dur, wavp)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{name}_s.mp4', '-i', wavp, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/{name}.mp4'], check=True)
    os.remove(f'{OUT}/{name}_s.mp4'); os.remove(wavp)
    meta = dict(title="Two Balls, One Endless Loop - Spot The Restart!", description="Two balls, one endless loop. Can you spot where it restarts?\n\nComment the second you noticed!\nA new satisfying video every day. Subscribe to Tiny Bounce Lab.\n\nMade with code: every video is an original animation.\n#shorts #satisfying #oddlysatisfying #seamlessloop #asmr", tags=["shorts", "satisfying", "oddly satisfying", "seamless loop", "loop", "asmr", "relaxing", "ball", "music"])
    json.dump(meta, open(f'{OUT}/{name}.json', 'w')); print(name, 'sec', round(dur, 1))

if __name__ == '__main__':
    render(sys.argv[1])
