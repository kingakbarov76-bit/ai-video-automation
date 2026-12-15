import sys, os, glob, json, subprocess
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tbl'))
import wave4
from wave3 import thock, mix_audio
d=json.load(open('hole.json')); te=d['t_end']; dur=te
snd=[]
for i,(t,a) in enumerate(zip(d['land'],d['w'])):
    f=70+380/(0.4+a)
    snd.append((t,thock(0.22,max(110,min(320,f)),0.9,i+1)))
for i,f in enumerate([261.63,329.63,392.0,523.25]): snd.append((d['land'][-1]+0.05*i,wave4.marimba(f,1.3,0.3)))
mix_audio(snd,dur+0.2,'ah.wav')
files=sorted(glob.glob('frh/*.png')); assert len(files)==d['nf'],(len(files),d['nf'])
os.makedirs('out',exist_ok=True)
subprocess.run(f'ffmpeg -y -loglevel error -framerate 30 -i frh/%04d.png -i ah.wav -vf scale=720:1280:flags=lanczos -t {dur:.2f} -c:v libx264 -pix_fmt yuv420p -crf 17 -c:a aac -b:a 160k -shortest out/hole.mp4',shell=True,check=True)
print('OK hole',round(dur,1))
