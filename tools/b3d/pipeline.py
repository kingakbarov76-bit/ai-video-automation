"""Auto-generate 3D physics Shorts into the sim-store queue.
usage: python pipeline.py --store STORE_DIR --sim-next N [--keep 3] [--max 2] [--smp 12]
Keeps >= --keep videos queued ahead of sim_next. Each video passes qc.py before it is added."""
import os, sys, json, glob, re, shutil, subprocess, argparse, random
H=os.path.dirname(os.path.abspath(__file__)); WORK=os.environ.get('B3D_WORK','/tmp/b3dw'); os.makedirs(WORK,exist_ok=True)
PY=sys.executable; sys.path.insert(0,H); import score as score_mod
PAIRS=[('RED','BLUE','(1.0,0.12,0.18)','(0.1,0.35,1.0)'),('GREEN','PURPLE','(0.1,0.85,0.3)','(0.6,0.2,1.0)'),('ORANGE','TEAL','(1.0,0.5,0.05)','(0.05,0.8,0.8)'),('PINK','YELLOW','(1.0,0.3,0.7)','(1.0,0.85,0.1)')]
def sh(cmd,cwd,env=None):
    e=dict(os.environ); e.update(env or {}); print('$',cmd,flush=True)
    return subprocess.run(cmd,shell=True,cwd=cwd,env=e,capture_output=True,text=True)
def race(idx,smp,seedbase):
    A,B,ca,cb=PAIRS[idx%len(PAIRS)]; out=f'{WORK}/race{idx}'; os.makedirs(out,exist_ok=True)
    best=None
    for s in range(seedbase,seedbase+14):
        r=sh(f'{PY} {H}/race.py -- sim 4 360 640 {s}',out,{'OUTD':out,'CA':ca,'CB':cb}); m=re.search(r'RESULT \d+ \[(\w+), (\w+)\]',r.stdout)
        if not m or 'None' in m.groups(): continue
        a,b=int(m.group(1)),int(m.group(2)); diff=abs(a-b)
        if 8<=diff<=30 and 200<=min(a,b)<=300: best=s; break
    if best is None: return None
    shutil.rmtree(f'{out}/frr',ignore_errors=True)
    r=sh(f'{PY} {H}/race.py -- render {smp} 720 1280 {best}',out,{'OUTD':out,'CA':ca,'CB':cb}); print(r.stdout[-300:],r.stderr[-300:])
    r=sh(f'{PY} {H}/asm_race.py',out,{'NAMES':f'{A},{B}'}); print(r.stdout[-200:],r.stderr[-300:])
    t=f'{A.title()} or {B.title()}? Which Ball Reaches The Bottom First? (3D)'
    d=f'{A.title()} or {B.title()}? Two balls race down the same zig-zag track and physics decides. Comment your pick before the end! 3D physics animation rendered in Blender. #shorts #satisfying #race #3d #physics'
    return f'{out}/out/race3d.mp4',t,d
def dom(idx,smp,seedbase):
    out=f'{WORK}/dom{idx}'; os.makedirs(out,exist_ok=True); rnd=random.Random(seedbase+idx)
    turns=rnd.choice([13.5,14.5,15.5,16.5]); hue=rnd.random()
    env={'OUTD':out,'TURNS':str(turns),'HUE0':f'{hue:.3f}'}
    shutil.rmtree(f'{out}/fr',ignore_errors=True)
    r=sh(f'{PY} {H}/dom.py -- render {smp} 720 1280',out,env); m=re.search(r'FELL (\d+) of (\d+)',r.stdout); print(r.stdout[-200:],r.stderr[-300:])
    if not m or int(m.group(1))<0.9*int(m.group(2)): return None
    n=int(m.group(2)); r=sh(f'{PY} {H}/asm_dom.py',out,{}); print(r.stderr[-300:])
    t=f'{n} Dominoes, One Perfect Chain Reaction (3D)'
    d=f'{n} rainbow dominoes fall one by one, and every domino plays a note. Watch till the last one! 3D physics animation rendered in Blender. #shorts #satisfying #dominoes #chainreaction #3d'
    return f'{out}/out/dominoes.mp4',t,d
