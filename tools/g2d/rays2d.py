"""2D 'light rays bounce inside a mirror circle' generator: rays shoot from an off-centre point, reflect; counter of reflections;
final pattern is a glowing caustic. usage: rays2d.py OUTDIR SEED -> OUTDIR/rays2d.mp4"""
import sys, os, math, random, subprocess, colorsys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
W,H=1080,1920; FPS=30
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def render(out,seed):
    rv=random.Random(seed); hue0=rv.random(); off=rv.choice([0.18,0.3,0.42,0.55,0.66]); NR=rv.choice([72,96,120]); K=rv.choice([14,18,22])
    CX,CY,R=540.0,740.0,440.0; ang0=rv.uniform(0,6.28)
    sx,sy=CX+off*R*math.cos(ang0),CY+off*R*math.sin(ang0)
    paths=[]
    for i in range(NR):
        a=2*math.pi*(i+0.5)/NR; p=np.array([sx,sy]); d=np.array([math.cos(a),math.sin(a)]); pts=[p.copy()]
        for k in range(K):
            q=p-[CX,CY]; b=q@d; c=q@q-R*R; disc=b*b-c; tt=-b+math.sqrt(max(disc,0)); p=p+d*tt; n=(p-[CX,CY]); n=n/np.hypot(n[0],n[1]); p=np.array([CX,CY])+n*R; d=d-2*(d@n)*n; d=d/np.hypot(d[0],d[1]); pts.append(p.copy())
        paths.append(pts)
    dur=K*0.42+3.0; nf=int(dur*FPS); os.makedirs(out+'/f',exist_ok=True); F=lambda z:ImageFont.truetype(FP,int(z))
    bg=Image.new('RGB',(W,H)); bd=ImageDraw.Draw(bg)
    for y in range(H):
        k=y/H; bd.line([0,y,W,y],fill=(int(8+16*k),int(8+4*k),int(24+20*k)))
    acc=bg.copy(); per=(dur-2.6)/K; ev=[]
    for f in range(nf):
        t=f/FPS; prog=min(K,t/per) if t<K*per else K; kk=min(K-1,int(prog)); fr=prog-kk
        layer=Image.new('RGB',(W,H),(0,0,0)); ld=ImageDraw.Draw(layer)
        if t<K*per:
            for i,pts in enumerate(paths):
                col=tuple(int(11*c) for c in colorsys.hsv_to_rgb((hue0+i/NR*0.7+kk*0.02)%1,0.8,1.0))
                a,b=pts[kk],pts[kk+1]; e=a+(b-a)*fr; ld.line([tuple(a),tuple(e)],fill=col,width=2)
        acc=ImageChops.add(acc,layer) if f%1==0 else acc
        im=acc.copy(); dr=ImageDraw.Draw(im)
        dr.ellipse([CX-R-5,CY-R-5,CX+R+5,CY+R+5],outline=(255,255,255),width=5); dr.ellipse([sx-10,sy-10,sx+10,sy+10],fill=(255,255,255))
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((W-wd)/2,y),s,font=ft,fill=fill)
        T("Will They All Come Back?",150,62); T("Light rays bouncing in a mirror circle",245,34,(200,205,225))
        n=min(K,int(prog)+ (1 if t>0 else 0)); T(f"{n*NR:,}",1230,92,tuple(int(255*c) for c in colorsys.hsv_to_rgb((hue0+n*0.02)%1,0.5,1.0)))
        T("REFLECTIONS",1345,38,(200,205,225)); T("SUBSCRIBE - NEW ONE EVERY DAY",1425,32,(255,255,255))
        import fx; im=fx.post(im)
        im.save(f'{out}/f/{f:04d}.png')
        if t<K*per and int(t/per*4)!=int((t-1/FPS)/per*4): ev.append(t)
    import wave4; from wave3 import mix_audio
    SC=[196.0,220.0,246.9,261.6,293.7,329.6,392.0,440.0,493.9,523.3,587.3,659.3,784.0]; snd=[]
    for j,tt in enumerate(ev): snd.append((tt,wave4.marimba(SC[(j*2)%len(SC)]*(1 if j%8<4 else 1.0),0.5,0.28)))
    mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/rays2d.mp4',shell=True,check=True)
    print('RESULT',seed,'rays',NR,'K',K)
if __name__=='__main__': render(sys.argv[1],int(sys.argv[2]))
