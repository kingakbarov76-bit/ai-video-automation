"""Real-physics drop test: two identical-size metal spheres of different mass fall from the same height.
Numbers are computed from real kinematics (t = sqrt(2h/g), v = sqrt(2gh), air drag ignored).
usage: drop2d.py OUTDIR SEED -> OUTDIR/drop2d.mp4 ; prints 'RESULT seed m1 m2 h t v'"""
import sys, os, math, random, subprocess
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import fx
W,H=1080,1920; FPS=30; G=9.81
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
THEMES=[dict(bg=((10,12,30),(30,10,50)),acc=(255,200,60),gnd=(70,230,235)),
        dict(bg=((8,24,44),(10,10,34)),acc=(130,230,255),gnd=(255,170,80)),
        dict(bg=((26,14,12),(10,8,22)),acc=(255,120,90),gnd=(120,240,200))]
PAIRS=[(1,10),(1,10),(2,20),(5,50),(1,100)]
def bgimg(th):
    a=np.array(th['bg'][0],np.float32); b=np.array(th['bg'][1],np.float32)
    t=np.linspace(0,1,H,dtype=np.float32)[:,None,None]
    arr=(a*(1-t)+b*t)*np.ones((1,W,1),np.float32)
    return Image.fromarray(arr.astype(np.uint8))
def thud(vol=0.6):
    sr=44100; n=int(sr*0.45); t=np.arange(n)/sr
    rng=np.random.RandomState(3)
    return (np.sin(2*np.pi*62*t)*np.exp(-t*12)+0.5*np.sin(2*np.pi*140*t)*np.exp(-t*22)+0.25*rng.randn(n)*np.exp(-t*60))*vol
def ball(dr,cx,cy,r,dark):
    base=(150,160,175) if not dark else (70,76,92)
    dr.ellipse([cx-r,cy-r,cx+r,cy+r],fill=base,outline=(235,240,250),width=4)
    dr.ellipse([cx-r*0.55,cy-r*0.62,cx-r*0.05,cy-r*0.2],fill=tuple(min(255,c+70) for c in base))
def render(out,seed):
    rnd=random.Random(seed); th=rnd.choice(THEMES); m1,m2=rnd.choice(PAIRS); h=rnd.choice([1,1.5,2,3])
    heavy_left=rnd.random()<0.5
    ml,mr=(m2,m1) if heavy_left else (m1,m2)
    tfall=math.sqrt(2*h/G); v=math.sqrt(2*G*h); SLOW=4.0; e=0.55
    os.makedirs(out+'/f',exist_ok=True)
    r=104; GY=1240; top=470; D=GY-r-top
    XL,XR=310,770; t_rel=0.9
    # real-time trajectory y(t) (metres of fall -> pixels), bounces with restitution e
    def fall_m(t):
        if t<=tfall: return 0.5*G*t*t
        tt=t-tfall; vv=e*v; hh=h  # position as metres fallen from start (h at ground)
        k=0
        while True:
            tb=2*vv/G
            if tt<tb: return h-(vv*tt-0.5*G*tt*tt)
            tt-=tb; vv*=e
            k+=1
            if vv<0.25 or k>6: return h
    t_land=t_rel+tfall*SLOW
    dur=t_land+1.7+2.5
    nf=int(dur*FPS); bg=bgimg(th); fx_t=[]
    F=lambda z:ImageFont.truetype(FP,z)
    im0=None; LB=14
    for f in range(nf):
        t=f/FPS; im=bg.copy(); dr=ImageDraw.Draw(im)
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((W-wd)/2,y),s,font=ft,fill=fill)
        dr.rectangle([0,GY,W,H],fill=tuple(int(c*0.16) for c in th['gnd']))
        dr.line([0,GY,W,GY],fill=th['gnd'],width=8)
        # height ruler
        rx=110
        dr.line([rx,top,rx,GY],fill=(120,130,160),width=4)
        for yy in (top,GY): dr.line([rx-18,yy,rx+18,yy],fill=(120,130,160),width=4)
        hs=(f"{h:g} m"); ft=F(46); dr.text((rx+26,(top+GY)/2-30),hs,font=ft,fill=(200,206,226))
        # position
        if t<t_rel: s=0.0
        else:
            s=fall_m((t-t_rel)/SLOW)
        cy=top+D*(s/h)
        # squash flash at impact
        tl=t-t_land
        for cx,ms in ((XL,ml),(XR,mr)):
            ball(dr,cx,cy,r,ms>min(ml,mr))
            ft=F(54); lab=f"{ms:g} kg"; wd=dr.textlength(lab,font=ft)
            dr.text((cx-wd/2,cy-32),lab,font=ft,fill=(255,255,255) if ms>min(ml,mr) else (20,24,36))
        if 0<=tl<0.35:
            a=1-tl/0.35
            for cx in (XL,XR):
                rr=r+120*(tl/0.35); dr.ellipse([cx-rr,GY-rr*0.18,cx+rr,GY+rr*0.18],outline=tuple(int(c*a) for c in th['gnd']),width=6)
        # text
        T("WHICH HITS",110,92); T("THE GROUND FIRST?",215,76,th['acc'])
        if t<t_land:
            real_t=max(0,(t-t_rel)/SLOW) if t>=t_rel else 0
            vel=min(v,G*real_t)
            T(f"{vel:0.1f} m/s",1300,92,(255,255,255))
        else:
            T("AT THE SAME TIME!",1285,70,th['acc'])
            T(f"{tfall:0.2f} s  ·  {v:0.1f} m/s",1385,54,(220,226,245))
        im=fx.post(im)
        if f==0: im0=im.copy()
        if f>=nf-LB: im=Image.blend(im,im0,(f-(nf-LB)+1)/LB)
        im.save(f'{out}/f/{f:04d}.png')
    import wave3
    snd=[(t_land,thud(0.7))]
    vv=e*v; tt=t_land
    for k in range(3):
        tb=2*vv/G*SLOW; tt+=tb; vv*=e
        snd.append((tt,thud(0.5*(0.6**k))))
    wave3.mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/drop2d.mp4',shell=True,check=True)
    print('RESULT',seed,ml,mr,h,round(tfall,2),round(v,1))
if __name__=='__main__': render(sys.argv[1],int(sys.argv[2]))
