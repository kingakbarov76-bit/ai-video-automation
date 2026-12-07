"""Wave 5: shaded wooden ball hops down wooden steps and drops into a notch (2.5D look, thock sounds)."""
import sys, os, math, json, subprocess
import numpy as np, cv2
import gen
from gen import W, H, FPS, text_frame, Writer, DESC, TAGS
from wave3 import wood, blit, thock, chime, mix_audio, clamp
OUT = gen.OUT
R = 66; NSTEP = 9; SW = 180; DX = 84; Y0 = 600; DY = 140; X0 = 150

def bgwarm():
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top = np.array([60, 150, 235], np.float32); bot = np.array([25, 95, 195], np.float32)  # RGB orange
    top = np.array([240, 165, 85], np.float32); bot = np.array([200, 110, 55], np.float32)
    img = top * (1 - y) + bot * y
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :, None]; v = 1 - 0.18 * (xx ** 2 + (2 * y - 1) ** 2)
    return np.clip(img * np.broadcast_to(v, (H, W, 1)), 0, 255).astype(np.uint8)

def sphere(tex, ang):
    d = 2 * R; ys, xs = np.mgrid[-R:R, -R:R].astype(np.float32) + 0.5
    r2 = xs ** 2 + ys ** 2; m = r2 <= R * R; z = np.sqrt(np.maximum(R * R - r2, 0))
    c, s = math.cos(ang), math.sin(ang); xr = c * xs - s * ys; yr = s * xs + c * ys
    th = tex.shape[0]
    mapx = (np.arcsin(np.clip(xr / R, -1, 1)) / math.pi + 0.5) * (tex.shape[1] - 1)
    mapy = (np.arcsin(np.clip(yr / R, -1, 1)) / math.pi + 0.5) * (th - 1)
    col = cv2.remap(tex, mapx.astype(np.float32), mapy.astype(np.float32), cv2.INTER_LINEAR).astype(np.float32)
    n = np.stack([xs, ys, z], -1) / R; L = np.array([-0.45, -0.6, 0.66], np.float32); L /= np.linalg.norm(L)
    dif = 0.38 + 0.8 * np.clip(n @ L, 0, 1); Hh = L + np.array([0, 0, 1], np.float32); Hh /= np.linalg.norm(Hh)
    spec = np.clip(n @ Hh, 0, 1) ** 38 * 0.55
    rim = (1 - n[..., 2]) ** 3 * 0.25
    out = np.clip(col * (dif - rim)[..., None] + 255 * spec[..., None], 0, 255)
    a = np.clip((R - np.sqrt(r2)) * 1.5, 0, 1)
    return out, a

