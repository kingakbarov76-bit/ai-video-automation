import bpy, math, sys, os, json, random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from sc import *
E=os.environ.get
NF=int(E('NF',300)); N=int(E('NM',56)); SEED=int(E('SEED',7)); HUE0=float(E('HUE0',0.0)); BGI=int(E('BG',0))
BGS=[((0.10,0.05,0.30),(0.20,0.12,0.50)),((0.04,0.20,0.34),(0.08,0.34,0.50)),((0.32,0.06,0.18),(0.5,0.12,0.30)),((0.04,0.22,0.14),(0.08,0.38,0.24)),((0.01,0.015,0.04),(0.02,0.04,0.11))]
G=5.0
ROWS=int(E('ROWS',12)); DX=0.85; DZ=0.78; COLS=8; ZTOP=ROWS*DZ+1.0
def build(res,smp):
    random.seed(SEED)
    bg,wall=BGS[BGI%5]
    sc=setup(res,smp,bg,0.6)
    sc.render.fps=30; sc.gravity=(0,0,-G)
    plane(80,(0,1.0,ZTOP/2),(90,0,0),mat(wall,0.6,0,0.0))
    pegm=mat((1.0,0.78,0.25),0.2,0.0,1.0)
    def passive(o,shape='BOX',vis=True):
        bpy.context.view_layer.objects.active=o; bpy.ops.rigidbody.object_add(type='PASSIVE')
        o.rigid_body.collision_shape=shape; o.rigid_body.friction=0.2; o.rigid_body.restitution=0.45; o.rigid_body.collision_margin=0.001
        if not vis: o.hide_render=True
    W=COLS*DX+0.2
    LAY=E('LAYOUT','grid')
    if LAY=='zig':
        for r in range(5):
            d=1 if r%2==0 else -1; z=ZTOP-1.6-r*1.7
            o=box((W*0.62,0.5,0.14),pegm,0.02); o.location=(d*(W*0.19-0.05),0,z); o.rotation_euler=(0,math.radians(-d*12),0); passive(o); o.rigid_body.friction=0.03
    elif LAY=='funnel':
        for r in range(ROWS):
            n=max(2,COLS-(r*COLS)//(ROWS+2))
            for c in range(n):
                x=(c-(n-1)/2)*DX*(1.0 if r%2==0 else 0.92); z=ZTOP-1.2-r*DZ
                bpy.ops.mesh.primitive_cylinder_add(radius=0.13,depth=0.5,location=(x,0,z),rotation=(math.radians(90),0,0),vertices=24)
                o=bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(pegm); passive(o,'CYLINDER')
    for r in range(ROWS if LAY=='grid' else 0):
        n=COLS if r%2==0 else COLS-1
        for c in range(n):
            x=(c-(n-1)/2)*DX; z=ZTOP-1.2-r*DZ
            bpy.ops.mesh.primitive_cylinder_add(radius=0.13,depth=0.5,location=(x,0,z),rotation=(math.radians(90),0,0),vertices=24)
            o=bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(pegm); passive(o,'CYLINDER')
    zb=ZTOP-1.2-ROWS*DZ-0.2
    for sx in (-1,1):
        o=box((0.1,0.5,ZTOP+3),mat((1,1,1),0.3),0.02); o.location=(sx*(W/2),0,ZTOP/2+1.0); passive(o)
    o=box((W,0.5,0.2),mat((1,1,1),0.3),0.02); o.location=(0,0,zb-1.6); passive(o)
    for k in range(COLS+1):
        x=(k-COLS/2)*DX
        o=box((0.06,0.5,1.7),mat((1,1,1),0.3),0.02); o.location=(x,0,zb-0.8); passive(o)
    for sy in (-1,1):
        o=box((W,0.1,ZTOP+8),mat((1,1,1),0.3),0.0); o.location=(0,sy*0.31,ZTOP/2+3); passive(o,'BOX',False)
    M=[]; t0=0.25; dt=float(E('DT',0.11)); ztop_row=ZTOP-0.9
    for k in range(N):
        tk=t0+k*dt; h=ztop_row+0.5*G*tk*tk
        m=sphere(float(E('R',0.2)),mat(hsv(HUE0+k/N*0.9,0.8,1.0),0.1,0.0,1.0),32)
        m.location=(random.uniform(-0.05,0.05),0,h)
        bpy.context.view_layer.objects.active=m; bpy.ops.rigidbody.object_add(type='ACTIVE')
        rb=m.rigid_body; rb.mass=1; rb.collision_shape='SPHERE'; rb.friction=0.2; rb.restitution=0.45; rb.collision_margin=0.001
        rb.linear_damping=0.02; M.append(m)
    rw=sc.rigidbody_world; rw.substeps_per_frame=24; rw.solver_iterations=40
    sc.frame_start=1; sc.frame_end=NF; rw.point_cache.frame_start=1; rw.point_cache.frame_end=NF
    light((-6,-9,ZTOP),(60,0,-30),float(E('L1',6000)),10); light((7,-6,ZTOP/2),(75,0,45),float(E('L2',2500)),8)
    camera((0,-17.5,ZTOP/2-0.6),(90,0,0),40)
    return sc,M
def run(mode,smp,res):
    sc,M=build(res,smp)
    out=E('OUTD')+'/fr'; os.makedirs(out,exist_ok=True)
    prev=[None]*N; vprev=[None]*N; ev=[]
    for f in range(1,NF+1):
        sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get()
        for k,o in enumerate(M):
            p=o.evaluated_get(dg).matrix_world.translation.copy()
            if prev[k] is not None:
                v=(p-prev[k])*30
                if vprev[k] is not None:
                    dv=(v-vprev[k]).length
                    if dv>float(E('THR',1.6)) and p.z<ZTOP-0.8: ev.append((f/30.0,float(p.x),min(1.0,dv/5.0)))
                vprev[k]=v
            prev[k]=p
        if mode=='render' and f>=int(E('FROM','1')) and f<=int(E('TO','9999')):
            sc.render.filepath=f'{out}/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    inb=sum(1 for o in M if o.evaluated_get(dg).matrix_world.translation.z<ZTOP-1.2-ROWS*DZ-0.3)
    print('EVENTS',len(ev),'IN_BINS',inb,'of',N)
    json.dump(ev,open(E('OUTD')+'/events.json','w'))
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; run(a[0],int(a[1]),(int(a[2]),int(a[3])))
