"""2D 'how big before it gets stuck?' generator: one ring with a rotating gap; each ball that escapes makes the next one bigger.
Fast (seconds per video). usage: grow2d.py OUTDIR SEED [HUE]  -> OUTDIR/grow2d.mp4 (+ .json meta)"""
import sys, os, math, json, random, colorsys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
W,H=1080,1920; FPS=30; DT=1/480; G=13.0; HALF=0.30
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def adiff(a,b): return (a-b+math.pi)%(2*math.pi)-math.pi
def sim(seed):
    rnd=random.Random(seed); r=rnd.choice([0.07,0.08,0.09]); gr=rnd.choice([1.25,1.3,1.35]); phi=rnd.uniform(0,6.28); w=rnd.choice([-1,1])*rnd.uniform(0.45,1.2); half=rnd.choice([0.25,0.29,0.33,0.37]); v0=rnd.choice([1.6,2.2,2.8])
    t=0.0; balls=[]; ev=[]; traj=[]; esc=0; stuck_at=None
    while t<16:
        # one ball
        a=rnd.uniform(0,6.28); p=[0.0,0.0]; v=[v0*math.cos(a),v0*math.sin(a)]; t0=t; nb=0; out=False; frames=[]
        can=r<half-0.03
        while t-t0<(5.5 if can else 2.2) and not out:
            v[1]-=G*DT; p[0]+=v[0]*DT; p[1]+=v[1]*DT; t+=DT
            d=math.hypot(*p)
            if d+r>1.0:
                th=math.atan2(p[1],p[0]); gc=phi+w*t
                if can and abs(adiff(th,gc))<half-r*1.0 and (v[0]*p[0]+v[1]*p[1])>0:
                    out=True; ev.append(('esc',t,esc)); esc+=1
                else:
                    nx,ny=p[0]/d,p[1]/d; dn=v[0]*nx+v[1]*ny
                    if dn>0: v[0]-=2*dn*nx; v[1]-=2*dn*ny; nb+=1; ev.append(('b',t,nb,len(balls)))
                    p[0]=nx*(1-r-0.002); p[1]=ny*(1-r-0.002)
            if int(round(t/DT))%16==0: frames.append((t,p[0],p[1]))
        balls.append(dict(r=r,t0=t0,t1=t,frames=frames,out=out,nb=nb))
        if not out: stuck_at=t; break
        t+=0.55; r*=gr
    return dict(half=half,balls=balls,ev=ev,phi=phi,w=w,esc=esc,stuck=stuck_at,total=t,r0=balls[0]['r'],gr=gr)
def pick(seed0):
    for sd in range(seed0,seed0+4000):
        d=sim(sd)
        if d['stuck'] and 3<=d["esc"]<=5 and 9.0<=d["total"]<=12.0: return sd,d
    return None,None
THEMES=[  # bg top, bg bottom, ring hue offset, ball colour, scale (semitone steps), bg style
 dict(n='night',bg=((12,14,34),(30,10,48)),ball=(255,240,200),sty='stars',sc=[0,2,4,7,9,12,14,16,19,21,24]),
 dict(n='sunset',bg=((52,18,40),(14,10,36)),ball=(255,225,170),sty='bokeh',sc=[0,2,3,7,8,12,14,15,19,20,24]),
 dict(n='ocean',bg=((6,30,52),(4,10,30)),ball=(210,245,255),sty='bubbles',sc=[0,3,5,7,10,12,15,17,19,22,24]),
 dict(n='candy',bg=((44,14,60),(16,8,40)),ball=(255,205,235),sty='grid',sc=[0,2,4,7,9,12,14,16,19,21,24]),
 dict(n='forest',bg=((8,40,30),(6,14,22)),ball=(230,255,200),sty='bokeh',sc=[0,2,5,7,9,12,14,17,19,21,24]),
 dict(n='mono',bg=((18,18,22),(6,6,10)),ball=(250,250,250),sty='grid',sc=[0,2,4,5,7,9,11,12,14,16,17])]
