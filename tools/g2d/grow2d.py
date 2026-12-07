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
    rnd=random.Random(seed); r=rnd.choice([0.07,0.08,0.09]); gr=rnd.choice([1.25,1.3,1.35]); phi=rnd.uniform(0,6.28); w=rnd.choice([-1,1])*rnd.uniform(0.5,0.9)
    t=0.0; balls=[]; ev=[]; traj=[]; esc=0; stuck_at=None
    while t<16:
        # one ball
        a=rnd.uniform(0,6.28); p=[0.0,0.0]; v=[2.2*math.cos(a),2.2*math.sin(a)]; t0=t; nb=0; out=False; frames=[]
        can=r<HALF-0.03
        while t-t0<(5.5 if can else 2.2) and not out:
            v[1]-=G*DT; p[0]+=v[0]*DT; p[1]+=v[1]*DT; t+=DT
            d=math.hypot(*p)
            if d+r>1.0:
                th=math.atan2(p[1],p[0]); gc=phi+w*t
                if can and abs(adiff(th,gc))<HALF-r*1.0 and (v[0]*p[0]+v[1]*p[1])>0:
                    out=True; ev.append(('esc',t,esc)); esc+=1
                else:
                    nx,ny=p[0]/d,p[1]/d; dn=v[0]*nx+v[1]*ny
                    if dn>0: v[0]-=2*dn*nx; v[1]-=2*dn*ny; nb+=1; ev.append(('b',t,nb,len(balls)))
                    p[0]=nx*(1-r-0.002); p[1]=ny*(1-r-0.002)
            if int(round(t/DT))%16==0: frames.append((t,p[0],p[1]))
        balls.append(dict(r=r,t0=t0,t1=t,frames=frames,out=out,nb=nb))
        if not out: stuck_at=t; break
        t+=0.55; r*=gr
    return dict(balls=balls,ev=ev,phi=phi,w=w,esc=esc,stuck=stuck_at,total=t,r0=balls[0]['r'],gr=gr)
def pick(seed0):
    for sd in range(seed0,seed0+4000):
        d=sim(sd)
        if d['stuck'] and 4<=d['esc']<=7 and 11.5<=d['total']<=14.5: return sd,d
    return None,None
def render(out,seed,hue):
    sd,d=pick(seed)
    if not d: print('RESULT noseed'); return
    os.makedirs(out+'/f',exist_ok=True); S=1.5; w,h=int(W*S),int(H*S); cx,cy=w/2,h*0.50; R=w*0.43
    col=tuple(int(255*c) for c in colorsys.hsv_to_rgb(hue,0.75,1.0)); col2=tuple(int(255*c) for c in colorsys.hsv_to_rgb((hue+0.12)%1,0.6,1.0))
    F=lambda z:ImageFont.truetype(FP,int(z*S))
    nf=int((d['total']+2.0)*FPS); balls=d['balls']; base=d['r0']
    for f in range(nf):
        t=f/FPS; im=Image.new('RGB',(w,h),(12,14,34)); dr=ImageDraw.Draw(im)
        gc=d['phi']+d['w']*t; deg=-math.degrees(gc)
        # ring with gap (PIL angles clockwise from +x, y down)
        gl=tuple(int(x*0.28) for x in col)
        dr.arc([cx-R,cy-R,cx+R,cy+R],start=deg+math.degrees(HALF),end=deg+360-math.degrees(HALF),fill=gl,width=int(30*S))
        dr.arc([cx-R,cy-R,cx+R,cy+R],start=deg+math.degrees(HALF),end=deg+360-math.degrees(HALF),fill=col,width=int(11*S))
        cur=None; esc=0
        for i,b in enumerate(balls):
            if t>=b['t0']-0.001 and (t<=b['t1']+0.4 or i==len(balls)-1): cur=(i,b)
            if b['out'] and t>b['t1']: esc=i+1
        # trail + ball
        if cur:
            i,b=cur; fr=[q for q in b['frames'] if q[0]<=t]
            if fr:
                for k in range(1,min(len(fr),40)):
                    q0,q1=fr[-k-1],fr[-k]; a=1-k/40; c=tuple(int(x*a*0.7) for x in col2)
                    dr.line([cx+q0[1]*R,cy-q0[2]*R,cx+q1[1]*R,cy-q1[2]*R],fill=c,width=max(2,int(b['r']*R*0.35)))
                q=fr[-1]; rr=b['r']*R
                if t>b['t1']+0.0 and b['out']: rr*=max(0.0,1-(t-b['t1'])/0.4)
                for g_,al in ((2.2,0.12),(1.5,0.25)): 
                    gcol=tuple(int(x*al) for x in col2); dr.ellipse([cx+q[1]*R-rr*g_,cy-q[2]*R-rr*g_,cx+q[1]*R+rr*g_,cy-q[2]*R+rr*g_],fill=gcol)
                dr.ellipse([cx+q[1]*R-rr,cy-q[2]*R-rr,cx+q[1]*R+rr,cy-q[2]*R+rr],fill=(255,240,200) if rr>0 else None)
        pct=int(100*(cur[1]['r']/base)) if cur else 100
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((w-wd)/2,y*S),s,font=ft,fill=fill)
        T("How big before",150,72); T("it gets stuck?",235,72)
        stuck=t>=d['stuck']-0.3
        T(f"Escapes: {esc}",1560,64,col2); T(f"Ball size: {pct}%",1655,44,(190,190,200))
        if stuck: T(f"STUCK AT {pct}%!",1460,70,(255,90,110))
        elif esc>0 and t-balls[esc-1]['t1']<0.5: T("ESCAPED! NEXT ONE IS BIGGER",1460,44,(120,255,200))
        T("SUBSCRIBE FOR PART 2",1790,36,(255,255,255))
        im=im.resize((W,H),Image.LANCZOS); im.save(f'{out}/f/{f:04d}.png')
    # audio
    import wave4; from wave3 import mix_audio
    SC=[261.63,293.66,329.63,392.0,440.0,523.25,587.33,659.25,783.99,880.0,1046.5]
    snd=[]
    for e in d['ev']:
        if e[0]=='b': snd.append((e[1],wave4.marimba(SC[min(e[2]-1,len(SC)-1)],0.3,0.22)))
        else: snd.append((e[1],wave4.marimba(1318.5,0.6,0.25))); snd.append((e[1]+0.08,wave4.marimba(1760.0,0.6,0.2)))
    for i,fq in enumerate([196.0,146.8,98.0]): snd.append((d['stuck']+0.05*i,wave4.marimba(fq,1.3,0.35)))
    dur=d['total']+2.0; mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/grow2d.mp4',shell=True,check=True)
    json.dump({'seed':sd,'esc':d['esc'],'dur':dur,'stuck_pct':int(100*balls[-1]['r']/base)},open(out+'/grow2d.json','w'))
    print('RESULT',sd,'esc',d['esc'],'dur',round(dur,1),'stuckpct',int(100*balls[-1]['r']/base))
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True); render(o,int(sys.argv[2]),float(sys.argv[3]) if len(sys.argv)>3 else 0.55)
