import sys, os, glob, json, subprocess
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
from PIL import Image, ImageDraw, ImageFont
import wave4
from wave3 import thock, mix_audio
d=json.load(open('rings.json')); te=d['t_end']; dur=te+1.5
SC=[261.63,293.66,329.63,392.0,440.0,523.25,587.33,659.25,783.99,880.0,1046.5,1174.7,1318.5,1568.0]
snd=[]
for n,(t,k,sp) in enumerate(d['bounces']):
    snd.append((t,wave4.marimba(SC[min(n//2,len(SC)-1)],0.35,0.2))); snd.append((t,thock(0.05,900+60*k,0.1,k+1)))
for t,k in d['esc']:
    snd.append((t,wave4.marimba(1568.0+80*k,0.5,0.22))); snd.append((t,thock(0.12,2600,0.18,k+3)))
for i,f in enumerate([261.63,329.63,392.0,523.25,659.25]): snd.append((te+0.04*i,wave4.marimba(f,1.4,0.32)))
mix_audio(snd,dur+0.2,'ag.wav')
files=sorted(glob.glob('frg/*.png')); assert len(files)==d['nf'],(len(files),d['nf'])
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def fit(dr,s,maxw=660,z=62):
    while z>28:
        F=ImageFont.truetype(FP,z)
        if dr.textlength(s,font=F)<=maxw: return F
        z-=2
    return F
os.makedirs('ovg',exist_ok=True); ts=[t for t,k in d['esc']]
for i,f in enumerate(files):
    t=i/30; im=Image.open(f).convert('RGB'); dr=ImageDraw.Draw(im)
    def txt(s,y,z=62,fill=(255,255,255)):
        F=fit(dr,s,660,z); w=dr.textlength(s,font=F); dr.text(((im.width-w)/2,y),s,font=F,fill=fill,stroke_width=6,stroke_fill=(10,10,30))
    left=7-sum(1 for x in ts if x<=t)
    if t<te:
        txt("CAN IT ESCAPE?",20,66); txt(f"RINGS LEFT: {left}",92,40,(120,255,235))
    else:
        txt("ESCAPED!",20,70,(120,255,235)); txt("FOLLOW FOR MORE",96,38)
    im.save(f'ovg/{i:04d}.png')
os.makedirs('out',exist_ok=True)
subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i ovg/%04d.png -i ag.wav -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 17 -c:a aac -b:a 160k -shortest out/rings.mp4',shell=True,check=True)
print('OK rings',round(dur,1))
