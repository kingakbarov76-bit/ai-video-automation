import sys, os, glob, json, subprocess
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
from PIL import Image, ImageDraw, ImageFont
import wave4
from wave3 import thock, mix_audio
falls=[t for t in json.load(open('falls.json'))]
P=[261.63,293.66,329.63,392.0,440.0]
snd=[]
for k,t in enumerate(falls):
    if t is None: continue
    f=P[k%5]*(2**((k//5)%3)); tm=max(0,t-0.07)
    snd.append((tm,wave4.marimba(f,0.6,0.35))); snd.append((tm,thock(0.08,900+8*k,0.18,k+1)))
mix_audio(snd,12.0,'a.wav')
files=sorted(glob.glob('fr/*.png')); assert len(files)==360,len(files)
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def fit(d,s,maxw=660):
    z=int(62*maxw/660)
    while z>20:
        F=ImageFont.truetype(FP,z)
        if d.textlength(s,font=F)<=maxw: return F
        z-=2
    return F
os.makedirs('ov',exist_ok=True)
for i,f in enumerate(files):
    im=Image.open(f).convert('RGB'); d=ImageDraw.Draw(im)
    K=im.width/720
    for s,y in (("PERFECT CHAIN REACTION",70*K),("WATCH TILL THE LAST ONE",140*K)):
        F=fit(d,s,int(660*K)); w=d.textlength(s,font=F); d.text(((im.width-w)/2,y),s,font=F,fill=(255,255,255),stroke_width=max(3,int(6*K)),stroke_fill=(10,15,50))
    im.save(f'ov/{i:04d}.png')
os.makedirs('out',exist_ok=True)
subprocess.run('ffmpeg -y -loglevel error -framerate 30 -i ov/%04d.png -i a.wav -t 12 -filter_complex "[0:v]setpts=PTS/1.4,scale=720:1280:flags=lanczos[v];[1:a]atempo=1.4[a]" -map "[v]" -map "[a]" -c:v libx264 -pix_fmt yuv420p -crf 17 -c:a aac -b:a 160k -shortest out/dominoes.mp4',shell=True,check=True)
