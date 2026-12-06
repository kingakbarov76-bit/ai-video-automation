import sys, os, glob, json, subprocess
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
from PIL import Image, ImageDraw, ImageFont
import wave4
from wave3 import thock, mix_audio
d=json.load(open('race.json')); ev=d['ev']; fin=d['fin']
win=0 if fin[0]<fin[1] else 1; NAMES=os.environ.get('NAMES','RED,BLUE').split(','); WN=NAMES[win]; fw=min(fin)/30.0
P=[[523.25,659.25,783.99,1046.5],[392.0,493.88,587.33,783.99]]
snd=[]; cn=[0,0]
for t,k,x in ev:
    snd.append((t,wave4.marimba(P[k][cn[k]%4],0.4,0.22))); snd.append((t,thock(0.06,1100+200*k,0.12,k+2))); cn[k]+=1
for i,f in enumerate([523.25,659.25,783.99,1046.5]): snd.append((fw+0.05*i,wave4.marimba(f,1.2,0.3)))
mix_audio(snd,11.0,'ar.wav')
files=sorted(glob.glob('frr/*.png')); assert len(files)==330,len(files)
FP=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins-Bold.ttf')
def fit(dr,s,maxw=660,z=62):
    while z>28:
        F=ImageFont.truetype(FP,z)
        if dr.textlength(s,font=F)<=maxw: return F
        z-=2
    return F
os.makedirs('ovr',exist_ok=True); ff=int(fw*30)
for i,f in enumerate(files):
    im=Image.open(f).convert('RGB'); dr=ImageDraw.Draw(im)
    def txt(s,y,z=62,fill=(255,255,255)):
        F=fit(dr,s,660,z); w=dr.textlength(s,font=F); dr.text(((im.width-w)/2,y),s,font=F,fill=fill,stroke_width=6,stroke_fill=(10,15,50))
    if i<ff+6:
        txt(f"{NAMES[0]} OR {NAMES[1]}?",8,60); txt("PICK ONE BEFORE THE END",72,34)
    else:
        txt(f"{WN} WINS!",8,64,(255,255,255)); txt("FOLLOW FOR MORE",76,38)
    im.save(f'ovr/{i:04d}.png')
os.makedirs('out',exist_ok=True)
subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i ovr/%04d.png -i ar.wav -t {min(11.0,max(fin)/30.0+1.7):.2f} -c:v libx264 -pix_fmt yuv420p -crf 17 -c:a aac -b:a 160k -shortest out/race3d.mp4',shell=True,check=True)
print('WIN',WN)