def plinko(idx,smp,seedbase):
    out=f'{WORK}/plk{idx}'; os.makedirs(out,exist_ok=True); rnd=random.Random(seedbase+idx)
    nb=rnd.choice([120,140,160,180]); env={'OUTD':out,'NB':str(nb),'SEED':str(rnd.randint(1,99)),'HUE0':f'{rnd.random():.3f}'}
    shutil.rmtree(f'{out}/frp',ignore_errors=True)
    r=sh(f'{PY} {H}/plinko.py -- render {smp} 720 1280',out,env); m=re.search(r'inbins (\d+) of (\d+)',r.stdout); print(r.stdout[-200:],r.stderr[-300:])
    if not m or int(m.group(1))<0.95*int(m.group(2)): return None
    r=sh(f'{PY} {H}/asm_plinko.py',out,{}); print(r.stderr[-300:])
    t=f'{nb} Balls, 5 Bins - Which One Wins? (3D)'
    d=f'{nb} rainbow balls drop through a field of pegs and land in 5 bins. Which bin wins? Every bounce plays a note. 3D physics animation rendered in Blender. #shorts #satisfying #plinko #3d #physics'
    return f'{out}/out/plinko.mp4',t,d
def rings(idx,smp,seedbase):
    out=f'{WORK}/rg{idx}'; os.makedirs(out,exist_ok=True); shutil.rmtree(f'{out}/frg',ignore_errors=True)
    hue=random.Random(seedbase+idx).random()
    r=sh(f'{PY} {H}/rings.py -- render {smp} 720 1280 {seedbase*37+idx}',out,{'OUTD':out,'HUE0':f'{hue:.3f}'}); print(r.stdout[-200:],r.stderr[-300:])
    if 'noseed' in r.stdout or 'RESULT' not in r.stdout: return None
    r=sh(f'{PY} {H}/asm_rings.py',out,{}); print(r.stdout[-100:],r.stderr[-300:])
    t='Can The Ball Escape Before The Rings Crush It? (3D)'
    d='A glowing ball must slip through the gaps of 7 neon rings that keep closing in. Watch till the last second! 3D physics animation rendered in Blender. #shorts #satisfying #escape #3d #asmr'
    return f'{out}/out/rings.mp4',t,d
MB_PRESETS=[(6,6,0.28,0.5),(6,6,0.26,0.42),(6,6,0.30,0.5),(5,5,0.26,0.45)]
NUMW={5:'Five',6:'Six',7:'Seven',8:'Eight'}
def marble(idx,smp,seedbase):
    out=f'{WORK}/mb{idx}'; os.makedirs(out,exist_ok=True); shutil.rmtree(f'{out}/frm',ignore_errors=True)
    rr=random.Random(idx*13+seedbase*7); nm,ns,th,rel=rr.choice(MB_PRESETS)
    env={'OUTD':out,'NM':str(nm),'NS':str(ns),'TH':str(th),'REL':str(rel),'HUE0':str(round(rr.random(),2)),'HSPAN':str(rr.choice([0.82,0.5,0.3])),'BG':str(rr.randrange(4)),'WOOD':str(rr.randrange(4))}
    r=sh(f'{PY} {H}/marble.py -- render {smp} 540 960 {seedbase*31+idx}',out,env); print(r.stdout[-200:],r.stderr[-300:])
    if 'RESULT' not in r.stdout: return None
    r=sh(f'{PY} {H}/asm_marble.py',out,{}); print(r.stdout[-100:],r.stderr[-300:])
    w=NUMW[nm]; t=rr.choice([f'{w} Marbles Hop Down The Stairs',f'{w} Marbles, {w} Steps, One Melody',f'These {w.lower()} marbles play a song',f'{w} Glass Marbles Bounce Down The Steps'])
    d=f'{w} glass marbles hop down the stairs and every step plays a note. Watch till the last marble! Subscribe for a new one every day. 3D animation rendered in Blender. #shorts #satisfying #oddlysatisfying #asmr #marbles #3d'
    return f'{out}/out/marble.mp4',t,d
def hole(idx,smp,seedbase):
    out=f'{WORK}/hl{idx}'; os.makedirs(out,exist_ok=True); shutil.rmtree(f'{out}/frh',ignore_errors=True)
    r=sh(f'{PY} {H}/hole.py -- render {smp} 540 960 {seedbase*53+idx}',out,{'OUTD':out}); print(r.stdout[-200:],r.stderr[-300:])
    if 'RESULT' not in r.stdout: return None
    r=sh(f'{PY} {H}/asm_hole.py',out,{}); print(r.stdout[-100:],r.stderr[-300:])
    t=random.Random(idx*13+seedbase).choice(['Twelve Wooden Boards Drop Until The Hole Is Gone','12 Boards Fill The Hole - One By One','Wooden Boards Drop Until The Hole Disappears'])
    d='Twelve wooden boards drop into a square hole one by one until the floor is whole again. Watch till the last board! Subscribe for a new one every day. 3D animation rendered in Blender. #shorts #satisfying #oddlysatisfying #asmr #3d'
    return f'{out}/out/hole.mp4',t,d
