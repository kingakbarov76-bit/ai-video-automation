import bpy, math, sys, os, json, random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from sc import *
NF=360; NB=int(os.environ.get('NB','160'))
def passive(o,fr=0.3):
    bpy.context.view_layer.objects.active=o; bpy.ops.rigidbody.object_add(type='PASSIVE'); o.rigid_body.friction=fr; o.rigid_body.restitution=0.12
def build(res,smp):
    sc=setup(res,smp,(0.05,0.06,0.15),0.4); sc.render.fps=30
    back=box((8.0,0.2,16.0),mat((0.09,0.1,0.28),0.5,0,0.2),0.02); back.location=(0,0.35,7.0); passive(back)
    front=box((8.0,0.2,16.0),mat((1,1,1),0.1),0.01); front.location=(0,-0.38,7.0); passive(front); front.hide_render=True; front.hide_viewport=True
    for sx in (-4.0,4.0):
        w=box((0.3,0.8,16.0),mat((0.8,0.8,0.9),0.3,0.8,0.3),0.03); w.location=(sx,0,7.0); passive(w)
    fl=box((8.6,0.8,0.4),mat((0.8,0.8,0.9),0.3,0.8,0.3),0.03); fl.location=(0,0,-0.2); passive(fl)
    for dx in (-2.4,-0.8,0.8,2.4):
        d=box((0.12,0.6,3.0),mat((0.85,0.85,0.95),0.3,0.8,0.3),0.02); d.location=(dx,0,1.5); passive(d)
    for r in range(11):
        for j in range(12):
            x=-3.74+0.68*j+(r%2)*0.34
            if abs(x)>3.5: continue
            bpy.ops.mesh.primitive_cylinder_add(radius=0.11,depth=0.6,vertices=16,location=(x,0,12.2-0.85*r),rotation=(math.pi/2,0,0))
            p=bpy.context.object; bpy.ops.object.shade_smooth(); p.data.materials.append(mat((0.95,0.95,1.0),0.2,0.9,0.3)); passive(p,0.2)
    random.seed(int(os.environ.get('SEED','4'))); B=[]
    for i in range(NB):
        o=sphere(0.17,mat(hsv(float(os.environ.get('HUE0','0'))+i/NB*0.9),0.15,0,1.0,0.3),24)
        o.location=(random.uniform(-1.3,1.3),0.0,13.8+(i//2)*0.45)
        bpy.context.view_layer.objects.active=o; bpy.ops.rigidbody.object_add(type='ACTIVE')
        r=o.rigid_body; r.mass=1; r.friction=0.2; r.restitution=0.12; r.collision_shape='SPHERE'; r.linear_damping=0.02; B.append(o)
    rw=sc.rigidbody_world; rw.substeps_per_frame=12; rw.solver_iterations=20
    sc.frame_start=1; sc.frame_end=NF; rw.point_cache.frame_start=1; rw.point_cache.frame_end=NF
    light((-5,-9,12),(60,0,-20),3000,8); light((6,-6,5),(75,0,40),1000,5)
    cam=camera((0,-17.5,7.2),(90,0,0),34)
    return sc,B,cam
def run(mode,smp,res):
    sc,B,cam=build(res,smp); out=os.environ['OUTD']+'/frp'; os.makedirs(out,exist_ok=True); ev=[]; prev=[None]*len(B); last=[-1]*len(B)
    for f in range(1,NF+1):
        sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get()
        for k,o in enumerate(B):
            p=o.evaluated_get(dg).matrix_world.translation.copy()
            if prev[k] is not None:
                v=(p-prev[k][0])*30; 
                if prev[k][1] is not None and (v-prev[k][1]).length>4.0 and f/30-last[k]>0.12 and p.z>2.8:
                    ev.append((f/30.0,p.x)); last[k]=f/30.0
                prev[k]=(p,v)
            else: prev[k]=(p,None)
        if mode=='render' and int(os.environ.get('FROM','1'))<=f<=int(os.environ.get('TO','9999')):
            sc.render.filepath=f'{out}/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    zs=[o.evaluated_get(dg).matrix_world.translation.z for o in B]
    import collections; xs=[o.evaluated_get(dg).matrix_world.translation.x for o in B]; print('BINS',collections.Counter(min(4,max(0,int((x+3.5)/1.4))) for x in xs))
    print('EV',len(ev),'inbins',sum(1 for z in zs if z<3.2),'of',len(B)); json.dump(ev,open(os.environ['OUTD']+'/pev.json','w'))
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; run(a[0],int(a[1]),(int(a[2]),int(a[3])))
