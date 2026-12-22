import sys, os, glob, json, subprocess
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
from PIL import Image, ImageDraw, ImageFont
import wave4
from wave3 import thock, mix_audio
D=os.environ.get('OUTD','/tmp/plk'); os.chdir(D)
NM=os.environ.get('NM','56'); HOOK=os.environ.get('HOOK','WHERE WILL THEY LAND?')
ev=json.load(open('events.json')); P=[392.0,440.0,523.25,587.33,659.25,783.99,880.0,987.77]
snd=[]; cnt={}
for t,x,v in ev:
    t-=int(os.environ.get('TRIM','24'))/30.0
    if t<0: continue
    b=int(t*12)
    if cnt.get(b,0)>=2: continue
    cnt[b]=cnt.get(b,0)+1
    k=max(0,min(7,int((x+3.6)/0.9)))
    snd.append((t,wave4.marimba(P[k],0.3,0.07+0.08*v)))
mix_audio(snd,(len(glob.glob('fr/*.png'))-int(os.environ.get('TRIM','24')))/30.0,'ap.wav')
TRIM=int(os.environ.get('TRIM','24')); files=sorted(glob.glob('fr/*.png'))[TRIM:]; NF=len(files); assert NF>=380,NF
FP=os.path.join('/tmp/repo/tools/b3d','Poppins-Bold.ttf')
def fit(d,s,maxw):
    z=int(maxw/9)
    while z>20:
        F=ImageFont.truetype(FP,z)
        if d.textlength(s,font=F)<=maxw: return F
        z-=2
    return F
os.makedirs('ovp',exist_ok=True)
for i,f in enumerate(files):
    im=Image.open(f).convert('RGB'); d=ImageDraw.Draw(im); K=im.width/720
    for s,y in ((HOOK,60*K),(NM+" MARBLES",125*K)):
        F=fit(d,s,int(640*K)); w=d.textlength(s,font=F); d.text(((im.width-w)/2,y),s,font=F,fill=(255,255,255),stroke_width=max(3,int(6*K)),stroke_fill=(20,10,60))
    im.save(f'ovp/{i:04d}.png')
os.makedirs('out',exist_ok=True)
subprocess.run('ffmpeg -y -loglevel error -framerate 30 -i ovp/%04d.png -i ap.wav -filter_complex "[0:v]setpts=PTS/1.4,scale=720:1280:flags=lanczos[v];[1:a]atempo=1.4[a]" -map "[v]" -map "[a]" -c:v libx264 -pix_fmt yuv420p -crf 17 -c:a aac -b:a 160k -shortest out/plinko.mp4',shell=True,check=True)
