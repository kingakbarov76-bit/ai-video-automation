"""Wave 4: 'guess the song' - a ball hops across 5 coloured pads, each hit plays a note of a public-domain melody (Ode to Joy)."""
import sys, os, math, json, subprocess
import numpy as np, cv2
import gen
from gen import W, H, FPS, text_frame, Writer, DESC, TAGS
from wave3 import background, thock, mix_audio, clamp
OUT = gen.OUT
NOTES = {'C': 523.25, 'D': 587.33, 'E': 659.25, 'F': 698.46, 'G': 783.99}
PX = {'C': 170, 'D': 355, 'E': 540, 'F': 725, 'G': 910}
COL = {'C': (235, 80, 80), 'D': (245, 150, 60), 'E': (245, 215, 80), 'F': (90, 205, 120), 'G': (80, 150, 245)}
MEL = "EEFGGFEDCCDEEDD"
PY = 1180; PW = 172; PH = 74; R = 46

def marimba(f, dur=0.9, vol=0.5):
    sr = 44100; n = int(sr * dur); t = np.arange(n) / sr
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 5.5) + 0.35 * np.sin(2 * np.pi * f * 3.9 * t) * np.exp(-t * 16) + 0.12 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 9)) * vol

def render(name):
    dt = 0.32; t0 = 0.45                      # first hit time
    hits = [t0 + i * dt for i in range(len(MEL))]
    T = hits[-1] + 1.55; nfr = int(T * FPS)
    bg = background(); w = Writer(f'{OUT}/{name}_s.mp4')
    snd = []
    for tm, ch in zip(hits, MEL): snd += [(tm - 0.01, marimba(NOTES[ch])), (tm - 0.01, thock(0.2, 300, 0.25, 3))]
    snd.append((hits[-1] + 0.35, marimba(NOTES['C'] * 1.0, 1.2, 0.4)))
    pos = []  # ball path: list of (t, x) keyframes at hits
    def ball_at(t):
        # before first hit: falling from above onto first pad; after last: bounce away upward
        xs = [PX[c] for c in MEL]
        if t < hits[0]:
            u = (t - (hits[0] - 0.45)) / 0.45
            u = max(u, 0.0)
            return xs[0], PY - R - PH / 2 - (1 - u) ** 2 * 900 + 0
        if t >= hits[-1]:
            u = (t - hits[-1]) / 0.6
            return xs[-1] + u * 120, PY - R - PH / 2 - (4 * u * (1 - u) * 260 if u < 1 else 0) - max(0, u - 0.7) * 2600 * (u - 0.7)
        i = int((t - hits[0]) / dt); i = min(i, len(MEL) - 2)
        u = (t - hits[i]) / dt
        x = xs[i] + (xs[i + 1] - xs[i]) * u
        dist = abs(xs[i + 1] - xs[i]); ap = 260 + dist * 0.30
        return x, PY - R - PH / 2 - 4 * u * (1 - u) * ap
    for fi in range(nfr):
        t = fi / FPS; fr = bg.copy()
        # pads
        for ch, px in PX.items():
            last = max([tm for tm, c in zip(hits, MEL) if c == ch and tm <= t] or [-9]); a = t - last
            squash = 14 * math.exp(-a * 14) if 0 <= a < 0.5 else 0
            glow = math.exp(-a * 6) if 0 <= a < 1.0 else 0
            col = np.array(COL[ch], np.float32); c2 = tuple(int(v) for v in np.clip(col * (0.55 + 0.45 * glow) + 90 * glow, 0, 255))
            x0, x1 = px - PW // 2, px + PW // 2; y0 = PY - PH // 2 + int(squash); y1 = PY + PH // 2
            sh = fr[y0 + 14:y1 + 14, x0 + 6:x1 + 6].astype(np.float32) * 0.45; fr[y0 + 14:y1 + 14, x0 + 6:x1 + 6] = sh.astype(np.uint8)
            cv2.rectangle(fr, (x0, y0), (x1, y1), c2, -1, cv2.LINE_AA)
            cv2.rectangle(fr, (x0, y0), (x1, y0 + 10), tuple(min(255, int(v) + 60) for v in c2), -1)
            if glow > 0.05:
                ov = fr.copy(); cv2.circle(ov, (px, PY - 60), int(90 + 90 * (1 - glow)), c2, 6, cv2.LINE_AA)
                fr = cv2.addWeighted(ov, 0.55 * glow, fr, 1 - 0.55 * glow, 0)
        # ball + trail
        for k in range(5, 0, -1):
            bx, by = ball_at(t - k * 0.018); cv2.circle(fr, (int(bx), int(by)), int(R * (1 - k * 0.12)), (200 - k * 25, 200 - k * 25, 215 - k * 20), -1, cv2.LINE_AA)
        bx, by = ball_at(t)
        cv2.circle(fr, (int(bx) + 6, int(by) + 8), R, (20, 20, 30), -1, cv2.LINE_AA)
        cv2.circle(fr, (int(bx), int(by)), R, (245, 245, 250), -1, cv2.LINE_AA)
        cv2.circle(fr, (int(bx) - 10, int(by) - 11), 10, (255, 255, 255), -1, cv2.LINE_AA)
        items = [("GUESS THE SONG", 540, 300, 118, (255, 214, 110))]
        if t > hits[-1] + 0.2: items = [("DID YOU GET IT?", 540, 300, 118, (130, 255, 170))]
        elif t > hits[4]: items.append(("Comment the name!", 540, 430, 66, (255, 255, 255)))
        img = text_frame(fr, items); w.write(img)
    w.close(); dur = w.n / FPS
    wavp = f'{OUT}/{name}.wav'; mix_audio(snd, dur, wavp)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{name}_s.mp4', '-i', wavp, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/{name}.mp4'], check=True)
    os.remove(f'{OUT}/{name}_s.mp4'); os.remove(wavp)
    meta = dict(title="Guess The Song The Ball Plays", description=DESC.format(hook="Can you guess the song?").replace("physics simulation", "animation").replace("A new satisfying simulation every day", "A new satisfying video every day"), tags=["shorts", "satisfying", "guess the song", "oddly satisfying", "asmr", "relaxing", "music", "marimba"])
    json.dump(meta, open(f'{OUT}/{name}.json', 'w')); print(name, 'sec', round(dur, 1))

if __name__ == '__main__':
    render(sys.argv[1])
