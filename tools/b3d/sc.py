import bpy, math, sys, os, colorsys
def lin(c): return tuple((v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4) for v in c)
def hsv(h,s=0.75,v=1.0): return lin(colorsys.hsv_to_rgb(h%1,s,v))
def mat(col,rough=0.2,metal=0.0,coat=0.8,emit=0.0):
    m=bpy.data.materials.new('m'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if 'Coat Weight' in b.inputs: b.inputs['Coat Weight'].default_value=coat
    if emit and 'Emission Strength' in b.inputs:
        b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=emit
    return m
def setup(res,samples,bg,bgstr=0.4):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
    sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=samples; sc.cycles.use_denoising=True
    sc.render.resolution_x,sc.render.resolution_y=res; sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    try: sc.view_settings.view_transform='Filmic'
    except Exception: pass
    try: sc.view_settings.look='Medium High Contrast'
    except Exception: pass
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; n=w.node_tree.nodes['Background']
    n.inputs[0].default_value=(*bg,1); n.inputs[1].default_value=bgstr
    return sc
def sphere(r,mt,seg=48):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r,segments=seg,ring_count=seg//2); o=bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(mt); return o
def box(sz,mt,bevel=0.05):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.object; o.scale=sz
    b=o.modifiers.new('b','BEVEL'); b.width=bevel; b.segments=4; b.limit_method='NONE'
    bpy.ops.object.shade_smooth(); o.data.materials.append(mt); return o
def light(loc,rot,energy,size):
    bpy.ops.object.light_add(type='AREA',location=loc); L=bpy.context.object; L.data.energy=energy; L.data.size=size; L.rotation_euler=[math.radians(a) for a in rot]; return L
def camera(loc,rot,lens=40):
    bpy.ops.object.camera_add(location=loc,rotation=[math.radians(a) for a in rot]); c=bpy.context.object; bpy.context.scene.camera=c; c.data.lens=lens; return c
def plane(size,loc,rot,mt):
    bpy.ops.mesh.primitive_plane_add(size=size,location=loc,rotation=[math.radians(a) for a in rot]); o=bpy.context.object; o.data.materials.append(mt); return o

# ---------- WAVE ----------
WT=3.0
def wave_build(res,smp):
    sc=setup(res,smp,(0.02,0.02,0.06),0.3)
    plane(60,(0,0,-0.6),(0,0,0),mat((0.03,0.03,0.08),0.5,0,0.3))
    S=[]; NX,NY=9,15
    for i in range(NX):
        for j in range(NY):
            x=(i-(NX-1)/2)*0.8; y=(j-(NY-1)/2)*0.8
            d=math.hypot(x,y); h=(d*0.09+math.atan2(y,x)/(2*math.pi)*0.0)
            o=sphere(0.3,mat(hsv(d*0.11+0.02),0.15,0.0,1.0,0.25),32); S.append((o,x,y,d))
    light((-4,-6,9),(40,0,-25),1200,6); light((5,-3,6),(60,0,40),500,5)
    cam=camera((0,-9.0,8.5),(52,0,0),42)
    return sc,S
def wave_set(S,t):
    for o,x,y,d in S:
        ph=2*math.pi*(t/WT-d*0.22)
        o.location=(x,y,0.55*math.sin(ph)); k=1+0.18*math.sin(ph); o.scale=(k,k,k)

# ---------- CUBE ----------
CT=2.0
def cube_build(res,smp):
    sc=setup(res,smp,(0.55,0.75,1.0),0.7)
    cols=[hsv(0.97,0.55,1.0),hsv(0.09,0.6,1.0),hsv(0.15,0.55,1.0),hsv(0.45,0.5,0.95)]
    T=[]
    for r in range(-10,26):
        for c in range(-3,4):
            t=box((0.94,0.94,0.3),mat(cols[(r+c)%4] if False else cols[r%4],0.35,0.0,0.5),0.05); t.location=(c,r,-0.15); T.append(t)
    cube=box((1,1,1),mat((1,1,1),0.1,0.0,1.0),0.1)
    light((-4,-4,8),(40,0,-30),1500,6); light((6,-2,5),(70,0,60),500,4)
    cam=camera((3.2,-6,5.6),(62,0,22),38)
    return sc,(cube,cam)
def ease(u): return u*u*(3-2*u)*0.5+u*0.5
def cube_set(O,t):
    cube,cam=O; n=int(t//0.5); u=(t%0.5)/0.5; th=math.radians(90)*ease(u)
    cy=n-0.0; piv=cy+0.5
    cube.location=(0,piv+(-0.5*math.cos(th)+0.5*math.sin(th)),0.5*math.sin(th)+0.5*math.cos(th)); cube.rotation_euler=(-th,0,0)
    yc=t*2.0
    cam.location=(3.2,-6+yc,5.6)

# ---------- PENDULUM ----------
PT=6.0
def pend_build(res,smp):
    sc=setup(res,smp,(0.04,0.05,0.12),0.3)
    top=3.2; bar=box((0.12,5.2,0.12),mat((0.8,0.8,0.85),0.2,1.0,0.2),0.03); bar.location=(0,0,top)
    P=[]; N=12
    for i in range(N):
        y=(i-(N-1)/2)*0.46; col=hsv(i/N*0.85)
        b=sphere(0.22,mat(col,0.12,0.0,1.0,0.2)); 
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012,depth=1.0); s=bpy.context.object; s.data.materials.append(mat((0.9,0.9,0.9),0.3,1.0,0))
        P.append((b,s,y,3+i))
    light((-5,-6,6),(50,0,-30),1500,6); light((6,-4,2),(80,0,50),500,5)
    cam=camera((5.0,-6.6,1.9),(84,0,37),30)
    return sc,P
def pend_set(P,t):
    L=4.2; top=3.2
    for b,s,y,n in P:
        th=0.42*math.cos(2*math.pi*n*t/PT)
        x=L*math.sin(th); z=top-L*math.cos(th)
        b.location=(x,y,z)
        s.scale=(1,1,L); s.location=(x/2,y,top-L*math.cos(th)/2); s.rotation_euler=(0,-th,0)

MODES={'wave':(wave_build,wave_set,WT),'cube':(cube_build,cube_set,CT),'pend':(pend_build,pend_set,PT)}
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; mode=a[0]; smp=int(a[1]); res=(int(a[2]),int(a[3])); frames=a[4]  # 'k' single or 'all'
    build,setf,T=MODES[mode]; sc,O=build(res,smp); out=f'/tmp/b3d2/fr_{mode}'; os.makedirs(out,exist_ok=True)
    nfr=int(T*30)
    idx=range(nfr) if frames=='all' else [int(frames)]
    for i in idx:
        setf(O,i/30.0); sc.render.filepath=f'{out}/{i:04d}.png'; bpy.ops.render.render(write_still=True)
