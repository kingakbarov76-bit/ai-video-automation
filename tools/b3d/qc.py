"""Automatic quality gate for generated Shorts. Usage: python qc.py video.mp4 -> exit 0 pass / 1 fail, prints reasons."""
import subprocess, sys, json, os, numpy as np
from PIL import Image
def probe(p):
    j=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',p]))
    v=[s for s in j['streams'] if s['codec_type']=='video']; a=[s for s in j['streams'] if s['codec_type']=='audio']
    return v[0] if v else None, a[0] if a else None, float(j['format']['duration'])
def frames(p,n=14):
    os.makedirs('/tmp/qc_f',exist_ok=True)
    for f in os.listdir('/tmp/qc_f'): os.remove('/tmp/qc_f/'+f)
    subprocess.run(['ffmpeg','-loglevel','error','-i',p,'-vf',f'fps={n}/{probe(p)[2]:.3f},scale=180:320','/tmp/qc_f/%03d.png'],check=True)
    return [np.asarray(Image.open('/tmp/qc_f/'+f).convert('L'),dtype=float) for f in sorted(os.listdir('/tmp/qc_f'))]
def run(p):
    bad=[]; v,a,dur=probe(p)
    if not v: return ['no video stream']
    if (int(v['width']),int(v['height'])) not in ((720,1280),(1080,1920)): bad.append(f"resolution {v['width']}x{v['height']}")
    if not 5.5<=dur<=20: bad.append(f'duration {dur:.1f}s outside 5.5-20s')
    if not a: bad.append('no audio')
    else:
        o=subprocess.run(['ffmpeg','-i',p,'-af','volumedetect','-f','null','-'],capture_output=True,text=True).stderr
        import re; m=re.search(r'mean_volume: (-?[\d.]+) dB',o)
        if not m or float(m.group(1))<-45: bad.append('audio silent/too quiet')
    F=frames(p)
    if len(F)<8: bad.append('too few frames')
    else:
        if min(f.std() for f in F)<6: bad.append('blank/flat frame found')
        if F[0].mean()<5: bad.append('first frame almost black')
        def mv(a,b):
            df=np.abs(b-a); return df.mean()>1.0 or (df>20).mean()>0.002   # whole-frame change OR a localized object moving
        d=[mv(F[i],F[i+1]) for i in range(len(F)-1)]
        if sum(d)/len(d)<0.55: bad.append(f'too static (motion in {sum(d)}/{len(d)} intervals)')
        if not d[0] and not d[1]: bad.append('dead first seconds (no motion at start)')
    return bad
if __name__=='__main__':
    b=run(sys.argv[1]); print('QC','FAIL' if b else 'PASS',b); sys.exit(1 if b else 0)
