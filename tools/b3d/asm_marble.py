import sys, os, glob, json, subprocess
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
import wave4
from wave3 import mix_audio
d=json.load(open('marble.json')); te=d['t_end']
F=[880.0,783.99,659.25,587.33,523.25,440.0,392.0,329.63]
snd=[(t,wave4.marimba(F[k-1],0.7,0.16)) for t,k in d['land']]
mix_audio(snd,te+0.2,'am.wav')
files=sorted(glob.glob('frm/*.png')); assert len(files)==d['nf'],(len(files),d['nf'])
os.makedirs('out',exist_ok=True)
subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i frm/%04d.png -i am.wav -vf scale=720:1280:flags=lanczos -t {te:.2f} -c:v libx264 -pix_fmt yuv420p -crf 17 -c:a aac -b:a 160k -shortest out/marble.mp4',shell=True,check=True)
print('OK marble',round(te,1))
