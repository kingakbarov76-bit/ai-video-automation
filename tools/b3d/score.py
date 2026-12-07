"""Heuristic retention score 0-100 (NOT a views prediction). usage: score.py video.mp4 [kind] [title]
Priors come from the owner's Studio data (stayed-to-watch): choice/outcome formats ~71-79%, loops/ambient 40-55%.
Features follow the reference samples: instant motion, saturated colour, hook question in title, 7-15 s, audible sound."""
import sys, subprocess, re, json, os
import numpy as np
from PIL import Image
PRIOR={'dom2d':74,'race2d':72,'race':80,'rings':78,'grow':75,'choice':80,'dom':80,'plinko':52,'loop':45}  # 48h Studio: domino stayed 60%/+7 subs, red-blue 64%, plinko 52%, cube 41%
def probe(p):
    o=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',p]))
    return float(o['format']['duration'])
def frames(p,n=24):
    d='/tmp/sc_f'; os.makedirs(d,exist_ok=True)
    for f in os.listdir(d): os.remove(f'{d}/{f}')
    subprocess.run(['ffmpeg','-loglevel','error','-i',p,'-vf',f'fps={n}/{probe(p):.3f},scale=180:320',f'{d}/%03d.png'],check=True)
    return [np.asarray(Image.open(f'{d}/{f}').convert('RGB'),dtype=float) for f in sorted(os.listdir(d))]
def prior(kind):
    pr=PRIOR.get(kind,50)
    try:   # measured avg view % per format, written by the server (state.json 'fmt_stats')
        fs=json.load(open(os.environ.get('STATE_JSON','ml/inbox/state.json'))).get('fmt_stats',{}).get(kind)
        if fs and fs['n']>=2: pr=0.5*pr+0.5*min(100,fs['avg_pct']*1.0)
    except Exception: pass
    return pr
def score(p,kind='loop',title=''):
    parts={}; dur=probe(p); F=frames(p)
    parts['format_prior']=prior(kind)*0.45                       # up to 36
    parts['duration']=15 if 7<=dur<=15 else (9 if dur<=22 else 3)         # up to 15
    d=[np.abs(F[i+1]-F[i]).mean(axis=2) for i in range(len(F)-1)]
    mv=[(x.mean()>1.0 or (x>20).mean()>0.002) for x in d]
    parts['motion_density']=15*sum(mv)/len(mv)                            # up to 15
    parts['instant_start']=10 if (mv[0] or mv[1]) else 0                  # up to 10
    sat=np.mean([ (f.max(axis=2)-f.min(axis=2)).mean() for f in F])
    parts['colour']=min(10,sat/6)                                         # up to 10
    o=subprocess.run(['ffmpeg','-i',p,'-af','volumedetect','-f','null','-'],capture_output=True,text=True).stderr
    m=re.search(r'mean_volume: (-?[\d.]+) dB',o); vol=float(m.group(1)) if m else -90
    parts['audio']=7 if -30<=vol<=-12 else (4 if vol>-40 else 0)           # up to 7
    parts['hook_title']=7 if ('?' in title or re.search(r'\b(which|can|win|vs|or)\b',title.lower())) else 2  # up to 7
    return round(sum(parts.values())),{k:round(v,1) for k,v in parts.items()}
if __name__=='__main__':
    s,pt=score(sys.argv[1],*(sys.argv[2:4])); print('SCORE',s,pt); sys.exit(0 if s>=60 else 1)