def grow(idx,smp,seedbase):
    G2=os.path.join(H,'..','g2d','grow2d.py'); out=f'{WORK}/g2_{idx}'; shutil.rmtree(out,ignore_errors=True)
    hue=random.Random(seedbase*131+idx).random()
    r=sh(f'{PY} {G2} {out} {idx*7919+seedbase*13} {hue:.3f}',WORK,{}); print(r.stdout[-200:],r.stderr[-300:])
    if 'RESULT' not in r.stdout or 'noseed' in r.stdout: return None
    T=['How Big Can The Ball Get Before It Gets Stuck?','Each New Ball Is Bigger - When Does It Get Stuck?','Can The Ball Escape? It Grows Every Time','How Many Escapes Before The Ball Is Too Big?','This Ball Grows After Every Escape','Will The Giant Ball Still Fit?','The Gap Stays The Same But The Ball Grows']
    t=random.Random(idx).choice(T)
    d='A bouncing ball slips through the rotating gap, but every escape makes the next ball bigger. How big can it get before it gets stuck? Comment your guess! Subscribe for part 2. 2D physics simulation. #shorts #satisfying #physics #asmr'
    return f'{out}/grow2d.mp4',t,d
def drop(idx,smp,seedbase):
    G2=os.path.join(H,'..','g2d','drop2d.py'); out=f'{WORK}/dp_{idx}'; shutil.rmtree(out,ignore_errors=True)
    r=sh(f'{PY} {G2} {out} {(idx*43+seedbase)*997+int(__import__("time").time())%100000*3}',WORK,{}); print(r.stdout[-200:],r.stderr[-300:])
    m=re.search(r'RESULT \d+ (\d+) (\d+) ([\d.]+) ([\d.]+) ([\d.]+)',r.stdout)
    if not m: return None
    a,b,h_,t_,v_=m.groups()
    t=random.Random(idx*11+seedbase).choice([f'{a} kg vs {b} kg: Which Hits The Ground First?',f'Drop A {a} kg And A {b} kg Ball From {h_} m - Which Lands First?',f'Heavy vs Light: {a} kg And {b} kg Dropped From {h_} m'])
    d=f'A {a} kg and a {b} kg steel ball are dropped from {h_} m. Which one hits the ground first? Real physics: both fall for {t_} s and hit at {v_} m/s (air drag ignored). Comment your guess before the end! Subscribe for a new physics test every day. #shorts #physics #science #experiment #satisfying'
    return f'{out}/drop2d.mp4',t,d
def race2d(idx,smp,seedbase):
    G2=os.path.join(H,'..','g2d','race2d.py'); out=f'{WORK}/r2_{idx}'; shutil.rmtree(out,ignore_errors=True)
    r=sh(f'{PY} {G2} {out} {(idx*17+seedbase)*1009+int(__import__("time").time())%100000*7}',WORK,{}); print(r.stdout[-200:],r.stderr[-300:])
    if 'RESULT' not in r.stdout or 'noseed' in r.stdout: return None
    mp=re.search(r'PAIR (\w+) (\w+)',r.stdout); A,B=(mp.group(1),mp.group(2)) if mp else ('Red','Blue')
    t=f'{A} or {B}? Which Ball Reaches The Hole First?'
    d=f'{A} or {B}? Two balls drop through the same zig-zag of ramps and bumpers, and physics decides the winner. Comment your pick before the end! Subscribe for a new race every day. 2D physics simulation. #shorts #satisfying #race #physics #asmr'
    return f'{out}/race2d.mp4',t,d
def wheel(idx,smp,seedbase):
    G2=os.path.join(H,'..','g2d','wheel2d.py'); out=f'{WORK}/wh_{idx}'; shutil.rmtree(out,ignore_errors=True)
    r=sh(f'{PY} {G2} {out} {(idx*31+seedbase)*977+int(__import__("time").time())%100000*3}',WORK,{}); print(r.stdout[-200:],r.stderr[-300:])
    if 'RESULT' not in r.stdout: return None
    m=re.search(r'SHAPE (\w+)',r.stdout); sh_=m.group(1) if m else 'Triangle'
    t=random.Random(idx*5+seedbase).choice([f'Is This 360-Sided {sh_} Already A Wheel?',f'How Many Corners Before This {sh_} Rolls Smooth?',f'This {sh_} Adds Corners - When Does It Roll Like A Wheel?'])
    d=f'A {sh_.lower()} rolls along the ground and gains corners again and again: 3, 4, 5, 8, 12, 24, 96... until it rolls almost like a wheel. At what point does it become one - comment your number! Subscribe for a new one every day. 2D animation. #shorts #satisfying #oddlysatisfying #geometry #asmr'
    return f'{out}/wheel2d.mp4',t,d
