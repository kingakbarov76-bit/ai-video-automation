"""2D top-down rainbow domino spiral: one chain reaction, every domino plays a note. Fast (seconds per video).
usage: dom2d.py OUTDIR SEED [HUE] -> OUTDIR/dom2d.mp4"""
import sys, os, math, json, random, colorsys, subprocess
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
W,H=1080,1920; FPS=30
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def resample(curve,n,s,rnd):
    # curve: dense list of (x,y); rescale so its length = n*s, then place n points evenly with tangent headings
    L=[0.0]
    for a,b in zip(curve,curve[1:]): L.append(L[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
    k=(n*s)/L[-1]; pts=[]; j=0
    for i in range(n):
        d=i*s/k
        while j<len(L)-2 and L[j+1]<d: j+=1
        a,b=curve[j],curve[j+1]; u=(d-L[j])/max(1e-9,L[j+1]-L[j]); x=a[0]+(b[0]-a[0])*u; y=a[1]+(b[1]-a[1])*u
        pts.append((x*k,y*k,math.atan2(b[1]-a[1],b[0]-a[0])))
    return pts
def path(kind,n,rnd):
    s=0.045; M=4000; c=[]
    if kind=='spiral': return spiral(n,rnd)
    for i in range(M):
        u=i/(M-1)
        if kind=='flower':
            kk=rnd.choice([3,5]) if i==0 and False else 0
    if kind=='flower':
        pet=rnd.choice([3,4,5]); th=[2*math.pi*i/M*(1 if pet%2 else 2) for i in range(M)]
        c=[(math.cos(pet*t)*math.cos(t),math.cos(pet*t)*math.sin(t)) for t in th]
    elif kind=='snake':
        rows=rnd.choice([5,6,7]); c=[]
        for i in range(M):
            u=i/(M-1)*rows; r=int(u) if u<rows else rows-1; f=u-r; x=(f if r%2==0 else 1-f)*2-1; y=(r/(rows-1))*2-1
            c.append((x,y*0.9))
        # round the corners lightly by smoothing
        c=[(sum(p[0] for p in c[max(0,i-25):i+26])/len(c[max(0,i-25):i+26]),sum(p[1] for p in c[max(0,i-25):i+26])/len(c[max(0,i-25):i+26])) for i in range(M)]
    elif kind=='heart':
        c=[(16*math.sin(t)**3,-(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))) for t in [2*math.pi*i/M for i in range(M)]]
    elif kind=='infinity':
        c=[(math.cos(t)/(1+math.sin(t)**2),math.sin(t)*math.cos(t)/(1+math.sin(t)**2)) for t in [2*math.pi*i/M for i in range(M)]]
    elif kind=='wave':
        c=[(i/(M-1)*2-1,0.45*math.sin(i/(M-1)*2*math.pi*rnd.choice([3,4])) if False else 0) for i in range(M)]
        w=rnd.choice([3,4,5]); c=[((i/(M-1))*2-1,0.5*math.sin((i/(M-1))*2*math.pi*w)) for i in range(M)]
    if rnd.random()<0.5: c=c[::-1]
    return resample(c,n,s,rnd)
def spiral(n,rnd):
    # Archimedean spiral r=b*theta with spacing s along the curve; rotating direction random
    b=0.0155; s=0.045; th=2.2; dirn=rnd.choice([-1,1]); off=rnd.uniform(0,6.28); pts=[]
    for i in range(n):
        r=b*th; pts.append((r*math.cos(dirn*th+off),r*math.sin(dirn*th+off),dirn*th+off+dirn*math.pi/2+0.0)); th+=s/ math.sqrt(r*r+b*b)
    return pts
def render(out,seed,hue=0.0):
    rnd=random.Random(seed); kind=rnd.choice(['spiral','spiral','flower','snake','heart','infinity','wave']); n=rnd.choice([140,170,200]) if kind=='spiral' else rnd.choice([70,85,100]); P=path(kind,n,rnd) if kind!='spiral' else spiral(n,rnd)
    rv=random.Random(seed*17+3); BG=rv.choice([(13,14,30),(10,26,22),(30,12,24),(8,18,36),(22,22,26),(34,20,10)]); sat=rv.choice([0.55,0.78,0.9]); span=rv.choice([0.6,1.0,1.6]); hue=(hue+rv.random())%1
    NAME={'spiral':'spiral','flower':'flower','snake':'snake path','heart':'heart','infinity':'infinity loop','wave':'wave'}[kind]; SUB=rv.choice(["One chain reaction",f"One push, one {NAME}","Will every one fall?"]); CTA=rv.choice(["FOLLOW FOR MORE - EVERY DAY A NEW ONE","FOLLOW - THE NEXT SHAPE IS WILD","SUBSCRIBE FOR THE NEXT CHAIN"]); os.makedirs(out+'/f',exist_ok=True)
    S=1.5; w,h=int(W*S),int(H*S); xs=[p[0] for p in P]; ys=[p[1] for p in P]; mx,my=(max(xs)+min(xs))/2,(max(ys)+min(ys))/2; P=[(p[0]-mx,p[1]-my,p[2]) for p in P]; bw=max(xs)-min(xs)+0.06; bh=max(ys)-min(ys)+0.06; sc=min(w*0.92/bw,(1150*S)/bh); cx,cy=w/2,h*0.50
    dt=rv.choice([0.045,0.055,0.062,0.075]); t0=0.6; dur=t0+n*dt+2.4; nf=int(dur*FPS); F=lambda z:ImageFont.truetype(FP,int(z*S))
    cols=[tuple(int(255*c) for c in colorsys.hsv_to_rgb((hue+i/n*span)%1,sat,1.0)) for i in range(n)]
    dl=0.032*sc; dw=0.020*sc; hh=0.050*sc    # domino length (along path), width, height
    for f in range(nf):
        t=f/FPS; im=Image.new('RGB',(w,h),BG); dr=ImageDraw.Draw(im); fell=0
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
        T(f"{n} dominoes",140,76); T(SUB,235,56,(200,205,225))
        T(f"Fallen: {fell}/{n}",1560,60,(255,255,255) if fell<n else (120,255,200))
        if fell>=n: T("PERFECT!",1470,80,(120,255,200))
        T(CTA,1790,34,(255,255,255))
        im=im.resize((W,H),Image.LANCZOS); im.save(f'{out}/f/{f:04d}.png')
    import wave4; from wave3 import mix_audio
    stp=rv.choice([1,2,3,5]); SC=[261.63*rv.choice([1,1.122,1.26])*0+261.63,293.66,329.63,392.0,440.0,523.25,587.33,659.25,783.99,880.0,1046.5,1174.7]; snd=[]
    for i in range(n): snd.append((t0+i*dt+0.08,wave4.marimba(SC[(i*stp)%len(SC)]*(1 if i<n//2 else 1.0),0.22,0.10)))
    snd.append((t0+n*dt+0.1,wave4.marimba(1046.5,1.0,0.3))); snd.append((t0+n*dt+0.25,wave4.marimba(1568.0,1.4,0.3)))
    mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/dom2d.mp4',shell=True,check=True)
    json.dump({'n':n,'kind':kind,'dur':dur},open(out+'/dom2d.json','w')); print('RESULT',seed,kind,'n',n,'dur',round(dur,1))
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True); render(o,int(sys.argv[2]),float(sys.argv[3]) if len(sys.argv)>3 else 0.0)
