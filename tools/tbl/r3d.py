"""Real-3D renderer for Tiny Bounce Lab: moderngl (EGL/llvmpipe) + pybullet physics.
Lit PBR-ish spheres/boxes, shadow map, fresnel rim, gradient sky, ACES tonemap, motion blur by subframes."""
import math, os, subprocess, numpy as np, moderngl, pybullet as pb
from PIL import Image, ImageDraw, ImageFont
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'fonts')
_fc = {}
def font(sz, w='Bold'):
    k = (sz, w)
    if k not in _fc: _fc[k] = ImageFont.truetype(f'{FD}/Poppins-{w}.ttf', sz)
    return _fc[k]


def overlay(img, lines):
    im = Image.fromarray(img); d = ImageDraw.Draw(im, 'RGBA')
    for (t, y, sz, col, w) in lines:
        f = font(sz, w); tw = d.textlength(t, font=f); x = (W - tw) / 2
        d.text((x + 3, y + 5), t, font=f, fill=(0, 0, 0, 140)); d.text((x, y), t, font=f, fill=col)
    return np.array(im)


W, H = 1080, 1920
VS = """#version 330
uniform mat4 mvp; uniform mat4 lmvp; uniform mat4 model;
in vec3 p; in vec3 n; out vec3 wn; out vec3 wp; out vec4 lp;
void main(){ vec4 w = model*vec4(p,1); wp=w.xyz; wn=mat3(model)*n; lp=lmvp*w; gl_Position=mvp*w; }"""
FS = """#version 330
uniform vec3 col; uniform vec3 cam; uniform vec3 ldir; uniform sampler2D sh; uniform float rough; uniform float metal; uniform float emis;
in vec3 wn; in vec3 wp; in vec4 lp; out vec4 o;
float shadow(){ vec3 q=lp.xyz/lp.w*0.5+0.5; if(q.x<0||q.x>1||q.y<0||q.y>1) return 1.0; float s=0.0; float b=0.0025;
 for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++){ float d=texture(sh,q.xy+vec2(i,j)/2048.0*1.6).r; s+= (q.z-b>d)?0.0:1.0;} return s/25.0; }
void main(){
 vec3 N=normalize(wn); vec3 V=normalize(cam-wp); vec3 L=normalize(-ldir); vec3 Hh=normalize(L+V);
 float nl=max(dot(N,L),0.0); float sh_=shadow();
 vec3 sky=mix(vec3(0.10,0.09,0.14),vec3(0.65,0.6,0.58),N.y*0.5+0.5);
 float fres=pow(1.0-max(dot(N,V),0.0),4.0);
 vec3 F0=mix(vec3(0.04),col,metal); vec3 F=F0+(1.0-F0)*fres;
 float a=max(rough,0.05); float sp=pow(max(dot(N,Hh),0.0), 2.0/(a*a)-2.0)*(1.0-a)*(1.0-a)*1.9;
 vec3 diff=col*(1.0-metal)*(nl*sh_*vec3(1.0,0.96,0.9)*0.95 + sky*0.30);
 vec3 R=reflect(-V,N); vec3 env=mix(vec3(0.10,0.09,0.13),vec3(0.85,0.8,0.75),smoothstep(-0.3,0.8,R.y));
 vec3 c=diff + sp*sh_*vec3(1.0) + env*F*(1.0-rough) + col*emis;
 c=(c*(2.51*c+0.03))/(c*(2.43*c+0.59)+0.14); o=vec4(pow(clamp(c,0,1),vec3(1/2.2)),1); }"""
BGV = """#version 330
in vec2 p; out vec2 uv; void main(){ uv=p*0.5+0.5; gl_Position=vec4(p,0.999,1);}"""
BGF = """#version 330
uniform vec3 top; uniform vec3 bot; in vec2 uv; out vec4 o;
void main(){ float d=length(uv-vec2(0.5,0.55)); vec3 c=mix(bot,top,uv.y); c+=0.10*exp(-d*d*6.0); c*=1.0-0.45*smoothstep(0.35,0.95,d); o=vec4(c,1);}"""
SV = """#version 330
uniform mat4 lmvp; uniform mat4 model; in vec3 p; in vec3 n; void main(){ gl_Position=lmvp*model*vec4(p,1);} """
SF = """#version 330
void main(){}"""


def look(eye, tgt, up=(0, 1, 0)):
    eye, tgt, up = map(np.array, (eye, tgt, up)); f = tgt - eye; f = f / np.linalg.norm(f)
    s = np.cross(f, up); s /= np.linalg.norm(s); u = np.cross(s, f); m = np.eye(4, dtype='f4')
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f; m[:3, 3] = -m[:3, :3] @ eye; return m


