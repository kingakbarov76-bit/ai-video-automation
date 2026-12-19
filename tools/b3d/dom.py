import bpy, math, sys, os, colorsys, json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from sc import *
NF=360
def build(res,smp):
    sc=setup(res,smp,(0.12,0.24,0.55),0.8)
    sc.render.fps=30
    g=plane(60,(0,0,0),(0,0,0),mat((0.14,0.26,0.62),0.7,0,0.0))
    bpy.context.view_layer.objects.active=g; bpy.ops.rigidbody.object_add(type='PASSIVE'); g.rigid_body.friction=0.9
    D=[]; th=float(os.environ.get('TURNS','15.5')); i=0; step=0.47
    while th>0.9:
        r=0.9+1.1/(2*math.pi)*th
        x,y=r*math.cos(th),r*math.sin(th)
        o=box((0.1,0.5,1.0),mat(hsv(i*0.0125),0.25,0,0.7),0.012); o.location=(x,y,0.5)
        o.rotation_euler=(0,0,th+math.pi/2)   # thin axis (x) along tangent? thin axis x rotated to th+90 -> tangent direction
        bpy.context.view_layer.objects.active=o; bpy.ops.rigidbody.object_add(type='ACTIVE')
        rb=o.rigid_body; rb.mass=1; rb.friction=0.7; rb.restitution=0.05; rb.collision_shape='BOX'; rb.collision_margin=0.0005
        if i==0:
            import mathutils
            R=mathutils.Matrix.Rotation(th+math.pi/2,3,'Z') @ mathutils.Matrix.Rotation(-0.32,3,'Y'); o.rotation_euler=R.to_euler(); o.location.z=0.52
        D.append(o); i+=1
        th-=step/r
    ball=D[0]
    rw=sc.rigidbody_world; rw.substeps_per_frame=30; rw.solver_iterations=40
    sc.frame_start=1; sc.frame_end=NF; rw.point_cache.frame_start=1; rw.point_cache.frame_end=NF
    light((-5,-6,10),(35,0,-30),2600,8); light((6,-2,7),(50,0,50),1200,6)
    cam=camera((0,-0.8,12.2),(6,0,0),38)
    return sc,D,ball,cam
def run(mode,smp,res):
    sc,D,ball,cam=build(res,smp)
    t_fall=[None]*len(D)
    out=os.environ['OUTD']+'/fr'; os.makedirs(out,exist_ok=True)
    for f in range(1,NF+1):
        sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get()
        for k,o in enumerate(D):
            if t_fall[k] is None:
                mw=o.evaluated_get(dg).matrix_world; zz=mw.col[2].z; zz=zz/(mw.col[2].to_3d().length or 1)
                if math.acos(max(-1,min(1,zz)))>0.3: t_fall[k]=f/30.0
        if mode=='render' and f>=int(os.environ.get('FROM','1')) and f<=int(os.environ.get('TO','9999')):
            sc.render.filepath=f'{out}/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    print('BALL',tuple(round(v,2) for v in ball.location),'D0',tuple(round(v,2) for v in D[0].location))
    n=sum(1 for t in t_fall if t is not None); print('FELL',n,'of',len(D),'last',max([t for t in t_fall if t] or [0]))
    json.dump(t_fall,open(os.environ['OUTD']+'/falls.json','w'))
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; run(a[0],int(a[1]),(int(a[2]),int(a[3])))
