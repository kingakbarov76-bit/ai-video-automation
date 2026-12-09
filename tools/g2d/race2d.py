"""2D 'Red or Blue? Which ball reaches the bottom first?' generator (fast, seconds per video).
Two balls drop onto the same zig-zag of ramps with a few bumpers; ball-ball collisions make the order unpredictable.
usage: race2d.py OUTDIR SEED [HUE] -> OUTDIR/race2d.mp4"""
import sys, os, math, json, random, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
W,H=1080,1920; FPS=30; DT=1/1200; STRIDE=40; R=0.034
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
RED=(255,70,90); BLUE=(70,140,255)

def build(rnd):
    NR=rnd.choice([4,5,6]); gap=rnd.uniform(0.19,0.24); sp=0.30; segs=[]; pegs=[]; yb=0.50; drop=0.1
    for i in range(NR):
        y=0.50-i*sp; drop=rnd.uniform(0.07,0.13)
        if i%2==0: segs.append((-0.5,y,0.5-gap,y-drop)); gx=0.5-gap/2
        else: segs.append((0.5,y,-0.5+gap,y-drop)); gx=-0.5+gap/2
        if i<NR-1: pegs.append((gx+rnd.uniform(-0.025,0.025),(y-drop+y-sp)/2,0.015))   # mid-air bumper below the gap
    yl=0.50-(NR-1)*sp-drop; yfin=yl-0.16
    return segs,pegs,yfin

def sim(seed,G=2.6):
    rnd=random.Random(seed); segs,pegs,yfin=build(rnd)
    s0=rnd.uniform(-0.02,0.02)
    P=[[-0.30+s0,0.60],[-0.20-s0,0.62]]; V=[[rnd.uniform(0.0,0.1),0.0],[rnd.uniform(-0.05,0.05),0.0]]
    if rnd.random()<0.5: P[0],P[1]=P[1],P[0]   # which colour starts on the left is random
    t=0.0; fin=[None,None]; frames=[]; ev=[]; lastev=[-1,-1]; step=0; walls=[-0.5+R,0.5-R]
    while t<18 and (fin[0] is None or fin[1] is None):
        for b in (0,1):
            if fin[b] is not None: continue
            V[b][1]-=G*DT; V[b][0]*=1-0.05*DT; V[b][1]*=1-0.05*DT
            P[b][0]+=V[b][0]*DT; P[b][1]+=V[b][1]*DT
            if P[b][0]<walls[0]: P[b][0]=walls[0]; V[b][0]=abs(V[b][0])*0.4
            if P[b][0]>walls[1]: P[b][0]=walls[1]; V[b][0]=-abs(V[b][0])*0.4
            for (x1,y1,x2,y2) in segs:
                dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy; u=max(0,min(1,((P[b][0]-x1)*dx+(P[b][1]-y1)*dy)/L2)); qx,qy=x1+u*dx,y1+u*dy
                ex,ey=P[b][0]-qx,P[b][1]-qy; d=math.hypot(ex,ey)
                if d<R and d>1e-9:
                    nx,ny=ex/d,ey/d; P[b][0]=qx+nx*R; P[b][1]=qy+ny*R; vn=V[b][0]*nx+V[b][1]*ny
                    if vn<0:
                        V[b][0]-=(1+0.3)*vn*nx; V[b][1]-=(1+0.3)*vn*ny
                        if -vn>0.25 and t-lastev[b]>0.07: ev.append((t,b,min(1.0,-vn/1.5))); lastev[b]=t
            for (cx,cy,cr) in pegs:
                ex,ey=P[b][0]-cx,P[b][1]-cy; d=math.hypot(ex,ey)
                if d<R+cr and d>1e-9:
                    nx,ny=ex/d,ey/d; P[b][0]=cx+nx*(R+cr); P[b][1]=cy+ny*(R+cr); vn=V[b][0]*nx+V[b][1]*ny
                    if vn<0:
                        V[b][0]-=(1+0.55)*vn*nx; V[b][1]-=(1+0.55)*vn*ny
                        if -vn>0.25 and t-lastev[b]>0.07: ev.append((t,b,min(1.0,-vn/1.5))); lastev[b]=t
            if P[b][1]<yfin: fin[b]=t
        if fin[0] is None and fin[1] is None or True:
            ex,ey=P[1][0]-P[0][0],P[1][1]-P[0][1]; d=math.hypot(ex,ey)
            if d<2*R and d>1e-9 and fin[0] is None and fin[1] is None:
                nx,ny=ex/d,ey/d; ov=(2*R-d)/2; P[0][0]-=nx*ov; P[0][1]-=ny*ov; P[1][0]+=nx*ov; P[1][1]+=ny*ov
                rv=(V[1][0]-V[0][0])*nx+(V[1][1]-V[0][1])*ny
                if rv<0:
                    j=-(1+0.85)*rv/2; V[0][0]-=j*nx; V[0][1]-=j*ny; V[1][0]+=j*nx; V[1][1]+=j*ny
        step+=1
        if step%STRIDE==0: frames.append((P[0][0],P[0][1],P[1][0],P[1][1]))
        t+=DT
    return dict(segs=segs,pegs=pegs,yfin=yfin,fin=fin,frames=frames,ev=ev,total=t)