def persp(fov, asp, n, f):
    t = 1 / math.tan(math.radians(fov) / 2); m = np.zeros((4, 4), 'f4'); m[0, 0] = t / asp; m[1, 1] = t; m[2, 2] = (f + n) / (n - f); m[2, 3] = 2 * f * n / (n - f); m[3, 2] = -1; return m


def ortho(w, h, n, f):
    m = np.eye(4, dtype='f4'); m[0, 0] = 2 / w; m[1, 1] = 2 / h; m[2, 2] = -2 / (f - n); m[2, 3] = -(f + n) / (f - n); return m


def sphere_mesh(n=48):
    v = []; idx = []
    for i in range(n + 1):
        a = math.pi * i / n
        for j in range(n + 1):
            b = 2 * math.pi * j / n; x, y, z = math.sin(a) * math.cos(b), math.cos(a), math.sin(a) * math.sin(b); v.append((x, y, z, x, y, z))
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j; idx += [a, a + n + 1, a + 1, a + 1, a + n + 1, a + n + 2]
    return np.array(v, 'f4'), np.array(idx, 'i4')


def box_mesh():
    v = []; idx = []
    for ax in range(3):
        for sg in (-1, 1):
            nrm = [0, 0, 0]; nrm[ax] = sg; u = [0, 0, 0]; u[(ax + 1) % 3] = 1; w = [0, 0, 0]; w[(ax + 2) % 3] = 1; base = len(v)
            for (a, b) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = [nrm[k] + u[k] * a + w[k] * b for k in range(3)]; v.append((*p, *nrm))
            idx += [base, base + 1, base + 2, base, base + 2, base + 3] if sg > 0 else [base, base + 2, base + 1, base, base + 3, base + 2]
    return np.array(v, 'f4'), np.array(idx, 'i4')


class R3D:
    def __init__(self, top=(0.16, 0.12, 0.38), bot=(0.04, 0.03, 0.14)):
        self.ctx = c = moderngl.create_standalone_context(backend='egl'); self.top, self.bot = top, bot
        self.prog = c.program(vertex_shader=VS, fragment_shader=FS); self.sprog = c.program(vertex_shader=SV, fragment_shader=SF); self.bgp = c.program(vertex_shader=BGV, fragment_shader=BGF)
        self.meshes = {}
        for nm, (v, i) in (('sphere', sphere_mesh()), ('box', box_mesh())):
            vb = c.buffer(v.tobytes()); ib = c.buffer(i.tobytes())
            self.meshes[nm] = (c.vertex_array(self.prog, [(vb, '3f 3f', 'p', 'n')], ib), c.vertex_array(self.sprog, [(vb, '3f 12x', 'p')], ib))
        self.bg = c.vertex_array(self.bgp, [(c.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], 'f4').tobytes()), '2f', 'p')])
        self.SS = 2; self.fbo = c.framebuffer(c.renderbuffer((W * self.SS, H * self.SS)), c.depth_renderbuffer((W * self.SS, H * self.SS)))
        self.sd = c.depth_texture((2048, 2048)); self.sd.compare_func = ''; self.sfbo = c.framebuffer(depth_attachment=self.sd)

    def render(self, objs, eye, tgt, fov=38, ldir=(-0.45, -1.0, -0.55), lc=(0, 4, 0), ext=14.0):
        off = np.array(tgt, 'f8'); objs = [dict(o, model=o['model'].copy()) for o in objs]
        for o in objs: o['model'][:3, 3] -= off
        eye = tuple(np.array(eye, 'f8') - off); tgt = (0.0, 0.0, 0.0)
        c = self.ctx; ldir = np.array(ldir, 'f4'); ldir /= np.linalg.norm(ldir); lc = np.array(tgt, 'f4')
        lv = look(lc - ldir * 20, lc); lm = ortho(ext * 1.2, ext * 2.2, 1, 60) @ lv
        self.sfbo.use(); self.sfbo.clear(depth=1.0); c.enable(moderngl.DEPTH_TEST); c.disable(moderngl.CULL_FACE)
        for o in objs:
            if o.get('noshadow'): continue
            self.sprog['lmvp'].write(lm.T.astype('f4').tobytes()); self.sprog['model'].write(o['model'].T.astype('f4').tobytes()); self.meshes[o['mesh']][1].render()
        self.fbo.use(); c.viewport = (0, 0, W * self.SS, H * self.SS); self.fbo.clear(0, 0, 0, 1, depth=1.0); c.disable(moderngl.DEPTH_TEST)
        self.bgp['top'].value = self.top; self.bgp['bot'].value = self.bot; self.bg.render(moderngl.TRIANGLE_STRIP); c.enable(moderngl.DEPTH_TEST)
        vp = persp(fov, W / H, 0.5, 200) @ look(eye, tgt); self.sd.use(5)
        for o in objs:
            p = self.prog; p['mvp'].write((vp @ o['model']).T.astype('f4').tobytes()); p['model'].write(o['model'].T.astype('f4').tobytes()); p['lmvp'].write(lm.T.astype('f4').tobytes())
            p['col'].value = tuple(o['col']); p['cam'].value = tuple(eye); p['ldir'].value = tuple(ldir); p['sh'].value = 5
            p['rough'].value = o.get('rough', 0.25); p['metal'].value = o.get('metal', 0.0); p['emis'].value = o.get('emis', 0.0)
            self.meshes[o['mesh']][0].render()
        img = np.frombuffer(self.fbo.read(components=3), np.uint8).reshape(H * self.SS, W * self.SS, 3)[::-1]
        return img.reshape(H, self.SS, W, self.SS, 3).mean(axis=(1, 3)).astype(np.uint8)


