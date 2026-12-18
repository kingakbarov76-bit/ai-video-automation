"""3D 'Until The Hole Is Gone': wooden boards drop one by one into a square pit until the floor is whole.
usage: hole.py -- render SMP W H SEED   env: OUTD. Writes frames to OUTD/frh and OUTD/hole.json."""
import bpy, math, sys, os, json, random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from sc import *
E=os.environ.get
STAG=float(E('STAG',0.45)); FLOORS=((0.16,0.38,0.62),(0.62,0.24,0.40),(0.20,0.50,0.44))
FPS=30; NP=12; G=26.0; TH=0.4; S=4.0; GAP=0.025
WOODS=[((0.86,0.70,0.48),(0.70,0.52,0.32)),((0.78,0.42,0.32),(0.60,0.28,0.20)),((0.93,0.82,0.62),(0.80,0.64,0.42))]
def split(rnd):
    R=[(-S/2,-S/2,S,S)]
    while len(R)<NP:
        R.sort(key=lambda r:-r[2]*r[3]); x,y,w,h=R.pop(0)
        if (w>h and rnd.random()<0.85) or h<0.9:
            c=rnd.uniform(0.38,0.62)*w; R+= [(x,y,c,h),(x+c,y,w-c,h)]
        else:
            c=rnd.uniform(0.38,0.62)*h; R+= [(x,y,w,c),(x,y+c,w,h-c)]
    return R
def wood_mat(c1,c2,scale,rough=0.45):
    m=bpy.data.materials.new('w'); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=rough
    tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(scale,scale*0.12,scale)
    nz=nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=2.5; nz.inputs['Detail'].default_value=6
    wv=nt.nodes.new('ShaderNodeTexWave'); wv.wave_type='BANDS'; wv.inputs['Scale'].default_value=2.0; wv.inputs['Distortion'].default_value=6.0; wv.inputs['Detail'].default_value=3
    cr=nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color=(*lin(c2),1); cr.color_ramp.elements[1].color=(*lin(c1),1)
    nt.links.new(tc.outputs['Object'],mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'],wv.inputs['Vector']); nt.links.new(mp.outputs['Vector'],nz.inputs['Vector'])
    nt.links.new(nz.outputs['Fac'],wv.inputs['Phase Offset']); nt.links.new(wv.outputs['Fac'],cr.inputs['Fac']); nt.links.new(cr.outputs['Color'],b.inputs['Base Color'])
    return m
def plan(seed):
    rnd=random.Random(seed); R=split(rnd); rnd.shuffle(R); P=[]
    for i,(x,y,w,h) in enumerate(R):
        P.append(dict(x=x+w/2,y=y+h/2,w=w-GAP,h=h-GAP,land=0.5+i*STAG,wood=rnd.randrange(len(WOODS)),rot=rnd.uniform(-9,9),xo=rnd.uniform(-1.2,1.2)))
    return P
def zpos(p,t):
    tf=0.5; t0=p['land']-tf
    if t<t0: return None
    u=t-t0
    if u<tf: return 9.0*(1-(u/tf)**2)-TH/2*0+(-TH/2)*((u/tf)**2)+TH/2*0   # ease-in drop 9 -> rest z
    d=u-tf
    return -TH/2+0.09*math.exp(-9*d)*abs(math.sin(14*d))
def render(smp,res,seed):
    out=os.environ['OUTD']; os.makedirs(out+'/frh',exist_ok=True); P=plan(seed); wk=seed%len(WOODS)
    fl=FLOORS[int(E('FLOOR',seed%3))%3] if E('BRIGHT') else (0.20,0.125,0.085); sc=setup(res,smp,tuple(v*0.9 for v in fl) if E('BRIGHT') else (0.05,0.04,0.035),0.8 if E('BRIGHT') else 0.5); sc.render.fps=FPS
    c1,c2=WOODS[wk]; fm=mat(fl,0.55,0.0,0.3)
    pit=box((S+0.1,S+0.1,0.05),mat((0.02,0.015,0.01),0.9,0,0),0.0); pit.location=(0,0,-TH-0.03)
    H2=S/2; BIG=60
    for (cx,cy,w,h) in ((0,(H2+BIG)/2,2*BIG,BIG-H2),(0,-(H2+BIG)/2,2*BIG,BIG-H2),((H2+BIG)/2,0,BIG-H2,S),(-(H2+BIG)/2,0,BIG-H2,S)):
        f=box((w,h,TH),fm,0.0); f.location=(cx,cy,-TH/2)
    OB=[]
    for p in P:
        c1,c2=WOODS[(p['wood']+wk)%len(WOODS)]
        o=box((p['w'],p['h'],TH),wood_mat(c1,c2,1.0+0.3*p['wood']),0.02); o.hide_render=True; OB.append(o)
    light((-5,-9,12),(40,0,-30),1800,7); light((8,-3,8),(60,0,50),700,5)
    cam=camera((0,-3.6,14.5),(14,0,0),34)
    T_END=P[-1]['land']+1.2; nf=int(T_END*FPS)
    for f in range(nf):
        t=f/FPS
        if os.environ.get('ONLY') and f!=int(os.environ['ONLY']): continue
        if f<int(os.environ.get('FROM','0')): continue
        for p,o in zip(P,OB):
            z=zpos(p,t)
            if z is None: o.hide_render=True; continue
            u=(t-(p['land']-0.5))/0.5; k=max(0.0,1-u) if u<1 else 0.0
            o.hide_render=False; o.location=(p['x']+p['xo']*k*0.0,p['y'],z); o.rotation_euler=(0,0,math.radians(p['rot'])*k)
        k=t/T_END; cam.location=(0.3*math.sin(k*2.0),-3.6+0.4*k,14.5-1.6*k)
        sc.render.filepath=f'{out}/frh/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    json.dump({'land':[p['land'] for p in P],'w':[p['w']*p['h'] for p in P],'t_end':T_END,'nf':nf,'seed':seed},open(out+'/hole.json','w'))
    print('RESULT',seed,'closed',round(T_END,2),NP)
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]
    if a[0]=='render': render(int(a[1]),(int(a[2]),int(a[3])),int(a[4]))
