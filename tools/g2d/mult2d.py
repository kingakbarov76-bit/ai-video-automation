"""2D 'every bounce doubles the balls' generator with a huge exponential counter. usage: mult2d.py OUTDIR SEED -> OUTDIR/mult2d.mp4
prints 'RESULT seed bounces N'. Original: lead ball hits the wall -> every ball splits in two; counter = true 2^N, drawn balls are capped."""
import sys, os, math, random, subprocess, colorsys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
W,H=1080,1920; FPS=30
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
BGS=[((8,10,28),(30,8,48)),((6,22,20),(8,10,28)),((26,10,18),(8,8,26)),((10,14,10),(8,10,30))]
def render(out,seed):
    rv=random.Random(seed); bgc=rv.choice(BGS); hue0=rv.random(); N=rv.choice([18,20,22,24]); cap=rv.choice([500,700,900])
    CX,CY,R=540.0,740.0,430.0; rad=7 if cap>=700 else 9; spd=rv.choice([1900.0,2200.0,2500.0]); DT=1/240
    S=1.0; os.makedirs(out+'/f',exist_ok=True)
    rng=np.random.RandomState(seed%100000)
    a=rng.uniform(0,6.28); P=np.array([[CX+rng.uniform(-90,90),CY+rng.uniform(-90,90)]]); V=np.array([[spd*math.cos(a),spd*math.sin(a)]]); G=np.array([0.0]); 
    count=1; bounces=0; ev=[]; t=0.0; frames_pos=[]; done=None; popcount=[]
    nf_target=int((N*0.45+3.0)*FPS)
    steps_per=int(round(1/(FPS*DT)))
    frame_data=[]; counts=[]; cur=[]
    for f in range(nf_target+60):
        for _ in range(steps_per):
            P+=V*DT; t+=DT
            d=P-[CX,CY]; dist=np.hypot(d[:,0],d[:,1]); out_=dist+rad>R
            if out_.any():
                nx=d[out_]/dist[out_][:,None]; vn=(V[out_]*nx).sum(1); V[out_]-=2*vn[:,None]*nx; P[out_]=[CX,CY]+nx*(R-rad-0.5)
                if out_[0] and bounces<N:
                    bounces+=1; count*=2; ev.append((t,bounces))
                    # split: every ball spawns a clone with a slightly rotated velocity
                    ang=rng.uniform(0.25,0.6,len(P))*rng.choice([-1,1],len(P)); c,s=np.cos(ang),np.sin(ang)
                    V2=np.stack([V[:,0]*c-V[:,1]*s,V[:,0]*s+V[:,1]*c],1); P=np.vstack([P,P.copy()]); V=np.vstack([V,V2]); G=np.concatenate([G,G+1])
                    if len(P)>cap:   # keep the lead ball + a random subset
                        keep=np.concatenate([[0],rng.choice(np.arange(1,len(P)),cap-1,replace=False)]); P,V,G=P[keep],V[keep],G[keep]
        frame_data.append((P.copy(),G.copy(),count,bounces))
        if bounces>=N and done is None: done=f
        if done is not None and f>=done+int(1.1*FPS): break
    bg=Image.new('RGB',(W,H)); bd=ImageDraw.Draw(bg)
    for y in range(H):
        k=y/H; bd.line([0,y,W,y],fill=tuple(int(bgc[0][i]*(1-k)+bgc[1][i]*k) for i in range(3)))
    F=lambda z:ImageFont.truetype(FP,int(z))
    for f,(Pf,Gf,cnt,bn) in enumerate(frame_data):
        im=bg.copy(); dr=ImageDraw.Draw(im)
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((W-wd)/2,y),s,font=ft,fill=fill)
        dr.ellipse([CX-R-6,CY-R-6,CX+R+6,CY+R+6],outline=(255,255,255),width=5)
        dr.ellipse([CX-R,CY-R,CX+R,CY+R],fill=(0,0,0) if False else None)
        for i in range(len(Pf)-1,-1,-1):
            h=(hue0+Gf[i]*0.037)%1; col=tuple(int(255*c) for c in colorsys.hsv_to_rgb(h,0.75,1.0)); x,y=Pf[i]
            r_=rad if i else rad+4
            dr.ellipse([x-r_,y-r_,x+r_,y+r_],fill=col if i else (255,255,255))
        T("Every Bounce = ×2",150,66); T("How many balls can it make?",245,38,(200,205,225))
        s=f"{cnt:,}"; z=96 if len(s)<=9 else (78 if len(s)<=13 else 62)
        T(s,1230,z,tuple(int(255*c) for c in colorsys.hsv_to_rgb((hue0+bn*0.037)%1,0.6,1.0)))
        T(f"BOUNCE {bn}",1350,40,(200,205,225)); T("SUBSCRIBE - NEW ONE EVERY DAY",1425,32,(255,255,255))
        import fx; im=fx.post(im)
        im.save(f'{out}/f/{f:04d}.png')
    import wave4; from wave3 import mix_audio
    SC=[196.0,220.0,246.9,261.6,293.7,329.6,392.0,440.0,493.9,523.3,587.3,659.3,784.0,880.0,987.8,1046.5]; snd=[]
    for (tt,b) in ev:
        k=int(b*0.5)%len(SC); snd.append((tt,wave4.marimba(SC[k],0.6,0.4))); snd.append((tt+0.07,wave4.marimba(SC[min(len(SC)-1,k+2)]*1.0,0.5,0.25)))
    dur=len(frame_data)/FPS; mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/mult2d.mp4',shell=True,check=True)
    print('RESULT',seed,'bounces',bounces,'count',count)
if __name__=='__main__': render(sys.argv[1],int(sys.argv[2]))