def M(pos, scale=(1, 1, 1), quat=(0, 0, 0, 1)):
    x, y, z, w = quat; R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4, dtype='f4'); m[:3, :3] = R * np.array(scale)[None, :]; m[:3, 3] = pos; return m


def marble_race(out, seed=3, n=4, dur=24):
    """Real 3D marble run: pybullet physics, ramps with bumpers, glossy marbles, chase camera."""
    rnd = np.random.RandomState(seed); pb.connect(pb.DIRECT); pb.setGravity(0, -20, 0); pb.setTimeStep(1 / 240)
    R_ = 0.85; objs_static = []; boxes = []
    def add_box(c, half, quat, col, rough=0.3, metal=0.0):
        sh = pb.createCollisionShape(pb.GEOM_BOX, halfExtents=half); pb.createMultiBody(0, sh, basePosition=c, baseOrientation=quat)
        boxes.append(dict(mesh='box', model=M(c, half, quat), col=col, rough=rough, metal=metal))
    pal = [(0.95, 0.25, 0.4), (0.2, 0.85, 0.5), (0.25, 0.55, 1.0), (1.0, 0.75, 0.15), (0.75, 0.35, 1.0)]
    y = 60.0; side = -1; ramps = []
    for k in range(11):
        ang = (0.17 + 0.05 * rnd.rand()) * side; q = pb.getQuaternionFromEuler((0, 0, ang))
        add_box((side * 1.2, y, 0), (3.4, 0.3, 2.0), q, tuple(np.array(pal[(k + 2) % 5]) * 0.8 + 0.05), rough=0.3, metal=0.1)
        for sx in (-1, 1): add_box((sx * 4.9, y + 1.1, 0), (0.15, 2.2, 2.0), (0, 0, 0, 1), (0.10, 0.12, 0.30), 0.25, 0.5)
        add_box((0, y + 1.1, -2.2), (5.0, 2.2, 0.15), (0, 0, 0, 1), (0.09, 0.10, 0.26), 0.3, 0.2)
        pb.createMultiBody(0, pb.createCollisionShape(pb.GEOM_BOX, halfExtents=(5, 3, 0.1)), basePosition=(0, y, 2.2))
        y -= 4.0; side = -side
    add_box((0, y - 1, 0), (5, 0.5, 3), (0, 0, 0, 1), (0.9, 0.9, 0.95), 0.3, 0.0)
    balls = []
    for i in range(n):
        sh = pb.createCollisionShape(pb.GEOM_SPHERE, radius=R_); b = pb.createMultiBody(1.0, sh, basePosition=(-2.6 + i * 1.5, 62.2, rnd.uniform(-0.6, 0.6)))
        pb.changeDynamics(b, -1, restitution=0.5, lateralFriction=0.25, rollingFriction=0.002, linearDamping=0.01); balls.append(b)
    fps = 30; sub = 8; total = dur * fps; r = R3D(); ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    camy = 62.0; win = None; yend = y - 1; names = ['PINK', 'GREEN', 'BLUE', 'YELLOW', 'PURPLE']; title = 'Which marble wins the race?'; subt = 'real 3D physics, one finish line'; ask = 'Pick a color. Comment it!'; nxt = 'Next: more 3D games. Subscribe!'
    for f in range(total):
        for _ in range(sub): pb.stepSimulation()
        ps = [pb.getBasePositionAndOrientation(b)[0] for b in balls]; lead = min(p[1] for p in ps); mean = sum(p[1] for p in ps) / len(ps); camy += ((0.5 * lead + 0.5 * mean + 1.0) - camy) * 0.10
        objs = list(boxes)
        for i, b in enumerate(balls):
            p, q = pb.getBasePositionAndOrientation(b); objs.append(dict(mesh='sphere', model=M(p, (R_,) * 3, q), col=pal[i], rough=0.12, metal=0.0))
        img = r.render(objs, eye=(0, camy + 5, 34), tgt=(0, camy - 0.5, 0), fov=40, ext=22)
        if win is None and lead < yend + 2.6: win = (f, int(np.argmin([p[1] for p in ps])))
        order = int(np.argmin([p[1] for p in ps])); nm = names[win[1] if win else order]; cc = tuple(int(255 * v) for v in pal[win[1] if win else order])
        lines = [(title, 120, 58, (255, 255, 255, 255), 'ExtraBold'), (subt, 210, 34, (255, 225, 120, 255), 'SemiBold'), ((nm + ' WINS!') if win else ('1st: ' + nm), 1560, 80 if win else 56, cc + (255,), 'ExtraBold'), (ask if not win else nxt, 1700, 40, (255, 255, 255, 235), 'SemiBold'), ('@TinyBounceLab', 1820, 28, (255, 255, 255, 140), 'SemiBold')]
        ff.stdin.write(overlay(img, lines).tobytes())
        if win and f - win[0] > 60: break
    ff.stdin.close(); ff.wait()


