"""2D 'polygon becomes a wheel' generator: a shape rolls along the ground; every few steps it gains corners
(3 -> 4 -> 5 -> ... -> 360) until it rolls smoothly like a wheel. Original geometry/visuals, no 3D.
usage: wheel2d.py OUTDIR SEED -> OUTDIR/wheel2d.mp4 ; prints 'RESULT seed start N final'"""
import sys, os, math, random, subprocess, colorsys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
W,H=1080,1920; FPS=30
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
THEMES=[dict(n='neon',bg=((10,12,30),(34,10,52)),fill=(255,90,170),edge=(255,200,235),gnd=(70,230,235)),
        dict(n='gold',bg=((26,18,10),(10,8,22)),fill=(245,190,60),edge=(255,235,170),gnd=(255,160,60)),
        dict(n='ice',bg=((8,24,44),(10,10,34)),fill=(130,210,255),edge=(230,248,255),gnd=(150,190,255)),
        dict(n='lime',bg=((8,26,22),(8,10,26)),fill=(120,240,120),edge=(220,255,210),gnd=(255,230,80))]
SEQ=[3,4,5,6,8,12,24,48,96,360]
def render(out,seed):
    rv=random.Random(seed); th=rv.choice(THEMES); start=rv.choice([3,3,4,5]); seq=[n for n in SEQ if n>=start] if start==3 else [start]+[n for n in SEQ if n>start+1]
    seq=sorted(set(seq)); durs=[x*1.25 for x in [1.35,1.25,1.15,1.1,1.05,1.0,1.0,1.05,1.1][:len(seq)-1]]+[2.6]
    shape=dict(zip([3,4,5],['Triangle','Square','Pentagon']))[start]
    S=1.5; w,h=int(W*S),int(H*S); R=290.0; V=560.0; GY=1040.0
    os.makedirs(out+'/f',exist_ok=True)
    bg=Image.new('RGB',(w,h)); bd=ImageDraw.Draw(bg)
    for y in range(h):
        k=y/h; bd.line([0,y,w,y],fill=tuple(int(th['bg'][0][i]*(1-k)+th['bg'][1][i]*k) for i in range(3)))
    total=sum(durs); dur=total+0.4; nf=int(dur*FPS)
    F=lambda z:ImageFont.truetype(FP,int(z*S))
    # schedule: n changes at step boundary after cumulative time
    marks=[]; c=0
    for i,d in enumerate(durs): c+=d; marks.append(c)
    def n_at(t):
        for i,m in enumerate(marks):
            if t<m: return seq[i]
        return seq[-1]
    # precompute roll state: integrate distance, track steps with current n, orientation angle
    x=0.0; ang=0.0; cur_n=seq[0]; side=2*R*math.sin(math.pi/cur_n); stepx=0.0; pend=None
    steps=[]; prev_h=R*math.cos(math.pi/cur_n); hpop=0.0
    snd=[]; lastn=cur_n; flash=0.0
    for f in range(nf):
        t=f/FPS
        want=n_at(t)
        dxr=V/FPS
        if want!=cur_n: pend=want
        # advance rolling
        while dxr>1e-9:
            rem=side-stepx
            if dxr<rem: stepx+=dxr; x+=dxr; dxr=0
            else:
                x+=rem; dxr-=rem; stepx=0.0
                steps.append((t,cur_n))
                if pend:   # new corners are added when a side is flat on the ground
                    cur_n=pend; pend=None; side=2*R*math.sin(math.pi/cur_n); snd.append(('chime',t,cur_n)); flash=1.0
        ap=R*math.cos(math.pi/cur_n); phi=(stepx/side)*(2*math.pi/cur_n)
        # center relative to front pivot at (x_front,GY): start c0=(-side/2,-ap) in screen coords (y down)
        px=side-stepx; cx0=-side/2; cy0=-ap
        ca,sa=math.cos(phi),math.sin(phi)   # clockwise rotation in screen coords (y down): positive angle
        rx=cx0*ca-cy0*sa; ry=cx0*sa+cy0*ca
        pivx=0.0  # pivot drawn relative to the contact point
        cxs=rx; cys=ry
        # screen coords: ground contact pivot sits at xp = 540 + (side - stepx) - side/2 - ... keep shape centred on average
        xp=540+side/2-(stepx-0)  # pivot screen x so that shape stays roughly centred
        cxs+=xp; cys+=GY
        # polygon vertices
        base=-math.pi/2+math.pi/cur_n   # a side is flat at the bottom
        rot=phi
        pts=[(cxs+R*math.cos(base+2*math.pi*i/cur_n+rot),cys+R*math.sin(base+2*math.pi*i/cur_n+rot)) for i in range(cur_n)]
        im=bg.copy(); dr=ImageDraw.Draw(im)
        def T(s,y,z,fill=(255,255,255)):
            ft=F(z); wd=dr.textlength(s,font=ft); dr.text(((w-wd)/2,y*S),s,font=ft,fill=fill)
        # ground + scrolling ticks
        dr.rectangle([0,GY*S,w,h],fill=tuple(int(c*0.16) for c in th['gnd']))
        dr.line([0,GY*S,w,GY*S],fill=th['gnd'],width=int(8*S))
        off=x%140
        for k in range(-1,10): xx=k*140-off+ (540%140); dr.line([xx*S,(GY+14)*S,(xx-40)*S,(GY+80)*S],fill=tuple(int(c*0.6) for c in th['gnd']),width=int(5*S))
        # shadow + shape
        dr.ellipse([(cxs-R*0.8)*S,(GY+6)*S,(cxs+R*0.8)*S,(GY+30)*S],fill=(0,0,0))
        gl=tuple(int(v*0.30) for v in th['fill'])
        if cur_n>=60:
            dr.ellipse([(cxs-R-10)*S,(cys-R-10)*S,(cxs+R+10)*S,(cys+R+10)*S],fill=gl)
        dr.polygon([(a*S,b*S) for a,b in pts],fill=th['fill'])
        dr.line([(a*S,b*S) for a,b in pts]+[(pts[0][0]*S,pts[0][1]*S)],fill=th['edge'],width=int(7*S),joint='curve')
        for a,b in (pts if cur_n<=24 else []): dr.ellipse([(a-7)*S,(b-7)*S,(a+7)*S,(b+7)*S],fill=(255,255,255))
        # face-dot at centre to show rotation
        dr.ellipse([(cxs-12)*S,(cys-12)*S,(cxs+12)*S,(cys+12)*S],fill=th['edge'])
        dr.line([cxs*S,cys*S,pts[0][0]*S,pts[0][1]*S],fill=th['edge'],width=int(4*S))
        # HUD (all above y=1450)
        T(f"This {shape} Becomes A Wheel",150,54)
        T("How many corners until it rolls?",232,38,(200,205,225))
        flash=max(0.0,flash-0.07); big=84+int(26*flash)
        label=str(cur_n) if cur_n<360 else "360"
        T(f"{label}",1170,big,tuple(min(255,int(v+(255-v)*flash)) for v in th['fill']))
        T("CORNERS",1285,40,(200,205,225))
        if cur_n>=360: T("IT'S A WHEEL!",1360,64,th['edge'])
        else: T("SUBSCRIBE - NEW ONE EVERY DAY",1380,34,(255,255,255))
        im=im.resize((W,H),Image.LANCZOS); import fx; im=fx.post(im); im.save(f'{out}/f/{f:04d}.png')
    import wave4; from wave3 import mix_audio
    SC=[196.0,220.0,246.9,261.6,293.7,329.6,392.0,440.0,493.9,523.3,587.3,659.3,784.0,880.0]
    ev=[]; last=-1
    for (tt,n) in steps:
        gap=2*R*math.sin(math.pi/n)/V
        if gap>=0.06: ev.append((tt,0.30+0.35*min(1,n/12.0),n))
        elif tt-last>=0.07: ev.append((tt,0.12,n)); last=tt
    for (tt,vol,n) in ev:
        k=min(len(SC)-1,int(math.log2(max(n,3)/3)*1.7)); snd.append((tt,wave4.marimba(SC[k]*0.5,0.25,vol)))
    for e in snd:
        if e[0]=='chime':
            k=min(len(SC)-3,int(math.log2(max(e[2],3)/3)*1.5))
            snd.append((e[1],wave4.marimba(SC[k+2],0.7,0.4))); snd.append((e[1]+0.1,wave4.marimba(SC[k+2]*1.5,0.7,0.3)))
    snd=[s for s in snd if s[0]!='chime']
    mix_audio(snd,dur+0.2,out+'/a.wav')
    subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i {out}/f/%04d.png -i {out}/a.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 160k -shortest {out}/wheel2d.mp4',shell=True,check=True)
    print('SHAPE',shape); print('RESULT',seed,'start',start,'final',360)
if __name__=='__main__': render(sys.argv[1],int(sys.argv[2]))
