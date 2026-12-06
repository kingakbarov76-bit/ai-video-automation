import sys, os, glob, json, subprocess
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
from PIL import Image, ImageDraw, ImageFont
import wave4
from wave3 import thock, mix_audio
ev=json.load(open('pev.json')); P=[392.0,440.0,523.25,587.33,659.25,783.99,880.0]
snd=[]; cnt={}
for t,x in ev:
    sec=int(t*10)
    if cnt.get(sec,0)>=3: continue
    cnt[sec]=cnt.get(sec,0)+1
    k=max(0,min(6,int((x+3.5)/1.0))); f=P[k]
    snd.append((t,wave4.marimba(f,0.35,0.10)))
    snd.append((t,thock(0.05,1400+60*k,0.08,k+2)))
mix_audio(snd,12.0,'ap.wav')
files=sorted(glob.glob('frp/*.png')); assert len(files)==360,len(files)
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def fit(d,s,maxw=660):
    z=54
    while z>30:
        F=ImageFont.truetype(FP,z)
        if d.textlength(s,font=F)<=maxw: return F
        z-=2
    return F
os.makedirs('ovp',exist_ok=True)
for i,f in enumerate(files):
    im=Image.open(f).convert('RGB'); d=ImageDraw.Draw(im)
    for s,y in (("WHICH BIN WINS?",12),):
        F=fit(d,s); w=d.textlength(s,font=F); d.text(((im.width-w)/2,y),s,font=F,fill=(255,255,255),stroke_width=6,stroke_fill=(10,15,50))
    im.save(f'ovp/{i:04d}.png')
os.makedirs('out',exist_ok=True)
subprocess.run('ffmpeg -y -loglevel error -framerate 30 -i ovp/%04d.png -i ap.wav -t 12 -c:v libx264 -pix_fmt yuv420p -crf 17 -c:a aac -b:a 160k -shortest out/plinko.mp4',shell=True,check=True)