if __name__ == '__main__':
    import sys; marble_race(sys.argv[1] if len(sys.argv) > 1 else '/tmp/r3d_test.mp4', dur=int(sys.argv[2]) if len(sys.argv) > 2 else 8)


# ------------------------------------------------------------------ golden domino spiral
def _wav(path, ev, dur, sr=44100):
    n = int(dur * sr); a = np.zeros(n, np.float32); rnd = np.random.RandomState(1)
    pent = [0, 2, 4, 7, 9]
    for (t, i, vol) in ev:
        s = int(t * sr)
        if s >= n: continue
        L = int(0.9 * sr); tt = np.arange(L) / sr
        f = 261.63 * 2 ** (((i // 5) % 3) + pent[i % 5] / 12.0 - 0.0) * (0.5 if False else 1.0)
        tone = sum(h_ * np.sin(2 * np.pi * f * k * tt) * np.exp(-tt * (3.0 + 2.2 * k)) for k, h_ in ((1, 1.0), (2, 0.35), (3, 0.18), (4, 0.08)))
        click = rnd.randn(int(0.02 * sr)) * np.exp(-np.arange(int(0.02 * sr)) / (0.004 * sr)); click = np.convolve(click, [0.5, 0.5], 'same')
        seg = tone * 0.22 * vol; seg[:len(click)] += click * 0.35 * vol; e = min(n, s + L); a[s:e] += seg[:e - s]
    d = np.zeros(int(0.13 * sr), np.float32); y = a.copy()
    for k, (dl, g) in enumerate(((0.13, 0.3), (0.21, 0.2), (0.31, 0.12))):
        o = int(dl * sr); y[o:] += a[:-o] * g
    y /= max(1e-6, np.abs(y).max()) / 0.85
    import wave; w = wave.open(path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((y * 32767).astype('<i2').tobytes()); w.close()


def domino_spiral(out, n=150, growth=1.0, dur=40, seed=1):
    pb.connect(pb.DIRECT); pb.setGravity(0, -40, 0); pb.setTimeStep(1 / 240)
    fl = pb.createCollisionShape(pb.GEOM_BOX, halfExtents=(400, 1, 400)); pb.createMultiBody(0, fl, basePosition=(0, -1, 0)); pb.changeDynamics(0, -1, lateralFriction=0.6)
    objs_static = [dict(mesh='box', model=M((0, -1, 0), (400, 1, 400)), col=(0.02, 0.022, 0.035), rough=0.92, metal=0.0, noshadow=True)]
    s = 1.0; th = 0.0; doms = []; r0 = 2.6; pitch = 3.1
    for i in range(n):
        r = r0 + pitch * th / (2 * math.pi); th += 1.22 * s / max(r, 0.5); r = r0 + pitch * th / (2 * math.pi); x, z = r * math.cos(th), r * math.sin(th)
        kk = pitch / (2 * math.pi); dx = kk * math.cos(th) - r * math.sin(th); dz = kk * math.sin(th) + r * math.cos(th); yaw = math.atan2(dx, dz)
        half = (0.55 * s, 1.0 * s, 0.17 * s); q = pb.getQuaternionFromEuler((0, yaw, 0))
        sh = pb.createCollisionShape(pb.GEOM_BOX, halfExtents=half); b = pb.createMultiBody(0.4 * s ** 3, sh, basePosition=(x, half[1], z), baseOrientation=q)
        pb.changeDynamics(b, -1, lateralFriction=0.55, restitution=0.05, linearDamping=0.02, angularDamping=0.02); doms.append((b, half, i)); s *= growth
    # push first domino
    pb.applyExternalForce(doms[0][0], -1, forceObj=(0, 0, 0), posObj=(0, 0, 0), flags=pb.WORLD_FRAME)
    p0, _ = pb.getBasePositionAndOrientation(doms[0][0]); p1, _ = pb.getBasePositionAndOrientation(doms[1][0]); dirv = np.array(p1) - np.array(p0); dirv /= np.linalg.norm(dirv)
    fps = 30; sub = 8; total = int(dur * fps); r3 = R3D(top=(0.07, 0.07, 0.10), bot=(0.01, 0.01, 0.02)); col_g = (1.0, 0.78, 0.30); col_w = (0.93, 0.9, 0.82)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', out + '.silent.mp4'], stdin=subprocess.PIPE)
    fell = {}; tstart = 0.8; cam_c = np.array([0.0, 2.0, 0.0]); cam_d = 22.0; az = 0.3; ev = []; endf = None
    for f in range(total):
        t = f / fps
        if abs(t - tstart) < 1 / fps / 2 + 1e-9: pb.resetBaseVelocity(doms[0][0], linearVelocity=tuple(dirv * 6.0), angularVelocity=tuple(np.cross([0, 1, 0], dirv) * -0 + np.array([0, 0, 0])))
        for _ in range(sub): pb.stepSimulation()
        objs = list(objs_static); pts = []; tilt_now = 0
        for (b, half, i) in doms:
            p, q = pb.getBasePositionAndOrientation(b); m = np.array(pb.getMatrixFromQuaternion(q)).reshape(3, 3); up_y = m[1, 1]
            if up_y < 0.93 and i not in fell: fell[i] = t; ev.append((t, i, 0.5 + 0.5 * min(1, i / n)))
            if i in fell: pts.append(p); tilt_now += 1
            objs.append(dict(mesh='box', model=M(p, half, q), col=col_g if i % 2 == 0 else col_w, rough=0.28 if i % 2 == 0 else 0.45, metal=0.55 if i % 2 == 0 else 0.0))
        allp = np.array([pb.getBasePositionAndOrientation(d_[0])[0] for d_ in (doms[0], doms[-1])]); rmax = float(np.hypot(allp[1][0], allp[1][2]))
        tgt = np.array([0.0, 0.5, 0.0]); cam_c += (tgt - cam_c) * 0.05; cam_d += ((rmax * 2.15 + 14) * (0.55 + 0.45 * min(1.0, t / 14.0)) - cam_d) * 0.03; az += 0.0030
        eye = cam_c + np.array([math.sin(az) * cam_d * 0.30, cam_d * 0.95, math.cos(az) * cam_d * 0.30])
        img = r3.render(objs, eye=tuple(eye), tgt=tuple(cam_c), fov=40, ext=cam_d * 1.5)
        done = tilt_now >= n - 1
        if done and endf is None: endf = f
        lines = [('One push. %d golden dominoes.' % n, 120, 50, (255, 255, 255, 255), 'ExtraBold'), ('Watch it never stop', 200, 34, (255, 215, 120, 255), 'SemiBold'), ('%d%%' % int(100 * tilt_now / n), 1560, 84, (255, 255, 255, 255), 'ExtraBold'), ('Follow for more', 1710, 38, (255, 255, 255, 220), 'SemiBold'), ('@TinyBounceLab', 1820, 28, (255, 255, 255, 140), 'SemiBold')]
        ff.stdin.write(overlay(img, lines).tobytes())
        if endf is not None and f - endf > 75: break
    ff.stdin.close(); ff.wait(); d = (f + 1) / fps; _wav(out + '.wav', ev, d)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out + '.silent.mp4', '-i', out + '.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', out])
    print('done', d, 'fell', len(fell))