def mult(idx,smp,seedbase):
    G2=os.path.join(H,'..','g2d','mult2d.py'); out=f'{WORK}/mu_{idx}'; shutil.rmtree(out,ignore_errors=True)
    r=sh(f'{PY} {G2} {out} {(idx*37+seedbase)*983+int(__import__("time").time())%100000*5}',WORK,{}); print(r.stdout[-200:],r.stderr[-300:])
    m=re.search(r'RESULT \d+ bounces (\d+) count (\d+)',r.stdout)
    if not m: return None
    n=int(m.group(1)); c=int(m.group(2))
    t=random.Random(idx*3+seedbase).choice([f'1 Ball \u2192 {c:,} In {n} Bounces',f'Every Bounce Doubles The Balls - How Many After {n}?',f'Every Bounce = \u00d72 ... 1 Ball \u2192 {c:,}'])
    d=f'Every time the lead ball hits the wall, every ball splits in two. After {n} bounces: {c:,}! Comment your guess. Subscribe for a new one every day. 2D simulation. #shorts #satisfying #oddlysatisfying #simulation #asmr'
    return f'{out}/mult2d.mp4',t,d
def rays(idx,smp,seedbase):
    G2=os.path.join(H,'..','g2d','rays2d.py'); out=f'{WORK}/ry_{idx}'; shutil.rmtree(out,ignore_errors=True)
    r=sh(f'{PY} {G2} {out} {(idx*41+seedbase)*991+int(__import__("time").time())%100000*3}',WORK,{}); print(r.stdout[-200:],r.stderr[-300:])
    if 'RESULT' not in r.stdout: return None
    t=random.Random(idx*7+seedbase).choice(['Will They All Come Back To Me? \U0001f526','Light Rays Bouncing In A Mirror Circle','Hundreds Of Light Rays, One Mirror Circle'])
    d='Hundreds of light rays shoot from one point and bounce inside a mirror circle. Watch the pattern appear! Subscribe for a new one every day. 2D simulation. #shorts #satisfying #oddlysatisfying #physics #optics #asmr'
    return f'{out}/rays2d.mp4',t,d
def dom2d(idx,smp,seedbase):
    G2=os.path.join(H,'..','g2d','dom2d.py'); out=f'{WORK}/d2_{idx}'; shutil.rmtree(out,ignore_errors=True)
    hue=random.Random(seedbase*71+idx).random()
    r=sh(f'{PY} {G2} {out} {idx*29+seedbase} {hue:.3f}',WORK,{}); print(r.stdout[-200:],r.stderr[-300:])
    m=re.search(r'RESULT \d+ (\w+) n (\d+)',r.stdout)
    if not m: return None
    n=int(m.group(2)); sh_=m.group(1); t=random.Random(idx).choice([f'{n} Dominoes, One Perfect Chain Reaction (2D)',f'{n} Dominoes In A {dict(spiral="Spiral",flower="Flower",snake="Snake Path",heart="Heart",infinity="Infinity Loop",wave="Wave")[sh_]} - Will They All Fall? (2D)'])
    d=f'{n} rainbow dominoes fall one by one, and every domino plays a note. Watch till the last one! Subscribe for a new chain reaction every day. 2D animation. #shorts #satisfying #dominoes #chainreaction #asmr'
    return f'{out}/dom2d.mp4',t,d
def arena(idx,smp,seedbase):
    rnd=random.Random(idx*7919+seedbase*13); mach=rnd.choice(['clock','katana','clock'])
    hues=rnd.sample(range(0,360,12),4); name=f'ar_{idx}_{seedbase}'
    nm={'katana':'Katana','clock':'Two Clock Hands','claws':'These Claws','fan':'This Fan'}[mach]
    title=rnd.choice(['How Much Will It Fill?','Will It Fill It?','How Full Does It Get?']); yt=f'How Much Of The Circle Can {nm if mach!="katana" else "This Katana"} Fill With Balls?'
    hook='Every hit splits the ball. How much will it fill?'
    tb=os.path.join(H,'..','tbl'); r=sh(f'{PY} {tb}/arena_job.py {name} {mach} {rnd.randint(1,99999)} {",".join(map(str,hues))} "{title}" "{yt}" "{hook}"',tb,{}); print(r.stdout[-200:],r.stderr[-300:])
    f=f'{tb}/out/{name}.mp4'
    if not os.path.exists(f): return None
    d=f'{nm} splits every ball it touches until thousands of balls fill the circle. How much do you think it fills? Comment your %! Subscribe for a new one every day. 2D physics simulation. #shorts #satisfying #oddlysatisfying #asmr'
    return f,yt,d
