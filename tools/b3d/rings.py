"""Shrinking Rings Escape: a glowing ball must slip through the rotating gaps of 7 neon rings that keep closing in.
Deterministic 2D simulation (seeded) + Blender render. usage: rings.py -- sim|render SMP W H SEED   env: OUTD, HUE0
Prints RESULT seed escaped t_end bounces."""
import bpy, math, sys, os, json, random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from sc import *
N=7; BR=0.33; T_SHRINK=14.0; SHRINK=0.34; FPS=30; DT=1/240
def adiff(a,b): return (a-b+math.pi)%(2*math.pi)-math.pi
def sim(seed):
    rnd=random.Random(seed); R0=[1.7+0.78*i for i in range(N)]
    phi=[rnd.uniform(0,6.28) for _ in range(N)]; w=[(1 if i%2 else -1)*rnd.uniform(0.6,1.5) for i in range(N)]
    gap=[0.95-0.04*i for i in range(N)]
    a=rnd.uniform(0,6.28); v=5.0; p=[0.0,0.0]; vel=[v*math.cos(a),v*math.sin(a)]
    k=0; t=0.0; bounces=[]; esc=[]; rec=[]; step=0
    s=lambda t:1-SHRINK*min(1,t/T_SHRINK)
    while t<T_SHRINK+3 and k<N:
        p[0]+=vel[0]*DT; p[1]+=vel[1]*DT; t+=DT; step+=1
        Rk=R0[k]*s(t); r=math.hypot(*p)
        if Rk<BR+0.05: return None
        if r+BR>Rk:
            th=math.atan2(p[1],p[0]); gc=phi[k]+w[k]*t
            if abs(adiff(th,gc))<gap[k]/2-BR/Rk: esc.append((t,k)); k+=1
            else:
                nx,ny=p[0]/r,p[1]/r; d=vel[0]*nx+vel[1]*ny
                if d>0:
                    vel[0]-=2*d*nx; vel[1]-=2*d*ny; sp=math.hypot(*vel)*1.025; n=math.hypot(*vel); vel[0]*=sp/n; vel[1]*=sp/n
                    bounces.append((t,k,sp))
                p[0]=nx*(Rk-BR-0.01); p[1]=ny*(Rk-BR-0.01)
        if step%8==0: rec.append((p[0],p[1]))
    ok=k==N
    return dict(ok=ok,t_end=esc[-1][0] if ok else None,esc=esc,bounces=bounces,rec=rec,R0=R0,phi=phi,w=w,gap=gap)
def pick(seed0):
    for sd in range(seed0,seed0+600):
        d=sim(sd)
        if d and d['ok'] and 12.0<=d['t_end']<=14.2 and len(d['bounces'])>=22: return sd,d
    return None,None
def ring_mesh(gap,h=0.30):
    n=48; a0,a1=gap/2,2*math.pi-gap/2; ri,ro=0.93,1.0; V=[];F=[]
    for j in range(n+1):
        a=a0+(a1-a0)*j/n; c,s_=math.cos(a),math.sin(a)
        for rr in (ri,ro):
            for z in (-h/2,h/2): V.append((rr*c,rr*s_,z))
    # vertex index: 4*j + (0:ri,-h 1:ri,+h 2:ro,-h 3:ro,+h)
    for j in range(n):
        b=4*j; c=4*(j+1)
        F+= [(b+1,b+3,c+3,c+1),(b+0,c+0,c+2,b+2),(b+2,c+2,c+3,b+3),(b+0,b+1,c+1,c+0)]
    F+=[(0,2,3,1),(4*n+0,4*n+1,4*n+3,4*n+2)]
    me=bpy.data.meshes.new('r'); me.from_pydata(V,[],F); me.update(); o=bpy.data.objects.new('r',me); bpy.context.collection.objects.link(o)
    for p in me.polygons: p.use_smooth=True
    return o
def render(smp,res,seed):
    sd,d=pick(seed)
    if not d: print('RESULT',seed,'noseed'); return
    out=os.environ['OUTD']; os.makedirs(out+'/frg',exist_ok=True); hue0=float(os.environ.get('HUE0','0.5'))
    sc=setup(res,smp,(0.012,0.014,0.03),1.0); sc.render.fps=FPS
    plane(80,(0,0,-0.3),(0,0,0),mat((0.02,0.025,0.06),0.35,0.0,0.0))
    objs=[]
    for i in range(N):
        o=ring_mesh(d['gap'][i]); o.data.materials.append(mat(hsv(hue0+0.09*i,0.85,1.0),0.3,0,0.0,emit=3.0)); objs.append(o)
    ball=sphere(BR,mat((0.7,1.0,0.95),0.1,0,0,emit=9.0),32)
    trail=[sphere(BR*(0.8-0.08*j),mat((0.2,0.9,0.85),0.2,0,0,emit=4.0-0.4*j),16) for j in range(7)]
    shards=[]
    rnd=random.Random(seed)
    for i in range(N):
        for j in range(16 if i<N-1 else 60):
            sh=box((0.18,0.18,0.18),mat(hsv(hue0+0.09*i+0.02*j,0.8,1.0),0.3,0,0,emit=4.0),0.01); sh.hide_render=True; shards.append((i,j,sh,rnd.uniform(0,6.28),rnd.uniform(3,7),rnd.uniform(-6,6)))
    light((0,0,16),(0,0,0),400,12)
    cam=camera((0,-5.2,20.0),(14.5,0,0),35)
    esc=dict((k,t) for t,k in d['esc']); R0=d['R0']; rec=d['rec']
    s=lambda t:1-SHRINK*min(1,t/T_SHRINK)
    nf=int((d['t_end']+1.5)*FPS)
    for f in range(nf):
        t=f/FPS; ri=min(len(rec)-1,int(t*FPS*30/ (30*8/ (1/DT/30))) ) if False else min(len(rec)-1,int(t/(8*DT)))
        ball.location=(rec[ri][0],rec[ri][1],0.0)
        for j,tr in enumerate(trail):
            q=rec[max(0,ri-4*(j+1))]; tr.location=(q[0],q[1],0.0)
        for i,o in enumerate(objs):
            if t<esc[i]:
                sc_=R0[i]*s(t); o.scale=(sc_,sc_,1); o.rotation_euler=(0,0,d['phi'][i]+d['w'][i]*t); o.hide_render=False
            else: o.hide_render=True
        for i,j,sh,ang,spd,spin in shards:
            te=esc[i]; dt=t-te
            if 0<=dt<1.0:
                base=R0[i]*s(te); rr=base+spd*dt; a=ang+j*0.39
                sh.location=(rr*math.cos(a),rr*math.sin(a),0.4*dt*spd); k=max(0.0,1-dt)
                sh.scale=(k,k,k); sh.rotation_euler=(spin*dt,spin*dt*0.7,0); sh.hide_render=False
            else: sh.hide_render=True
        if int(os.environ.get('FROM','0'))<=f<=int(os.environ.get('TO','99999')): sc.render.filepath=f'{out}/frg/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    json.dump({'esc':d['esc'],'bounces':d['bounces'],'t_end':d['t_end'],'nf':nf,'seed':sd},open(out+'/rings.json','w'))
    print('RESULT',sd,'escaped',round(d['t_end'],2),len(d['bounces']))
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; mode=a[0]
    if mode=='sim':
        sd,d=pick(int(a[4])); print('RESULT',sd,'escaped' if d else 'none',round(d['t_end'],2) if d else '',len(d['bounces']) if d else 0)
    else: render(int(a[1]),(int(a[2]),int(a[3])),int(a[4]))
