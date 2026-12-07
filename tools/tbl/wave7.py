"""Wave 7: seamless loop. Wooden ball ping-pongs between two see-saw planks; end frame == start frame, text constant."""
import sys, os, math, json, subprocess
import numpy as np, cv2
import gen, wave5
from gen import W, H, FPS, text_frame, Writer
from wave3 import wood, thock, chime, mix_audio, clamp
OUT = gen.OUT
R = 62; wave5.R = R
PL, PT = 440, 46          # plank length / thickness
XL, XR, YC = 290, 790, 1230
CYC = 1.0; NCYC = 6

def ease(u): u = clamp(u); return u * u * (3 - 2 * u)

def tilt(sp):                       # plank angle (deg) as function of time since ball landed on it (0..1)
    if sp < 0.09: return -11 * ease(sp / 0.09)
    if sp < 0.15: return -11 + 28 * ease((sp - 0.09) / 0.06)
    return 17 * math.exp(-(sp - 0.15) * 6.5) * (1 - ease((sp - 0.15) / 0.8))

def plank_img(seed):
    t = wood(PL, PT, (205, 150, 95), seed, 0.25)
    t = cv2.copyMakeBorder(t, 0, 10, 0, 0, cv2.BORDER_CONSTANT, value=(120, 78, 45))   # darker front edge
    return t

def draw_plank(fr, tex, cx, cy, ang):
    h, w = tex.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0); M[0, 2] += cx - w / 2; M[1, 2] += cy - h / 2
    big = cv2.warpAffine(tex, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    m = cv2.warpAffine(np.full((h, w), 255, np.uint8), M, (W, H), flags=cv2.INTER_LINEAR)
    a = (m.astype(np.float32) / 255)[..., None]
    return np.clip(fr * (1 - a) + big * a, 0, 255).astype(np.uint8)

def render(name):
    bg = wave5.bgwarm(); tex = wood(256, 256, (190, 70, 60), 5, 0.2)
    pls = [plank_img(11), plank_img(12)]
    T = CYC * NCYC; nfr = int(T * FPS); off = 0.62      # start in mid-air so frame 0 already moves
    snd = []
    for k in range(-1, NCYC + 1):
        snd.append((k * CYC - off + 0.0 - 0.01, thock(0.3, 300, 0.8, abs(k) * 2)))
        snd.append((k * CYC - off + 0.5 - 0.01, thock(0.3, 392, 0.8, abs(k) * 2 + 1001)))
    snd = [(t, s) for t, s in snd if -0.01 <= t < T]
    w = Writer(f'{OUT}/{name}_s.mp4'); lastx = None; ang = 0.0
    top = YC - PT / 2 - R + 6
    for fi in range(nfr):
        t = fi / FPS; s = (t + off) % CYC            # s=0 landing on left plank, 0.5 landing on right
        fr = bg.copy()
        aL = tilt(s % 1.0); aR = tilt((s - 0.5) % 1.0)
        # stands
        for cx in (XL, XR):
            cv2.fillConvexPoly(fr, np.array([[cx - 70, YC + 90], [cx + 70, YC + 90], [cx, YC + 6]], np.int32), (110, 65, 35), cv2.LINE_AA)
        fr = draw_plank(fr, pls[0], XL, YC, -aL); fr = draw_plank(fr, pls[1], XR, YC, -aR)
        # ball
        if s < 0.5:     # on L at 0..0.09 dwell, then arc L->R landing at 0.5
            if s < 0.09: bx, by = XL, top + (11 * ease(s / 0.09)) * 1.5
            else:
                u = (s - 0.09) / 0.41; bx = XL + (XR - XL) * u; by = top - 470 * 4 * u * (1 - u)
        else:
            s2 = s - 0.5
            if s2 < 0.09: bx, by = XR, top + (11 * ease(s2 / 0.09)) * 1.5
            else:
                u = (s2 - 0.09) / 0.41; bx = XR + (XL - XR) * u; by = top - 470 * 4 * u * (1 - u)
        if lastx is not None: dx = bx - lastx; dx = dx if abs(dx) < 400 else 0; ang += dx / R
        lastx = bx
        sh = fr.copy(); cv2.ellipse(sh, (int(bx), int(YC + 100)), (int(R * (1.0 - 0.0)), 14), 0, 0, 360, (40, 25, 15), -1, cv2.LINE_AA); fr = cv2.addWeighted(sh, 0.35, fr, 0.65, 0)
        sp, al = wave5.sphere(tex, ang); x0, y0 = int(bx - R), int(by - R)
        ys0, xs0 = max(0, y0), max(0, x0); ye, xe = min(H, y0 + 2 * R), min(W, x0 + 2 * R)
        sub = sp[ys0 - y0:ye - y0, xs0 - x0:xe - x0]; aa = al[ys0 - y0:ye - y0, xs0 - x0:xe - x0, None]
        roi = fr[ys0:ye, xs0:xe].astype(np.float32); fr[ys0:ye, xs0:xe] = np.clip(roi * (1 - aa) + sub * aa, 0, 255).astype(np.uint8)
        items = [("CAN YOU SPOT", 540, 230, 112, (255, 255, 255)), ("WHERE IT LOOPS?", 540, 360, 112, (255, 235, 150))]
        w.write(text_frame(fr, items))
    w.close(); dur = w.n / FPS
    wavp = f'{OUT}/{name}.wav'; mix_audio(snd, dur, wavp)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}/{name}_s.mp4', '-i', wavp, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/{name}.mp4'], check=True)
    os.remove(f'{OUT}/{name}_s.mp4'); os.remove(wavp)
    meta = dict(title="Can You Spot Where This Loop Starts?", description="Can you spot where this loop restarts?\n\nComment the second you noticed!\nA new satisfying video every day. Subscribe to Tiny Bounce Lab.\n\nMade with code: every video is an original animation.\n#shorts #satisfying #oddlysatisfying #seamlessloop #asmr", tags=["shorts", "satisfying", "oddly satisfying", "seamless loop", "loop", "asmr", "relaxing", "ball"])
    json.dump(meta, open(f'{OUT}/{name}.json', 'w')); print(name, 'sec', round(dur, 1))

if __name__ == '__main__':
    render(sys.argv[1])