def render(name):
    dt = 0.36; t0 = 0.5
    stepx = [X0 + i * DX for i in range(NSTEP)]; stepy = [Y0 + i * DY for i in range(NSTEP)]
    bg = bgwarm(); tex = wood(256, 256, (190, 70, 60), 5, 0.2)
    steps = [wood(SW, 1500, (225 - (i % 3) * 18, 175 - (i % 3) * 14, 120 - (i % 3) * 10), 40 + i, 0.25) for i in range(NSTEP)]
    hit = [t0 + i * dt for i in range(NSTEP)]   # landing time on step i (i>=1); ball starts on step 0 at hit[0]
    tend = hit[-1] + 0.5; T = tend + 1.7; nfr = int(T * FPS)
    snd = []
    for i in range(1, NSTEP): snd.append((hit[i] - 0.015, thock(0.3, 190 + i * 14, 0.8, i)))
    snd.append((hit[0] - 0.015, thock(0.3, 180, 0.6, 0)))
    snd.append((tend + 0.1, thock(0.35, 150, 0.9, 99))); snd.append((tend + 0.22, chime(784, 1.2, 0.4))); snd.append((tend + 0.34, chime(1046.5, 1.2, 0.35)))
    w = Writer(f'{OUT}/{name}_s.mp4')
    def pos(t):
        if t < hit[0]:
            u = clamp((t - (hit[0] - 0.4)) / 0.4); return stepx[0] + SW / 2, stepy[0] - R - (1 - u) ** 2 * 800, 0
        if t >= hit[-1]:
            u = (t - hit[-1]) / 0.5
            return stepx[-1] + SW / 2 + (DX * 0.0), stepy[-1] - R + min(u, 1) ** 2 * (R * 1.6), 1
        i = min(int((t - hit[0]) / dt), NSTEP - 2); u = (t - hit[i]) / dt
        x = stepx[i] + SW / 2 + u * DX; ground = stepy[i] + u * DY
        return x, ground - R - 4 * u * (1 - u) * 170, 0
    ang = 0.0; lastx = None
    for fi in range(nfr):
        t = fi / FPS; fr = bg.copy()
        fade = clamp((t - (T - 0.5)) / 0.5)
        for i in range(NSTEP):
            a = (t - hit[i]); sink = 10 * math.exp(-a * 16) if 0 <= a < 0.4 else 0
            blit(fr, steps[i], stepx[i], stepy[i] + sink, 0.0)
        # notch on last step
        nx = stepx[-1] + SW / 2
        cv2.ellipse(fr, (int(nx), int(stepy[-1] + 4)), (R + 6, 16), 0, 0, 360, (35, 18, 10), -1, cv2.LINE_AA)
        bx, by, falling = pos(t)
        if lastx is not None: ang += (bx - lastx) / R
        lastx = bx
        # shadow
        gy = stepy[min(NSTEP - 1, max(0, int((t - hit[0]) / dt)))] if not falling else stepy[-1]
        sh = fr.copy(); cv2.ellipse(sh, (int(bx), int(gy + 6)), (int(R * 0.9), 12), 0, 0, 360, (40, 25, 15), -1, cv2.LINE_AA); fr = cv2.addWeighted(sh, 0.45, fr, 0.55, 0)
        sp, al = sphere(tex, ang); x0, y0 = int(bx - R), int(by - R)
        ys0, xs0 = max(0, y0), max(0, x0); ye, xe = min(H, y0 + 2 * R), min(W, x0 + 2 * R)
        if ye > ys0 and xe > xs0:
            sub = sp[ys0 - y0:ye - y0, xs0 - x0:xe - x0]; aa = al[ys0 - y0:ye - y0, xs0 - x0:xe - x0, None]
            roi = fr[ys0:ye, xs0:xe].astype(np.float32)
            if falling:
                hole = clamp((by - (stepy[-1] - R)) / (R * 1.6)); aa = aa * (1 - hole * 0.0)
                # clip ball at notch line: hide the part below the step top
                cut = int(stepy[-1] + 4) - ys0
                aa[max(0, cut):] = 0
            fr[ys0:ye, xs0:xe] = np.clip(roi * (1 - aa) + sub * aa, 0, 255).astype(np.uint8)
        if falling and t > tend:
            g = clamp((t - tend) / 0.6); ov = fr.copy(); cv2.circle(ov, (int(nx), int(stepy[-1])), int(60 + 260 * g), (255, 230, 150), 8, cv2.LINE_AA)
            fr = cv2.addWeighted(ov, 0.6 * (1 - g), fr, 1 - 0.6 * (1 - g), 0)
        if fade > 0: fr = (fr.astype(np.float32) * (1 - 0.0 * fade)).astype(np.uint8)
        items = [("WATCH THE BALL", 540, 230, 112, (255, 255, 255)), ("FIND THE HOLE!", 540, 350, 100, (60, 30, 15))]
        if t > tend: items = [("HOLE IN ONE!", 540, 300, 126, (255, 255, 255))]
        img = text_frame(fr, items); w.write(img)
    w.close(); dur = w.n / FPS
    wavp = f'{OUT}/{name}.wav'; mix_audio(snd, dur, wavp)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{name}_s.mp4', '-i', wavp, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/{name}.mp4'], check=True)
    os.remove(f'{OUT}/{name}_s.mp4'); os.remove(wavp)
    meta = dict(title="Wooden Ball Hops Down 9 Steps Into The Hole", description=DESC.format(hook="Will the wooden ball hit the hole?").replace("physics simulation", "animation").replace("A new satisfying simulation every day", "A new satisfying video every day"), tags=["shorts", "satisfying", "wood", "asmr", "oddly satisfying", "relaxing", "ball"])
    json.dump(meta, open(f'{OUT}/{name}.json', 'w')); print(name, 'sec', round(dur, 1))

if __name__ == '__main__':
    render(sys.argv[1])