def bgimg(w,h,th,rnd):
    top,bot=th['bg']; y=np.linspace(0,1,h,dtype=np.float32)[:,None,None]
    a=np.array(top,np.float32)*(1-y)+np.array(bot,np.float32)*y; im=Image.fromarray(np.broadcast_to(a,(h,w,3)).astype(np.uint8).copy()); d=ImageDraw.Draw(im)
    if th['sty']=='stars':
        for _ in range(90): x,yy,r=rnd.uniform(0,w),rnd.uniform(0,h),rnd.uniform(1,3.5); c=int(rnd.uniform(70,200)); d.ellipse([x-r,yy-r,x+r,yy+r],fill=(c,c,min(255,c+40)))
    elif th['sty']=='bokeh':
        ov=Image.new('RGB',(w,h),(0,0,0)); od=ImageDraw.Draw(ov)
        for _ in range(18): x,yy,r=rnd.uniform(0,w),rnd.uniform(0,h),rnd.uniform(60,190); od.ellipse([x-r,yy-r,x+r,yy+r],fill=tuple(int(c*0.22) for c in colorsys.hsv_to_rgb(rnd.random(),0.5,1.0) and [255*q for q in colorsys.hsv_to_rgb(rnd.random(),0.5,1.0)]))
        from PIL import ImageFilter; im=Image.blend(im,Image.eval(ov.filter(ImageFilter.GaussianBlur(40)),lambda v:min(255,v*2)),0.5); d=ImageDraw.Draw(im)
    elif th['sty']=='bubbles':
        for _ in range(40): x,yy,r=rnd.uniform(0,w),rnd.uniform(0,h),rnd.uniform(8,40); d.ellipse([x-r,yy-r,x+r,yy+r],outline=(60,120,160),width=3)
    else:
        for gx in range(0,w,int(w/9)): d.line([gx,0,gx,h],fill=(26,28,48),width=2)
        for gy in range(0,h,int(w/9)): d.line([0,gy,w,gy],fill=(26,28,48),width=2)
    return im
