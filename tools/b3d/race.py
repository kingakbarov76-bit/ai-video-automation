import bpy, math, sys, os, json, random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from sc import *
NF=330; NR=6; GAP=0.9
def passive(o,fr=0.15,rs=0.3):
    bpy.context.view_layer.objects.active=o; bpy.ops.rigidbody.object_add(type='PASSIVE'); o.rigid_body.friction=fr; o.rigid_body.restitution=rs; o.rigid_body.collision_shape='BOX'; o.rigid_body.collision_margin=0.001
def build(res,smp,seed):
    sc=setup(res,smp,(0.06,0.07,0.18),0.4); sc.render.fps=30
    random.seed(seed)
    back=box((10.0,0.2,17.0),mat((0.1,0.11,0.3),0.5,0,0.2),0.02); back.location=(0,0.6,7.5); passive(back)
    front=box((10.0,0.2,17.0),mat((1,1,1),0.1),0.01); front.location=(0,-0.6,7.5); passive(front); front.hide_render=True; front.hide_viewport=True
    metal=mat((0.8,0.8,0.9),0.3,0.8,0.3)
    for sx in (-4.9,0.0,4.9):
        w=box((0.25,1.0,17.0),metal,0.03); w.location=(sx,0,7.5); passive(w)
    fl=box((10.2,0.8,0.4),metal,0.03); fl.location=(0,0,-0.2); passive(fl)
    balls=[]
    CA=eval(os.environ.get('CA','(1.0,0.12,0.18)')); CB=eval(os.environ.get('CB','(0.1,0.35,1.0)'))
    for lane,(cx,col) in enumerate(((-2.45,CA),(2.45,CB))):
        for r in range(NR):
            z=13.2-2.1*r; L=2.8; ang=math.radians(21+random.uniform(-2,2))
            right=(r%2==0)   # even: slopes down toward +x (high at left wall)
            xlo=cx-2.2; xhi=cx+2.2
            if right: x=xlo+L/2; rot=ang
            else: x=xhi-L/2; rot=-ang
            pl=box((L,0.9,0.16),mat(hsv(0.55+0.04*r,0.35,0.95),0.3,0.3,0.4),0.03)
            pl.location=(x,0,z-math.sin(rot)*0*0); pl.rotation_euler=(0,rot,0); passive(pl,0.08,0.3)
        b=sphere(0.46,mat(lin(col) if False else tuple((v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4) for v in col),0.1,0.0,1.0,0.5),32)
        b.location=(cx-1.9+random.uniform(-0.1,0.1),0,14.2)
        bpy.context.view_layer.objects.active=b; bpy.ops.rigidbody.object_add(type='ACTIVE'); rb=b.rigid_body; rb.mass=1; rb.friction=0.08; rb.restitution=0.3; rb.collision_shape='SPHERE'; rb.linear_damping=0.0; rb.angular_damping=0.02; rb.use_deactivation=False
        balls.append(b)
    rw=sc.rigidbody_world; rw.substeps_per_frame=15; rw.solver_iterations=20
    sc.frame_start=1; sc.frame_end=NF; rw.point_cache.frame_start=1; rw.point_cache.frame_end=NF
    light((-5,-9,12),(60,0,-20),3000,8); light((6,-6,5),(75,0,40),1000,5)
    cam=camera((0,-19.0,7.6),(90,0,0),34)
    return sc,balls,cam
def run(mode,smp,res,seed):
    sc,B,cam=build(res,smp,seed); out=os.environ['OUTD']+'/frr'; os.makedirs(out,exist_ok=True); ev=[]; prev=[None,None]; fin=[None,None]
    for f in range(1,NF+1):
        sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get()
        for k,o in enumerate(B):
            p=o.evaluated_get(dg).matrix_world.translation.copy()
            if prev[k] is not None:
                v=(p-prev[k][0])*30
                if prev[k][1] is not None and (v-prev[k][1]).length>3.5 and p.z>0.8: ev.append((f/30.0,k,p.x))
                prev[k]=(p,v)
            else: prev[k]=(p,None)
            if fin[k] is None and p.z<0.7: fin[k]=f
        if mode=='render' and int(os.environ.get('FROM','1'))<=f<=int(os.environ.get('TO','9999')):
            sc.render.filepath=f'{out}/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    print('RESULT',seed,fin,len(ev)); json.dump({'ev':ev,'fin':fin},open(os.environ['OUTD']+'/race.json','w'))
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; run(a[0],int(a[1]),(int(a[2]),int(a[3])),int(a[4]))
