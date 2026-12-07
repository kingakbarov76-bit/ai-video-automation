"""2D top-down rainbow domino spiral: one chain reaction, every domino plays a note. Fast (seconds per video).
usage: dom2d.py OUTDIR SEED [HUE] -> OUTDIR/dom2d.mp4"""
import sys, os, math, json, random, colorsys, subprocess
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
W,H=1080,1920; FPS=30
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def spiral(n,rnd):
    # Archimedean spiral r=b*theta with spacing s along the curve; rotating direction random
    b=0.0155; s=0.045; th=2.2; dirn=rnd.choice([-1,1]); off=rnd.uniform(0,6.28); pts=[]
    for i in range(n):
        r=b*th; pts.append((r*math.cos(dirn*th+off),r*math.sin(dirn*th+off),dirn*th+off+dirn*math.pi/2+0.0)); th+=s/ math.sqrt(r*r+b*b)
    return pts
def render(out,seed,hue=0.0):
    rnd=random.Random(seed); n=rnd.choice([150,170,190]); P=spiral(n,rnd); os.makedirs(out+'/f',exist_ok=True)
    S=1.5; w,h=int(W*S),int(H*S); rmax=max(math.hypot(p[0],p[1]) for p in P); sc=min(w*0.46/rmax,(1100*S)/2/rmax); cx,cy=w/2,h*0.50
    dt=0.062; t0=0.6; dur=t0+n*dt+2.4; nf=int(dur*FPS); F=lambda z:ImageFont.truetype(FP,int(z*S))
    cols=[tuple(int(255*c) for c in colorsys.hsv_to_rgb((hue+i/n*1.6)%1,0.78,1.0)) for i in range(n)]
    dl=0.032*sc; dw=0.020*sc; hh=0.050*sc    # domino length (along path), width, height
    for f in range(nf):
        t=f/FPS; im=Image.new('RGB',(w,h),(13,14,30)); dr=ImageDraw.Draw(im); fell=0
        for i,(x,y,hd) in enumerate(P):
            ti=t0+i*dt; k=(t-ti)/0.16; k=max(0,min(1,k)); X=cx+x*sc; Y=cy+y*sc
            ux,uy=math.cos(hd),math.sin(hd); nx,ny=-uy,ux        # u = fall direction, n = width direction
            if t>=ti: fell=i+1
            ang=k*math.pi/2; foot=dl*math.cos(ang)+hh*math.sin(ang)
            c=cols[i]; dim=1.0 if k<1 else 0.55
            c=tuple(int(v*dim) for v in c)
            if k>0 and k<1: c=tuple(min(255,int(v*1.15+40)) for v in c)
            # footprint rectangle from the pivot edge (back) forward by 'foot'
            bx,by=X-ux*dl/2,Y-uy*dl/2; ex,ey=bx+ux*foot,by+uy*foot
            poly=[(bx+nx*dw/2,by+ny*dw/2),(bx-nx*dw/2,by-ny*dw/2),(ex-nx*dw/2,ey-ny*dw/2),(ex+nx*dw/2,ey+ny*dw/2)]
            if k==0:   # standing: a bright top + a short shadow to the side for depth
                sh=[(px+7*S,py+7*S) for px,py in poly]; dr.polygon(sh,fill=(5,6,16))
            dr.polygon(poly,fill=c)
            if 0<k<1: dr.polygon(poly,outline=(255,255,255))
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((w-wd)/2,y*S),s,font=ft,fill=fill)
        T(f"{n} dominoes",140,76); T("One chain reaction",235,56,(200,205,225))
        T(f"Fallen: {fell}/{n}",1560,60,(255,255,255) if fell<n else (120,255,200))
        if fell>=n: T("PERFECT!",1470,80,(120,255,200))
        T("FOLLOW FOR MORE - EVERY DAY A NEW ONE",1790,34,(255,255,255))
        im=im.resize((W,H),Image.LANCZOS); im.save(f'{out}/f/{f:04d}.png')
    import wave4; from wave3 import mix_audio
    SC=[261.63,293.66,329.63,392.0,440.0,523.25,587.33,659.25,783.99,880.0,1046.5,1174.7]; snd=[]
    for i in range(n): snd.append((t0+i*dt+0.08,wave4.marimba(SC[(i*3)%len(SC)]*(1 if i<n//2 else 1.0),0.22,0.10)))
    snd.append((t0+n*dt+0.1,wave4.marimba(1046.5,1.0,0.3))); snd.append((t0+n*dt+0.25,wave4.marimba(1568.0,1.4,0.3)))
    mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/dom2d.mp4',shell=True,check=True)
    json.dump({'n':n,'dur':dur},open(out+'/dom2d.json','w')); print('RESULT',seed,'n',n,'dur',round(dur,1))
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True); render(o,int(sys.argv[2]),float(sys.argv[3]) if len(sys.argv)>3 else 0.0)