def render(out,seed,hue):
    sd,d=pick(seed)
    if not d: print('RESULT noseed'); return
    os.makedirs(out+'/f',exist_ok=True); S=1.5; w,h=int(W*S),int(H*S); cx,cy=w/2,h*0.40; R=w*0.40
    rv=random.Random(sd*31+7); th=rv.choice(THEMES); hue=(hue+rv.random())%1; ringsty=rv.choice(['solid','dashed','double']); face=rv.random()<0.6; half=d['half']
    bgi=bgimg(w,h,th,random.Random(sd)); HUD=rv.choice([("How big before","it gets stuck?"),("Will the ball","fit through?"),("Bigger every","escape..."),("Giant ball","vs tiny gap"),("Will it ever","get stuck?"),("Can it still","squeeze out?"),("When does it","stop growing?"),("Too big to","escape?"),("Stuck or","free?"),("How many","escapes?")]); CTA=rv.choice(["SUBSCRIBE - NEW ONE EVERY DAY","SEND THIS TO A FRIEND - THEN FOLLOW","GUESS THE SIZE - SUBSCRIBE FOR PART 2"])
    col=tuple(int(255*c) for c in colorsys.hsv_to_rgb(hue,0.95,1.0)); col2=tuple(int(255*c) for c in colorsys.hsv_to_rgb((hue+0.12)%1,0.8,1.0))
    F=lambda z:ImageFont.truetype(FP,int(z*S))
    nf=int((d["total"]+1.0)*FPS); balls=d['balls']; base=d['r0']
    im0=None; LB=14
    for f in range(nf):
        t=f/FPS; im=bgi.copy(); dr=ImageDraw.Draw(im)
        gc=d['phi']+d['w']*t; deg=-math.degrees(gc)
        # ring with gap (PIL angles clockwise from +x, y down)
        gl=tuple(int(x*0.28) for x in col)
        a0,a1=deg+math.degrees(half),deg+360-math.degrees(half)
        dr.arc([cx-R,cy-R,cx+R,cy+R],start=a0,end=a1,fill=gl,width=int(30*S))
        if ringsty=='dashed':
            k=a0
            while k<a1-6: dr.arc([cx-R,cy-R,cx+R,cy+R],start=k,end=min(a1,k+7),fill=col,width=int(13*S)); k+=11
        else: dr.arc([cx-R,cy-R,cx+R,cy+R],start=a0,end=a1,fill=col,width=int(11*S))
        if ringsty=='double': dr.arc([cx-R+22*S,cy-R+22*S,cx+R-22*S,cy+R-22*S],start=a0,end=a1,fill=col2,width=int(4*S))
        cur=None; esc=0
        for i,b in enumerate(balls):
            if t>=b['t0']-0.001 and (t<=b['t1']+0.4 or i==len(balls)-1): cur=(i,b)
            if b['out'] and t>b['t1']: esc=i+1
        if cur is None: cur=(0,balls[0])
        # trail + ball
        if cur:
            i,b=cur; fr=[q for q in b['frames'] if q[0]<=t] or [b['frames'][0]]
            if fr:
                for k in range(1,min(len(fr),40)):
                    q0,q1=fr[-k-1],fr[-k]; a=1-k/40; c=tuple(int(x*(0.35+0.65*a)) for x in col2)
                    dr.line([cx+q0[1]*R,cy-q0[2]*R,cx+q1[1]*R,cy-q1[2]*R],fill=c,width=max(2,int(b['r']*R*0.35)))
                q=fr[-1]; rr=b['r']*R
                if t>b['t1']+0.0 and b['out']: rr*=max(0.0,1-(t-b['t1'])/0.4)
                if rr>2:
                    g_=1.45; dr.ellipse([cx+q[1]*R-rr*g_,cy-q[2]*R-rr*g_,cx+q[1]*R+rr*g_,cy-q[2]*R+rr*g_],outline=col2,width=max(3,int(rr*0.09)))
                dr.ellipse([cx+q[1]*R-rr,cy-q[2]*R-rr,cx+q[1]*R+rr,cy-q[2]*R+rr],fill=th['ball'] if rr>0 else None)
                if face and rr>6*S:
                    bx_,by_=cx+q[1]*R,cy-q[2]*R; ex=rr*0.32; er=max(2,rr*0.17); stk_=t>=d['stuck']-0.3
                    for sx in (-1,1):
                        if stk_: dr.line([bx_+sx*ex-er,by_-rr*0.15-er,bx_+sx*ex+er,by_-rr*0.15+er],fill=(40,30,40),width=max(2,int(er*0.5))); dr.line([bx_+sx*ex-er,by_-rr*0.15+er,bx_+sx*ex+er,by_-rr*0.15-er],fill=(40,30,40),width=max(2,int(er*0.5)))
                        else: dr.ellipse([bx_+sx*ex-er,by_-rr*0.15-er,bx_+sx*ex+er,by_-rr*0.15+er],fill=(30,25,40))
                    if stk_: dr.arc([bx_-rr*0.3,by_+rr*0.25,bx_+rr*0.3,by_+rr*0.6],start=180,end=360,fill=(40,30,40),width=max(2,int(er*0.45)))
                    else: dr.arc([bx_-rr*0.3,by_+rr*0.05,bx_+rr*0.3,by_+rr*0.45],start=20,end=160,fill=(40,30,40),width=max(2,int(er*0.45)))
        pct=int(100*(cur[1]['r']/base)) if cur else 100
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((w-wd)/2,y*S),s,font=ft,fill=fill)
        T(HUD[0],150,72); T(HUD[1],235,72)
        stuck=t>=d['stuck']-0.3
        T(f"Escapes: {esc}",1290,64,col2); T(f"Ball size: {pct}%",1368,44,(190,190,200))
        if stuck: T(f"STUCK AT {pct}%!",1215,64,(255,90,110))
        elif esc>0 and t-balls[esc-1]['t1']<0.5: T("ESCAPED! NEXT ONE IS BIGGER",1225,44,(120,255,200))
        T(CTA,1432,36,(255,255,255))
        im=im.resize((W,H),Image.LANCZOS)
        if f==0: im0=im.copy()
        if f>=nf-LB: im=Image.blend(im,im0,(f-(nf-LB)+1)/LB)
        im.save(f'{out}/f/{f:04d}.png')
    # audio
    import wave4; from wave3 import mix_audio
    root=rv.choice([220.0,246.94,261.63,293.66]); SC=[root*2**(k/12) for k in th['sc']]
    snd=[]
    for e in d['ev']:
        if e[0]=='b': snd.append((e[1],wave4.marimba(SC[min(e[2]-1,len(SC)-1)],0.3,0.22)))
        else: snd.append((e[1],wave4.marimba(1318.5,0.6,0.25))); snd.append((e[1]+0.08,wave4.marimba(1760.0,0.6,0.2)))
    for i,fq in enumerate([196.0,146.8,98.0]): snd.append((d['stuck']+0.05*i,wave4.marimba(fq,1.3,0.35)))
    dur=d["total"]+1.0; mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/grow2d.mp4',shell=True,check=True)
    json.dump({'seed':sd,'esc':d['esc'],'dur':dur,'stuck_pct':int(100*balls[-1]['r']/base)},open(out+'/grow2d.json','w'))
    print('RESULT',sd,'esc',d['esc'],'dur',round(dur,1),'stuckpct',int(100*balls[-1]['r']/base))
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True); render(o,int(sys.argv[2]),float(sys.argv[3]) if len(sys.argv)>3 else 0.55)