import hashlib
def _md5(p):
    h=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def known_hashes(store):
    return {_md5(p) for p in glob.glob(f'{store}/sims/*.mp4')+glob.glob(f'{store}/reserve/*.mp4')}
def known_titles(store):
    T=set()
    for p in glob.glob(f'{store}/sims/*.json'):
        try: T.add(json.load(open(p))['title'].strip().lower())
        except Exception: pass
    return T
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--store'); ap.add_argument('--sim-next',type=int); ap.add_argument('--keep',type=int,default=3); ap.add_argument('--max',type=int,default=1); ap.add_argument('--smp',type=int,default=12); ap.add_argument('--kinds',default='race,rings,dom,plinko'); a=ap.parse_args()
    nums=[int(re.search(r'(\d+)\.mp4',p).group(1)) for p in glob.glob(f'{a.store}/sims/*.mp4')]; M=max(nums+[a.sim_next-1]); made=0; HS=known_hashes(a.store); TS=known_titles(a.store)
    while M-a.sim_next+1<a.keep and made<a.max:
        n=M+1; kinds=a.kinds.split(','); kind=kinds[n%len(kinds)]; res=None
        for attempt in range(2):
            fn={'race':race,'rings':rings,'dom':dom,'plinko':plinko,'grow':grow,'race2d':race2d,'arena':arena,'dom2d':dom2d,'wheel':wheel,'mult':mult,'rays':rays,'drop':drop,'hole':hole,'marble':marble}[kind]; r=fn(n+attempt*7,a.smp,attempt*20+1)
            if not r: print('concept failed',kind,attempt); continue
            q=subprocess.run([PY,f'{H}/qc.py',r[0]],capture_output=True,text=True); print(q.stdout)
            if q.returncode!=0: continue
            sc_,pt=score_mod.score(r[0],kind,r[1]); print('SCORE',sc_,pt)
            if _md5(r[0]) in HS or r[1].strip().lower() in TS: print('DUPLICATE (same file or title) - retry'); continue
            if sc_>=60: res=r+(sc_,pt); break
        if not res: print('giving up on',kind); made+=1; M+=0; continue
        v,t,d,scv,pts=res
        if os.environ.get('PUSH_STORE'):   # another workflow may have queued videos meanwhile: re-sync and take the next free number
            subprocess.run(f'git -C {a.store} pull -q --rebase',shell=True,capture_output=True)
            n=max([int(re.search(r'(\d+)\.mp4',q).group(1)) for q in glob.glob(f'{a.store}/sims/*.mp4')]+[a.sim_next-1])+1
        shutil.copy(v,f'{a.store}/sims/{n:03d}.mp4')
        json.dump({'title':t,'description':d,'retention_score':scv,'score_parts':pts,'tags':(['satisfying','oddly satisfying','3d animation','blender','dominoes','chain reaction','asmr','shorts'] if 'omino' in t else ['satisfying','oddly satisfying','3d animation','blender','marble run','marbles','asmr','shorts'] if 'arble' in t else ['satisfying','oddly satisfying','3d animation','blender','physics','asmr','shorts'])},open(f'{a.store}/sims/{n:03d}.json','w'))
        HS.add(_md5(v)); TS.add(t.strip().lower())
        print('ADDED',n,t); M=n; made+=1
        if os.environ.get('PUSH_STORE'):   # save each video immediately: a CI timeout must not lose finished work
            for c in (f'git -C {a.store} config user.name tbl-bot',f'git -C {a.store} config user.email noreply@anthropic.com',f'git -C {a.store} add sims',f'git -C {a.store} commit -qm "auto: 3D video {n:03d} (QC+score passed)"',f'git -C {a.store} pull -q --rebase',f'git -C {a.store} push -q'):
                rr=subprocess.run(c,shell=True,capture_output=True,text=True)
                if rr.returncode and 'commit' not in c: print('PUSH step failed:',c,rr.stderr[-200:])
if __name__=='__main__': main()
