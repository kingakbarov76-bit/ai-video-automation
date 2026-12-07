"""Wave 6: Red vs Blue ball race down two step tracks; winner drops into its notch first. Short loop (~5.5 s)."""
import sys, os, math, json, subprocess
import numpy as np, cv2
import gen, wave5
from gen import W, H, FPS, text_frame, Writer, DESC
from wave3 import wood, blit, thock, chime, mix_audio, clamp
OUT = gen.OUT
R = 54; wave5.R = R
NSTEP = 8; SW = 150; DX = 40; Y0 = 560; DY = 150; XL = 50; XR = 580

def bg():
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]; x = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
    left = np.array([120, 40, 45], np.float32) * (1 - y) + np.array([70, 20, 28], np.float32) * y
    right = np.array([35, 55, 130], np.float32) * (1 - y) + np.array([18, 28, 80], np.float32) * y
    m = np.clip((x - 0.5) * 40 + 0.5, 0, 1)
    img = left * (1 - m) + right * m
    return np.clip(img, 0, 255).astype(np.uint8)

def render(name, win='red'):
    t0 = 0.5
    slow = [0.28] * 4 + [0.5] * 3; fast = [0.34] * 7
    red_dts, blue_dts = (fast, slow) if win == 'red' else (slow, fast)
    def hits(dts):
        h = [t0]
        for d in dts: h.append(h[-1] + d)
        return h
    H_ = {'red': hits(red_dts), 'blue': hits(blue_dts)}
    X = {'red': XL, 'blue': XR}
    tex = {'red': wood(256, 256, (215, 50, 50), 5, 0.15), 'blue': wood(256, 256, (50, 100, 225), 7, 0.15)}
    steps = {k: [wood(SW, 1500, (220 - (i % 2) * 20, 175 - (i % 2) * 16, 120 - (i % 2) * 12), 40 + i + (0 if k == 'red' else 20), 0.25) for i in range(NSTEP)] for k in X}
    tend = {k: H_[k][-1] + 0.5 for k in X}; tfin = max(tend.values()); T = tfin + 1.9; nfr = int(T * FPS)
    snd = []
    for k, f in (('red', 180), ('blue', 235)):
        for i, ht in enumerate(H_[k]): snd.append((ht - 0.015, thock(0.3, f + i * 12, 0.7, i + (0 if k == 'red' else 50))))
        snd.append((tend[k] + 0.1, thock(0.35, 150, 0.9, 99)))
    wk = win; snd.append((tend[wk] + 0.2, chime(784, 1.2, 0.4))); snd.append((tend[wk] + 0.32, chime(1046.5, 1.2, 0.35)))
    base = bg(); w = Writer(f'{OUT}/{name}_s.mp4')
    def pos(k, t):
        h = H_[k]; sx = [X[k] + i * DX for i in range(NSTEP)]; sy = [Y0 + i * DY for i in range(NSTEP)]
        if t < h[0]:
            u = clamp((t - (h[0] - 0.4)) / 0.4); return sx[0] + SW / 2, sy[0] - R - (1 - u) ** 2 * 800, 0
        if t >= h[-1]:
            u = (t - h[-1]) / 0.5; return sx[-1] + SW / 2, sy[-1] - R + min(u, 1) ** 2 * (R * 1.6), 1
        i = 0
        while i < NSTEP - 2 and t >= h[i + 1]: i += 1
        u = (t - h[i]) / (h[i + 1] - h[i]); x = sx[i] + SW / 2 + u * DX; g = sy[i] + u * DY
        return x, g - R - 4 * u * (1 - u) * 150, 0
    lastx = {k: None for k in X}; ang = {k: 0.0 for k in X}
    for fi in range(nfr):
        t = fi / FPS; fr = base.copy()
        for k in X:
            for i in range(NSTEP):
                a = t - H_[k][i]; sink = 10 * math.exp(-a * 16) if 0 <= a < 0.4 else 0
                blit(fr, steps[k][i], X[k] + i * DX, Y0 + i * DY + sink, 0.0)
            nx = X[k] + (NSTEP - 1) * DX + SW / 2; ny = Y0 + (NSTEP - 1) * DY
            cv2.ellipse(fr, (int(nx), int(ny + 4)), (R + 6, 16), 0, 0, 360, (30, 15, 10), -1, cv2.LINE_AA)
        for k in X:
            bx, by, falling = pos(k, t)
            if lastx[k] is not None: ang[k] += (bx - lastx[k]) / R
            lastx[k] = bx
            sp, al = wave5.sphere(tex[k], ang[k]); x0, y0 = int(bx - R), int(by - R)
            ys0, xs0 = max(0, y0), max(0, x0); ye, xe = min(H, y0 + 2 * R), min(W, x0 + 2 * R)
            if ye > ys0 and xe > xs0:
                sub = sp[ys0 - y0:ye - y0, xs0 - x0:xe - x0]; aa = al[ys0 - y0:ye - y0, xs0 - x0:xe - x0, None].copy()
                if falling:
                    cut = int(Y0 + (NSTEP - 1) * DY + 4) - ys0; aa[max(0, cut):] = 0
                roi = fr[ys0:ye, xs0:xe].astype(np.float32)
                fr[ys0:ye, xs0:xe] = np.clip(roi * (1 - aa) + sub * aa, 0, 255).astype(np.uint8)
        if t > tend[wk]:
            g = clamp((t - tend[wk]) / 0.6); ov = fr.copy(); nx = X[wk] + (NSTEP - 1) * DX + SW / 2
            cv2.circle(ov, (int(nx), int(Y0 + (NSTEP - 1) * DY)), int(60 + 260 * g), (255, 235, 160), 8, cv2.LINE_AA)
            fr = cv2.addWeighted(ov, 0.6 * (1 - g), fr, 1 - 0.6 * (1 - g), 0)
        q = [("RED OR BLUE?", 540, 230, 120, (255, 255, 255)), ("WHO REACHES THE HOLE FIRST?", 540, 370, 62, (255, 225, 140))]
        items = q
        if tend[wk] + 0.15 < t < T - 0.7:
            col = (255, 110, 110) if wk == 'red' else (120, 170, 255)
            items = [(f"{wk.upper()} WINS!", 540, 300, 132, col)]
        img = text_frame(fr, items); w.write(img)
    w.close(); dur = w.n / FPS
    wavp = f'{OUT}/{name}.wav'; mix_audio(snd, dur, wavp)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{name}_s.mp4', '-i', wavp, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/{name}.mp4'], check=True)
    os.remove(f'{OUT}/{name}_s.mp4'); os.remove(wavp)
    meta = dict(title="Red or Blue? Which Ball Reaches The Hole First?", description="Red or blue?\n\nComment your guess before the end!\nA new satisfying video every day. Subscribe to Tiny Bounce Lab.\n\nMade with code: every video is an original animation.\n#shorts #satisfying #oddlysatisfying #asmr", tags=["shorts", "satisfying", "oddly satisfying", "asmr", "race", "red vs blue", "relaxing", "ball"])
    json.dump(meta, open(f'{OUT}/{name}.json', 'w')); print(name, 'sec', round(dur, 1))

if __name__ == '__main__':
    render(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'red')