def pick(seed0):
    for sd in range(seed0,seed0+600):
        d=sim(sd)
        if None in d['fin']: continue
        win=min(d['fin']); lose=max(d['fin']); margin=lose-win
        if not (8.5<=win<=12.5 and 0.25<=margin<=1.6): continue
        fr=d['frames']; lead=[0 if f[1]<f[3] else 1 for f in fr[30:int(win*FPS)]]   # 0 = red lower = leading
        ch=sum(1 for a,b in zip(lead,lead[1:]) if a!=b)
        if ch>=1: return sd,d
    return None,None

def render(out,seed,hue=0.0):
    sd,d=pick(seed)
    if not d: print('RESULT noseed'); return
    os.makedirs(out+'/f',exist_ok=True); S=1.5; w,h=int(W*S),int(H*S)
    ymax,ymin=0.66,d['yfin']-0.04; sc=min(w*0.90,(1250*S)/(ymax-ymin)); cx=w/2; ytop=470*S
    X=lambda x:cx+x*sc; Y=lambda y:ytop+(ymax-y)*sc
    F=lambda z:ImageFont.truetype(FP,int(z*S)); fin=d['fin']; winner=0 if fin[0]<fin[1] else 1; tw=min(fin); fr=d['frames']
    dur=tw+2.6; nf=int(dur*FPS); rv=random.Random(sd*13+5); PAIRS=[((255,70,90),(70,140,255),'RED','BLUE'),((90,230,120),(255,150,50),'GREEN','ORANGE'),((255,215,60),(180,90,255),'YELLOW','PURPLE'),((255,110,190),(70,225,235),'PINK','CYAN')]
    C1,C2,N1,N2=rv.choice(PAIRS); THEME=rv.choice([((8,10,26),(40,60,160),(120,170,255),(80,60,150)),((6,22,18),(20,120,100),(80,255,200),(30,110,90)),((24,8,20),(150,40,110),(255,110,200),(110,30,80)),((12,12,16),(90,90,120),(235,235,255),(70,70,90))])
    cols=(C1,C2); names=(N1,N2); trails=([],[]); BG,RC,RL,PG=THEME
    bg=Image.new('RGB',(w,h),BG); bd=ImageDraw.Draw(bg)
    for (x1,y1,x2,y2) in d['segs']:
        bd.line([X(x1),Y(y1),X(x2),Y(y2)],fill=RC,width=int(30*S)); bd.line([X(x1),Y(y1),X(x2),Y(y2)],fill=RL,width=int(10*S))
    for (px,py,pr) in d['pegs']:
        bd.ellipse([X(px)-pr*sc*1.9,Y(py)-pr*sc*1.9,X(px)+pr*sc*1.9,Y(py)+pr*sc*1.9],fill=PG); bd.ellipse([X(px)-pr*sc,Y(py)-pr*sc,X(px)+pr*sc,Y(py)+pr*sc],fill=(255,210,90))
    for k in (-1,1): bd.line([X(0.5*k+0.0),Y(0.66),X(0.5*k),Y(d['yfin'])],fill=(30,36,80),width=int(8*S))
    yl=Y(d['yfin']);
    hw=(X(0.5)-X(-0.5))*0.5
    for g_,col in ((1.18,(255,255,255)),(1.0,(0,0,0))):
        bd.ellipse([cx-hw*g_,yl-70*S*g_,cx+hw*g_,yl+70*S*g_],fill=col)
    bd.ellipse([cx-hw*0.7,yl-38*S,cx+hw*0.7,yl+38*S],fill=(18,18,30))
    for f in range(nf):
        t=f/FPS; im=bg.copy(); dr=ImageDraw.Draw(im); k=min(int(t*FPS),len(fr)-1); q=fr[k]
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((w-wd)/2,y*S),s,font=ft,fill=fill)
        for b in (0,1):
            bx,by=q[2*b],q[2*b+1]; done=t>=fin[b]; r=R*sc
            trails[b].append((X(bx),Y(by))); tr=trails[b][-26:]
            for j in range(1,len(tr)):
                a=j/len(tr); c=tuple(int(x*a*0.75) for x in cols[b]); dr.line([tr[j-1],tr[j]],fill=c,width=max(2,int(r*1.1*a)))
            for g_,al in ((2.3,0.12),(1.6,0.26)):
                gc=tuple(int(x*al) for x in cols[b]); dr.ellipse([X(bx)-r*g_,Y(by)-r*g_,X(bx)+r*g_,Y(by)+r*g_],fill=gc)
            dr.ellipse([X(bx)-r,Y(by)-r,X(bx)+r,Y(by)+r],fill=cols[b]); dr.ellipse([X(bx)-r*0.45,Y(by)-r*0.55,X(bx)-r*0.05,Y(by)-r*0.15],fill=(255,255,255))
        ft=F(76); a_=N1; o=" or "; b_=N2+"?"; tot=dr.textlength(a_+o+b_,font=ft); x0=(w-tot)/2
        dr.text((x0,150*S),a_,font=ft,fill=C1); dr.text((x0+dr.textlength(a_,font=ft),150*S),o,font=ft,fill=(255,255,255)); dr.text((x0+dr.textlength(a_+o,font=ft),150*S),b_,font=ft,fill=C2)
        T("Which ball reaches the hole first?",260,40,(200,205,225))
        if t>=tw-0.05: T(f"{names[winner]} WINS!",345,84,cols[winner])
        else:
            ld=0 if q[1]<q[3] else 1; T(f"Leading: {names[ld]}",345,54,cols[ld])
        if t>=tw-0.05: T(f"{names[winner]} WON? SUBSCRIBE FOR THE NEXT RACE",1760,34,cols[winner])
        else: T("COMMENT YOUR PICK  -  FOLLOW FOR THE NEXT RACE",1760,34,(255,255,255))
        im=im.resize((W,H),Image.LANCZOS); im.save(f'{out}/f/{f:04d}.png')
    import wave4; from wave3 import mix_audio
    SC=([196.0,220.0,246.9,261.6,293.7,329.6,392.0,440.0],[392.0,440.0,493.9,523.3,587.3,659.3,784.0,880.0]); snd=[]; cnt=[0,0]
    for (te,b,vol) in d['ev']:
        if te<dur-0.3: snd.append((te,wave4.marimba(SC[b][cnt[b]%8],0.28,0.12+0.14*vol))); cnt[b]+=1
    snd.append((tw,wave4.marimba(1046.5,0.8,0.3))); snd.append((tw+0.1,wave4.marimba(1318.5,0.8,0.28))); snd.append((tw+0.2,wave4.marimba(1568.0,1.2,0.28)))
    mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/race2d.mp4',shell=True,check=True)
    json.dump({'seed':sd,'winner':names[winner],'win_t':tw,'margin':abs(fin[0]-fin[1]),'dur':dur},open(out+'/race2d.json','w'))
    print('PAIR',N1.title(),N2.title()); print('RESULT',sd,names[winner],'t',round(tw,1),'margin',round(abs(fin[0]-fin[1]),2),'dur',round(dur,1))
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True); render(o,int(sys.argv[2]),float(sys.argv[3]) if len(sys.argv)>3 else 0.0)
