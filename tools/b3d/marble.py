"""3D 'Rainbow Marbles Down The Stairs': 8 glass marbles hop down 8 steps, each landing plays a note.
usage: marble.py -- render SMP W H SEED ; env OUTD, optional ONLY / FROM."""
import bpy, math, sys, os, json, random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from sc import *
E=os.environ.get
FPS=30; NM=int(E('NM',8)); NS=int(E('NS',8)); TH=float(E('TH',0.34)); R=float(E('R',0.38)); STEP_D=float(E('SD',1.5)); DROP=float(E('DROP',0.55)); REL=float(E('REL',0.75))
LEAD=float(E('LEAD',0.1)); HUE0=float(E('HUE0',0)); HSPAN=float(E('HSPAN',0.82))
def render(smp,res,seed):
    out=os.environ['OUTD']; os.makedirs(out+'/frm',exist_ok=True); rnd=random.Random(seed)
    order=list(range(NM)); 
    if seed%2: order.reverse()
    sc=setup(res,smp,((0.10,0.20,0.50),(0.40,0.12,0.45),(0.06,0.40,0.40),(0.50,0.20,0.10),(0.01,0.02,0.07))[int(E('BG',0))%5],0.8); sc.render.fps=FPS
    sm=mat(((0.62,0.40,0.22),(0.70,0.52,0.34),(0.50,0.30,0.18),(0.72,0.62,0.48))[int(E('WOOD',0))%4],0.4,0.0,0.3)
    STEPS=[]
    for k in range(NS+1):
        if E('STEPCOL'): sm=mat(hsv((float(E('HUE0',0))+k/(NS+1)*0.8)%1.0,0.55,0.95),0.35,0.0,0.3)
        b=box((NM*float(E('LANE',0.8))+1.2,STEP_D,9.0),sm,0.03); STEPS.append(b); b.location=(0,-STEP_D*k,-DROP*k-4.5)
    plane(600,(0,0,-14),(0,0,0),mat(((0.14,0.26,0.62),(0.5,0.16,0.55),(0.08,0.5,0.5),(0.62,0.26,0.13),(0.02,0.04,0.12))[int(E('BG',0))%5],1.0,0,0))
    M=[]
    for m in range(NM):
        o=sphere(R,mat(hsv((HUE0+order[m]/NM*HSPAN)%1.0,0.85,1.0),0.06,0.0,1.0,0.35),40); M.append(o)
    light((0,3,12),(0,0,0),3000,10); light((-7,6,7),(50,0,-40),1400,6); light((7,2,5),(60,0,50),1000,5); light((0,-12,6),(70,0,0),900,8)
    CY=float(E('CY',22.5)); CZ=float(E('CZ',9.0)); cam=camera((0,-CY,CZ),(float(E('CP',61)),0,0),float(E('CL',38)))
    t_last=REL*(NM-1)+LEAD+NS*TH; T_END=t_last+1.4; nf=int(T_END*FPS)
    def pos(m,t):
        x=(m-(NM-1)/2)*float(E('LANE',0.8)); t0=LEAD+REL*m
        if t<t0: k=0; u=0.0
        else:
            q=(t-t0)/TH; k=int(q); u=q-k
            if k>=NS: k=NS; u=0.0
        yk=lambda k:-STEP_D*k; zk=lambda k:-DROP*k+R
        if u==0.0: return (x,yk(k),zk(k),0.0)
        y=yk(k)+(yk(k+1)-yk(k))*u; z=zk(k)+(zk(k+1)-zk(k))*u+0.62*4*u*(1-u)
        return (x,y,z,u)
    for f in range(nf):
        t=f/FPS
        if os.environ.get('ONLY') and f!=int(os.environ['ONLY']): continue
        if f<int(os.environ.get('FROM','0')): continue
        for m,o in enumerate(M):
            px,py,pz,u=pos(m,t); o.location=(px,py,pz)
            if u>0:   # squash & stretch (Disney): squash at contact, slight stretch in flight
                c=max(0.0,1-min(u,1-u)/0.16); sq=1-0.30*c+0.07*math.sin(math.pi*u)
                o.scale=(1+0.5*(1-sq),1+0.5*(1-sq),sq); o.location=(px,py,pz-R*(1-sq))
            else: o.scale=(1,1,1)
        if E('REVEAL'):
            tr=T_END*float(E('REVEAL')); q=max(0.0,min(1.0,(t-tr)/0.35))
            for i,b in enumerate(STEPS):
                b.hide_render=(t<tr); b.scale=(1,1,max(0.001,1.0)) if q>=1 else (1,1,1)
                if 0<q<1: b.scale=(1+0.15*math.sin(math.pi*q),1,1)
        k=min(1.0,t/T_END); cam.location=(0.2*math.sin(k*2.0),-CY+1.2*k,CZ-0.5*k)
        sc.render.filepath=f'{out}/frm/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    land=[(LEAD+REL*m+k*TH,k) for m in range(NM) for k in range(1,NS+1)]
    json.dump({'land':land,'t_end':T_END,'nf':nf,'seed':seed},open(out+'/marble.json','w'))
    print('RESULT',seed,round(T_END,2))
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]
    if a[0]=='render': render(int(a[1]),(int(a[2]),int(a[3])),int(a[4]))
