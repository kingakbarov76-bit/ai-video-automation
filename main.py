import time
import requests
import os, sys, json, random, datetime, traceback
from src import scenes, cf_images, render, yt, stock, captions, analyze, aiplaces, places, dreamworld
LOG = "logs/last_run.txt"
lines = []
def log(*a):
    s = " ".join(str(x) for x in a); lines.append(s); print(s, flush=True)
def save():
    os.makedirs("logs", exist_ok=True)
    open(LOG, "w").write(f"{datetime.datetime.utcnow().isoformat()}Z\n" + "\n".join(lines) + "\n")
_CFG = json.loads(os.environ.get("CONFIG_JSON") or "{}")
def env(k):
    v = (os.environ.get(k) or _CFG.get(k) or "").strip()
    if not v: raise SystemExit(f"missing secret: {k}")
    return v
def _yt():
    return yt.access_token(env("GOOGLE_CLIENT_ID"), env("GOOGLE_CLIENT_SECRET"), env("YT_REFRESH_TOKEN"))

# ---- schedule: 3 uploads a day at 04:00, 12:00, 20:00 Tashkent (UTC+5) ----
SLOT_HOURS = (4, 12, 20)
EPOCH = datetime.date(2026, 11, 4)
LONG_DAY, LONG_HOUR = 5, 16   # Saturday 16:00 Tashkent
def is_long_slot(now=None):
    loc = (now or datetime.datetime.utcnow()) + datetime.timedelta(hours=5)
    return loc.weekday() == LONG_DAY and loc.hour == LONG_HOUR
def slot_info(now=None):
    loc = (now or datetime.datetime.utcnow()) + datetime.timedelta(hours=5)
    h = loc.hour; d = loc.date()
    if h < 4: d -= datetime.timedelta(days=1)
    k = 0 if 4 <= h < 12 else (1 if 12 <= h < 20 else 2)
    return max(0, (d - EPOCH).days * 3 + k), k, h in SLOT_HOURS
PLAYLISTS = {
    "list": ("Real Places That Don't Feel Real", "Real places on Earth that look unreal. Every place is named in the video, with a quick fact in the description."),
    "single": ("Real Places That Don't Feel Real", "Real places on Earth that look unreal. Every place is named in the video, with a quick fact in the description."),
    "dream": ("Dreamworld: AI Art Series", "Dreamworld is our AI art series of imaginary places. Every episode is an invented place with its own short story. All visuals are AI-generated."),
    "long": ("Real Places That Don't Feel Real", "Real places on Earth that look unreal. Every place is named in the video, with a quick fact in the description."),
    "ambient": ("Relaxing Nature Sounds", "Calm nature scenes for relaxing, studying or sleeping. Footage is licensed stock video (Pexels, Pixabay); the ambient sound is synthesized for this channel."),
    "choose": ("Which Place Would You Stay In?", "Pick your favourite dream stay and comment the number. All visuals are AI-generated."),
}
FOOTER = "#shorts #placesthatdontfeelreal #beautifulplaces #travel #nature"
def music_line():
    return ("Music: original AI-generated track (ACE-Step 1.5)." if render.MUSIC_SRC else "Music: original track made for this channel.")

class Cursor:
    """Walks through each source clip so repeated uses show new footage instead of the same second."""
    def __init__(self): self.pos = {}
    def take(self, c, frames, fps=30):
        need = frames / fps + 0.2; p = self.pos.get(c["id"], 0.4)
        if p + need > c["dur"]: p = 0.4 if 0.4 + need <= c["dur"] else max(0.0, c["dur"] - need)
        self.pos[c["id"]] = p + need + 0.3; return p
def _download(c, path):
    return stock.download(c, path, max_mb=150)

def fmt_list(ep, work):
    """6 real, named places (label on screen), loop back to the first one."""
    D = ep // 3; order = places.order(101); n = len(order); got = []
    for j in range(18):
        if len(got) >= 6: break
        pl = places.PLACES[order[(D * 6 + j) % n]]
        cl = stock.place_clips(pl, 2, log, seed=ep + j)
        files = []
        for i, c in enumerate(cl[:3]):
            if len(files) >= 2: break
            try: files.append((_download(c, f"{work}/p{len(got)}_{i}.mp4"), c))
            except Exception as ex: log(f"  download failed: {str(ex)[:80]}")
        log(f"place {pl['label']}: {len(cl)} matching clips, {len(files)} downloaded")
        if files: got.append((pl, files))
    if len(got) < 5: return None
    m = len(got); cuts = list(range(2, 12)); per = [len(cuts) // (m - 1) + (1 if i < len(cuts) % (m - 1) else 0) for i in range(m - 1)]
    owner = [0, 0]
    for pi, k in enumerate(per): owner += [pi + 1] * k
    owner.append(0)  # last segment loops back to place 1
    used = {}; segs = []; ovs = []; cur = Cursor(); fr = render.FRAMES13
    hooks = [("Places on Earth that don't feel real", f"All {m} are real"), ("Real places that look fake", "Every one of them is real"),
             ("These places are real", "Which one is your favorite?")]
    h1, h2 = hooks[(ep // 3) % len(hooks)]; log("hook:", h1)
    for i, pi in enumerate(owner):
        pl, files = got[pi]
        if i == len(owner) - 1: path, c = got[0][1][0]; off = 0.4   # same frame as the start -> seamless loop
        else:
            u = used.get(pi, 0); used[pi] = u + 1; path, c = files[u % len(files)]; off = cur.take(c, fr[i])
        segs.append((path, off)); ov = f"{work}/card{i}.png"
        if i == 0: render.card(ov, hook=h1, hook2=h2, label=pl["label"], num=1)
        elif i == len(owner) - 1: render.card(ov, cta="Which one would you visit?")
        else: render.card(ov, label=pl["label"], num=pi + 1)
        ovs.append(ov)
    out = f"{work}/../video.mp4"; render.build_seq_video(segs, ovs, out, work, seed=ep, log=log, hd=True)
    names = [p["label"] for p, _ in got]; credits = sorted({c["credit"] for _, fs in got for _, c in fs})
    emo = ["🤯", "😱", "😍"][ep % 3]
    s0 = names[0].split(",")[0]; s1 = names[1].split(",")[0]
    title = [f"{s0}, {s1} and {m - 2} more places that don't feel real {emo}",
             f"{m} real places that look fake: {s0}, {s1}... {emo}",
             f"{s0} to {names[-1].split(',')[0]}: {m} places that look unreal {emo}"][(ep // 3) % 3]
    body = "\n".join(f"{i + 1}. {p['label']}: {p['f1']}. {p['f2']}." for i, (p, _) in enumerate(got))
    desc = (f"Places on Earth that don't feel real, but every one of them is real. Which one would you visit? Comment the number 👇\n\n{body}\n\n"
            f"Footage: {', '.join(credits[:10])} via Pexels and Pixabay (licensed stock footage, edited by Dreamy Earth).\n{music_line()}\n"
            f"Follow for real places that look unreal.\n{FOOTER} " + " ".join("#" + t for t in dict.fromkeys(p['tag'] for p, _ in got)))
    tags = ["places on earth that don't feel real", "real places that look fake", "unreal places", "beautiful places", "travel", "nature"] + [p["label"].split(",")[0] for p, _ in got]
    rec = [{"place": p["label"], "clips": [{"src": c["src"], "id": c["id"], "page": c["page"], "author": c["credit"]} for _, c in fs]} for p, fs in got]
    return dict(out=out, title=title, desc=desc, tags=tags, synthetic=False, rec=rec, theme=", ".join(names))

HOOKS = [("This place doesn't look real", "But it is."),
         ("Would you live here for a year?", "No internet. Just this."),
         ("Pick: stay here or go home?", "Be honest."),
         ("Is this place even real?", "Yes. Here is where."),
         ("Is this AI?", "No. It's a real place."),
         ("You won't believe this exists", "But it does.")]
CTAS = ["Would you go here? Comment YES", "Comment YES if you would go", "Drop your answer below", "Would you go here?"]

def _crashed(ep, label):
    try: return label in open(f"/tmp/inflight_{ep}.txt").read().split("\n")
    except OSError: return False
def _mark(ep, label):
    try: open(f"/tmp/inflight_{ep}.txt", "a").write(label + "\n")
    except OSError: pass

def _unmark(ep, label):
    try:
        p = f"/tmp/inflight_{ep}.txt"; ls = [x for x in open(p).read().split("\n") if x and x != label]
        open(p, "w").write("".join(x + "\n" for x in ls))
    except OSError: pass

def _wow(path):
    """Cheap visual-impact score of a clip (colour saturation + contrast + motion): the strongest clip opens the video."""
    import subprocess, re
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-t", "3", "-i", path, "-vf", "scale=160:-2,fps=6,signalstats,metadata=print:file=-", "-an", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=60)
        v = {}
        for k in ("SATAVG", "YDIF", "YHIGH", "YLOW"):
            xs = [float(x) for x in re.findall(r"signalstats\." + k + r"=([0-9.]+)", r.stdout)]
            v[k] = sum(xs) / len(xs) if xs else 0.0
        return v["SATAVG"] / 50 + (v["YHIGH"] - v["YLOW"]) / 200 + min(v["YDIF"], 10) / 10
    except Exception:
        return 0.0

def fmt_single(ep, work):
    """One real place: name + two facts on screen."""
    D = ep // 3; order = places.order(202); n = len(order)
    for j in range(12):
        pl = places.PLACES[order[(D + j * 7) % n]]
        if _crashed(ep, pl["label"]): log(f"single: skipping {pl['label']} (crashed the server before)"); continue
        _mark(ep, pl["label"])
        cl = stock.place_clips(pl, 6, log, seed=ep + j); files = []
        for i, c in enumerate(cl[:8]):
            if len(files) >= 5: break
            try: files.append((_download(c, f"{work}/s{i}.mp4"), c))
            except Exception as ex: log(f"  download failed: {str(ex)[:80]}")
        log(f"single {pl['label']}: {len(cl)} matching clips, {len(files)} downloaded")
        if len(files) >= 3: break
        _unmark(ep, pl["label"])      # only a place that reaches rendering can be blamed for a crash
    else: return None
    if len(files) < 3: return None
    files.sort(key=lambda fc: -_wow(fc[0])); log("opening clip chosen by visual impact")
    k = len(files); segs = []; ovs = []; cur = Cursor()
    BF = 62                                      # 4 beats (~2 s) per shot: calmer pacing than 1-second cuts
    nseg = [4, 5, 6][(ep // 3) % 3]             # ~8 s, 10 s, 12 s: shorter = higher share watched to the end (test lengths, compare views)             # ~13 s, 15 s, 17 s (small channels that broke out use 14-26 s)
    fr = [62] + [BF] * (nseg - 2) + [46]
    mid_split = 2 + (nseg - 1) // 2
    for i in range(nseg):
        if i == nseg - 1: path, c = files[0]; off = 0.4
        else: path, c = files[i % k]; off = cur.take(c, fr[i])
        segs.append((path, off)); ov = f"{work}/card{i}.png"
        pg = (i + 1) / nseg
        if i == 0: render.card(ov, hook=HOOKS[ep % len(HOOKS)][0], hook2=HOOKS[ep % len(HOOKS)][1], label=pl["label"], progress=pg)
        elif i == 1: render.card(ov, label=pl["label"], progress=pg, tease="Stay for the last shot")
        elif i < mid_split: render.card(ov, fact=pl["f1"], progress=pg)
        elif i == mid_split: render.card(ov, fact=pl["f2"], progress=pg, tease="It gets better")
        elif i < nseg - 1: render.card(ov, fact=pl["f2"], progress=pg)
        else: render.card(ov, cta=CTAS[ep % len(CTAS)], progress=1.0, tease="Watch again: it loops")
        ovs.append(ov)
    log("hook: This place doesn't look real |", pl["label"])
    out = f"{work}/../video.mp4"
    short = pl["label"].split(",")[0]
    h1, h2 = HOOKS[ep % len(HOOKS)]; F = render.FPS
    narr = dict(lines=[f"{h1} {h2}", f"{short}. {pl['f1'].rstrip('.')}.", f"{pl['f2'].rstrip('.')}.", CTAS[ep % len(CTAS)].replace("Comment YES", "Comment yes")],
                starts=[0.2, 62 / F, (62 + BF * (mid_split - 2)) / F, (62 + BF * (nseg - 2)) / F])
    from src import ambient
    pt = ambient.pick_track(ep)
    render.build_seq_video(segs, ovs, out, work, seed=ep, log=log, hd=True, narr=(narr if os.environ.get("VOICEOVER") == "1" else None), beat_frames=BF, track=(pt[0] if pt else None))
    emo = ["😱", "🤯", "😍"][ep % 3]
    tt = ["{s} doesn't look real {e}", "{s}: one of the most beautiful places on earth {e}", "{s} is a real place {e}", "Would you visit {s}? {e}"][(ep // 2) % 4]
    title = tt.format(s=short, e=emo) + f" #{pl['tag']} #travel #nature #earth"
    credits = sorted({c["credit"] for _, c in files})
    desc = (f"{pl['label']}: {pl['f1']}. {pl['f2']}.\nWould you go here? Tell me in the comments 👇\n\n"
            f"Footage: {', '.join(credits)} via Pexels and Pixabay (licensed stock footage, edited by Dreamy Earth).\n{pt[1] if pt else music_line()}\n"
            + ("Voiceover: synthetic voice (Kokoro, open source).\n" if narr.get("done") else "") +
            f"Follow for real places that look unreal.\n{FOOTER} #{pl['tag']}")
    tags = [short, pl["label"], "places on earth that don't feel real", "unreal places", "travel", "nature", "beautiful places"]
    rec = [{"place": pl["label"], "clips": [{"src": c["src"], "id": c["id"], "page": c["page"], "author": c["credit"]} for _, c in files]}]
    return dict(out=out, title=title, desc=desc, tags=tags, synthetic=False, rec=rec, theme=pl["label"])

def fmt_ambient(ep, work):
    """~30 s calm nature Short: ONE named place, slow clips, synthesized ambience + soft music, place name shown briefly."""
    from src import ambient
    pool = ambient.calm_places(places); D = ep // 3
    for j in range(8):
        pl = pool[(ep * 7 + j * 5) % len(pool)]   # ep (not D): two ambient slots a day must not pick the same place
        if _crashed(ep, pl["label"]): log(f"ambient: skipping {pl['label']} (crashed the server before)"); continue
        _mark(ep, pl["label"])
        cl = [c for c in stock.place_clips(pl, 8, log, seed=ep + j) if c["dur"] >= 8][:4]; files = []
        for i, c in enumerate(cl):
            if len(files) >= 4: break
            try: files.append((_download(c, f"{work}/amb_src{i}.mp4"), c))
            except Exception as ex: log(f"  download failed: {str(ex)[:80]}")
        log(f"ambient {pl['label']}: {len(cl)} calm clips, {len(files)} downloaded")
        if files: break
        _unmark(ep, pl["label"])
    else: return None
    files = ambient.pick_coherent(files, 3)
    kind = ambient.kind_for(pl["label"]); ov = f"{work}/amb_label.png"; render.card(ov, label=pl["label"], out_size=(720, 1280))
    out = f"{work}/../video.mp4"
    if not ambient.build(files, out, work, kind, label_png=ov, seed=ep, log=log): return None
    short = pl["label"].split(",")[0]; credits = sorted({c["credit"] for _, c in files})
    title = f"{short} 🌿 calm nature sounds to relax #relaxing #nature #asmr #{pl['tag']}"
    desc = (f"{pl['label']}: {pl['f1']}. {pl['f2']}.\nCalm nature to relax, study or fall asleep to.\n\n"
            f"Footage: {', '.join(credits)} via Pexels and Pixabay (licensed stock footage, edited by Dreamy Earth).\n"
            + ((ambient.pick_track(ep) or (None, "Music: soft piano synthesized for this channel."))[1] + " ")
            + "Nature ambience synthesized for this channel (not a field recording at the location).\n"
            f"Follow for more calm nature.\n#relaxing #nature #asmr #{pl['tag']} #shorts")
    tags = [short, pl["label"], "relaxing nature sounds", "nature sounds", "asmr nature", "calm", "relaxing music", "sleep sounds"]
    rec = [{"place": pl["label"], "ambient": kind, "clips": [{"src": c["src"], "id": c["id"], "page": c["page"], "author": c["credit"]} for _, c in files]}]
    return dict(out=out, title=title, desc=desc, tags=tags, synthetic=False, rec=rec, theme=pl["label"])

def fmt_dream(ep, work):
    """Dreamworld: one invented, named place per episode, with lore. Always labeled AI-generated."""
    acc, tok = env("CF_ACCOUNT_ID"), env("CF_API_TOKEN")
    epn = (ep // 3) // 2 + 1; name, prompts, lore = dreamworld.episode(epn - 1); segs = []; ovs = []
    for i, pr in enumerate(prompts):
        img = cf_images.generate(acc, tok, pr); segs.append((render.image_to_clip(img, f"{work}/dw{i}.mp4", work, i), 0.0)); log(f"image {i+1}/13 ok")
    for i in range(13):
        ov = f"{work}/card{i}.png"; b = "AI-generated"; sz = (render.W, render.H)
        if i == 0: render.card(ov, badge=b, hook=f"Dreamworld #{epn}", hook2=name, out_size=sz)
        elif i <= 4: render.card(ov, badge=b, fact=lore[0], out_size=sz)
        elif i <= 8: render.card(ov, badge=b, fact=lore[1], out_size=sz)
        elif i <= 11: render.card(ov, badge=b, fact=lore[2], out_size=sz)
        else: render.card(ov, badge=b, cta="Would you visit?", out_size=sz)
        ovs.append(ov)
    out = f"{work}/../video.mp4"; render.build_seq_video(segs, ovs, out, work, seed=ep, log=log, hd=False)
    title = f"Dreamworld #{epn}: {name} ✨ (AI art) #AIart #fantasy #dreamy #shorts"
    desc = (f"Dreamworld #{epn}: {name}. An imaginary place from Dreamworld, an AI art series by Dreamy Earth.\n"
            f"{lore[0]}. {lore[1]}. {lore[2]}.\nWould you visit? Tell me in the comments 👇\n\n"
            f"This place does not exist: all visuals are AI-generated (Flux) from our own descriptions.\n{music_line()}\n"
            "#AIart #fantasy #dreamworld #aiartwork #shorts")
    tags = ["dreamworld", "ai art", "fantasy world", "dream places", "imaginary places", name]
    return dict(out=out, title=title, desc=desc, tags=tags, synthetic=True, rec=[{"dreamworld": epn, "name": name}], theme="AI dream places")

def fmt_choice(ep, work):
    acc, tok = env("CF_ACCOUNT_ID"), env("CF_API_TOKEN")
    ch = aiplaces.pick_choices(ep, 4); imgs = []
    for i, (nm, pr) in enumerate(ch):
        imgs.append(cf_images.generate(acc, tok, pr)); log(f"choice image {i+1}/4 ok")
    out = f"{work}/../video.mp4"; render.build_choice_video(imgs, [n for n, _ in ch], out, work, seed=ep, log=log)
    title = "Which place would you stay in? 🤔 #AIart #travel #dreamplaces #nature"
    desc = ("Which place would you stay in? Comment your number 👇\n\n" + "\n".join(f"{i + 1}. {n}" for i, (n, _) in enumerate(ch)) +
            f"\n\nAll visuals are AI-generated and are not real places.\n{music_line()}\n#AIart #dreamplaces #shorts")
    return dict(out=out, title=title, desc=desc, tags=["which place would you stay in", "ai art", "dream places", "would you rather"],
                synthetic=True, rec=[{"choice": [n for n, _ in ch]}], theme=", ".join(n for n, _ in ch))

def fmt_long(ep, work, n_target=20, dry=False):
    """Weekly 16:9 long video: N named real places, ~25 s each, name + two facts on screen, chapters in the description."""
    W = ep // 3; order = places.order(303); n = len(order); fps = 25; seg_f = 208   # W = days since start; 3 x 8.3 s per place
    intro_f = 250; got = []; segs = []; cur = Cursor(); os.makedirs(work, exist_ok=True)
    for j in range(n):
        if len(got) >= n_target: break
        pl = places.PLACES[order[(W * 7 + j) % n]]
        cl = [c for c in stock.place_clips(pl, 4, log, seed=ep + j, wide=True) if c["dur"] >= 7][:4]
        files = []
        for i, c in enumerate(cl):
            if len(files) >= 2: break
            try: files.append((_download(c, f"{work}/L{len(got)}_{i}.mp4"), c))
            except Exception as ex: log(f"  download failed: {str(ex)[:80]}")
        if not files: continue
        k = len(got) + 1; got.append((pl, files))
        if k == 1:   # intro on the first place's footage
            ov = f"{work}/Lintro.png"; render.card_wide(ov, title="Real Places That Don't Feel Real", title2="Every one of them is real. Here is where they are.")
            p0, c0 = files[0]; first_raw = (p0, c0); segs.append(render.wide_segment(p0, cur.take(c0, intro_f, fps), intro_f, ov, f"{work}/W000.mp4"))
        for si in range(3):
            path, c = files[si % len(files)]; ov = f"{work}/Lc{k}_{si}.png"
            if si == 0: render.card_wide(ov, label=pl["label"], num=k)
            else: render.card_wide(ov, fact=pl["f1"] if si == 1 else pl["f2"])
            segs.append(render.wide_segment(path, cur.take(c, seg_f, fps), seg_f, ov, f"{work}/W{k:02d}{si}.mp4"))
        for pth, _ in files[(1 if k == 1 else 0):]:   # keep place 1's main clip for the outro and thumbnail
            try: os.remove(pth)
            except OSError: pass
        log(f"long: place {k}/{n_target} {pl['label']} done")
    m = len(got)
    if m < (3 if dry else 12): return None
    # outro: back to place 1 with a question
    pl1, _ = got[0]; ov = f"{work}/Lout.png"; render.card_wide(ov, title="Which one would you visit first?", title2="Tell me in the comments. New places every day.")
    segs.append(render.wide_segment(first_raw[0], 0.4, 200, ov, f"{work}/W999.mp4"))
    dur = (intro_f + 3 * seg_f * m + 200) / fps
    lst = f"{work}/Wlist.txt"; open(lst, "w").write("".join(f"file '{os.path.abspath(x)}'\n" for x in segs))
    tracks = []
    try:
        from src import music
        for f in music.lib_list()[:10]:
            dst = f"{work}/LT_{f['name']}"; open(dst, "wb").write(__import__("requests").get(f["download_url"], timeout=60).content); tracks.append(dst)
    except Exception as ex: log("long music library skipped:", str(ex)[:100])
    wav = f"{work}/Lmusic.wav"; render.long_music(wav, dur, tracks, work, seed=ep, log=log)
    narrated = False
    try:
        from src import tts
        lines = ["Real places that don't feel real. Every one of them is real. Here is where they are."] + \
                [f"Number {i + 1}. {p['label']}. {p['f1'].rstrip('.')}. {p['f2'].rstrip('.')}." for i, (p, _) in enumerate(got)]
        starts = [0.5] + [(intro_f + 3 * seg_f * i) / fps + 0.6 for i in range(m)]
        nar = tts.synth(lines, f"{work}/tts", log)
        if nar and len(nar) == len(lines):
            mixed = f"{work}/Lmix.wav"; tts.mix(wav, nar, starts, dur, mixed, render.run); wav = mixed; narrated = True; log("voiceover mixed")
    except Exception as ex: log("voiceover skipped:", str(ex)[:120])
    out = f"{work}/../long.mp4"
    render.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-map", "0:v", "-map", "1:a",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    def ts(sec): sec = int(sec); return f"{sec // 60}:{sec % 60:02d}"
    chap = ["0:00 Intro"] + [f"{ts((intro_f + 3 * seg_f * i) / fps)} {i + 1}. {p['label']}" for i, (p, _) in enumerate(got)] + [f"{ts((intro_f + 3 * seg_f * m) / fps)} Which one would you visit?"]
    facts = "\n".join(f"{i + 1}. {p['label']}: {p['f1']}. {p['f2']}." for i, (p, _) in enumerate(got))
    credits = sorted({c["credit"] for _, fs in got for _, c in fs})
    title = f"{m} Real Places That Don't Feel Real 🌍 Nature & Travel"
    desc = (f"{m} places on Earth that don't feel real, but every one of them is real. Each place is named on screen with two quick facts.\n\n"
            "Chapters:\n" + "\n".join(chap) + f"\n\nThe places:\n{facts}\n\n"
            f"Footage: {', '.join(credits[:25])} via Pexels and Pixabay (licensed stock footage, edited by Dreamy Earth).\n{music_line()}\n"
            + ("Voiceover: synthetic voice (Kokoro, open source, Apache-2.0).\n" if narrated else "") +
            "Which one would you visit first? Tell me in the comments.\n#travel #nature #placesthatdontfeelreal #beautifulplaces #earth")
    thumb = None
    try:
        thumb = render.thumbnail(first_raw[0], 2.0, f"{m} REAL PLACES", "that don't feel real", f"{work}/thumb.jpg", work)
    except Exception as ex: log("thumbnail failed:", str(ex)[:100])
    tags = ["places on earth that don't feel real", "real places that look fake", "most beautiful places on earth", "travel", "nature", "relaxing"] + [p["label"].split(",")[0] for p, _ in got[:8]]
    rec = [{"place": p["label"], "clips": [{"src": c["src"], "id": c["id"], "page": c["page"], "author": c["credit"]} for _, c in fs]} for p, fs in got]
    log(f"long video: {m} places, {dur:.0f} s")
    return dict(out=out, title=title, desc=desc, tags=tags, synthetic=False, rec=rec, theme="long", thumb=thumb)

def fmt_generic(ep, work):
    """Old mixed-stock format, used only if named-place footage can't be found."""
    names, clips = stock.pick_multi(ep, 18, log); files = []
    for i, c in enumerate(clips):
        if len(files) >= 13: break
        try: files.append(stock.download(c, f"{work}/g{i}.mp4"))
        except Exception as ex: log(f"download {i} failed: {str(ex)[:80]}")
    if len(files) < 9: return None
    seq = files[:12] + [files[0]]; rr = random.Random(ep)
    caps = {3: rr.choice(aiplaces.FEEL_MID), len(seq) - 1: rr.choice(aiplaces.FEEL_END)}
    out = f"{work}/../video.mp4"
    render.build_beat_video2(seq, ("Places on Earth that don't feel real", "Wait for the last one"), caps, None, out, work, seed=ep, log=log, hd=True)
    credits = sorted({c["credit"] for c in clips})
    desc = (f"Beautiful places on Earth. Which one is your favorite? 👇\nFeaturing: {', '.join(names[:4])}.\n"
            f"Footage: {', '.join(credits[:8])} via Pexels and Pixabay (licensed stock footage, edited by Dreamy Earth).\n{music_line()}\n{FOOTER}")
    return dict(out=out, title="Beautiful places on Earth 😍 #travel #nature #earth #places", desc=desc,
                tags=["beautiful places", "travel", "nature", "scenery"], synthetic=False,
                rec=[{"clips": [{"src": c["src"], "id": c["id"], "author": c["credit"]} for c in clips[:13]]}], theme=", ".join(names[:4]))

def place_scan():
    tot = 0
    for pl in places.PLACES:
        cl = stock.place_clips(dict(pl, q=pl["q"][:1]), 99, log)
        p = sum(1 for c in cl if c["h"] > c["w"]); tot += 1 if len(cl) >= 3 else 0
        log(f"SCAN {pl['label']}: {len(cl)} clips ({p} portrait, {sum(1 for c in cl if c['src']=='pixabay')} pixabay)")
    log(f"SCAN summary: {tot}/{len(places.PLACES)} places have >=3 clips")

def save_record(vid, data):
    try:
        from src import music
        music._put(f"licenses/{datetime.datetime.utcnow():%Y%m%d_%H%M}_{vid}.json",
                   json.dumps({"video": vid, "title": data["title"], "music": os.path.basename(str(render.MUSIC_SRC or "built-in synth")),
                               "items": data["rec"]}, ensure_ascii=False, indent=1).encode(), f"license record {vid}")
    except Exception as ex: log("license record failed:", str(ex)[:120])

def main(mode):
    ep, k, in_slot = slot_info()
    acc, tok = env("CF_ACCOUNT_ID"), env("CF_API_TOKEN")
    log("cloudflare verify:", *cf_images.verify(acc, tok))
    if mode == "analyze":
        vids = yt.my_videos_stats(_yt(), limit=50); w, summ, top = analyze.run(vids, [t[0] for t in stock.THEMES]); log("ANALYSIS:", summ)
        for v in vids[:20]: log(f"  {v['id']} views={v['views']} likes={v['likes']} | {v['title'][:50]}")
        try: log("SOURCES:", json.dumps(yt.sources(_yt())))
        except Exception as ex: log("sources unavailable:", str(ex)[:160])
        try: ret = yt.retention(_yt(), days=60, limit=200)
        except Exception as ex: ret = {}; log("retention unavailable:", str(ex)[:160])
        try:
            _h = {"Authorization": f"Bearer {_yt()}"}
            _r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=_h, timeout=30,
                params={"part": "status,processingDetails,contentDetails", "id": ",".join(v["id"] for v in vids[:6])})
            for it in _r.json().get("items", []):
                st = it.get("status", {}); pd = it.get("processingDetails", {}); cd = it.get("contentDetails", {})
                log("VSTATUS", it["id"], json.dumps({"privacy": st.get("privacyStatus"), "upload": st.get("uploadStatus"), "reject": st.get("rejectionReason"),
                    "failure": st.get("failureReason"), "synthetic": st.get("containsSyntheticMedia"), "kids": st.get("madeForKids"), "proc": pd.get("processingStatus"),
                    "dur": cd.get("duration"), "restr": cd.get("regionRestriction"), "claim": cd.get("contentRating")}))
        except Exception as ex: log("vstatus unavailable:", str(ex)[:160])
        try: feed = yt.feed_stats(_yt())
        except Exception as ex: feed = {}; log("feed stats unavailable:", str(ex)[:160])
        for v in vids:
            a = ret.get(v["id"], {}); f = feed.get(v["id"], {})
            log(f"STAT {v['id']}|{v['published'][:16]}|views={v['views']}|likes={v['likes']}|avg_s={a.get('avg_s', -1):.0f}|avg_pct={a.get('avg_pct', -1):.0f}|feed_views={f.get('views', 0)}|feed_avg_s={f.get('avg_s', -1):.0f}|feed_avg_pct={f.get('avg_pct', -1):.0f}|{v['title'][:60]}")
        return
    if mode == "placescan": return place_scan()
    if mode == "check": mode = "dry_list"
    dry = mode.startswith("dry_"); fmode = mode[4:] if dry else mode
    if mode == "run":
        try:
            if time.time() - float(open("/tmp/last_upload_ts").read()) < 150 * 60: log("SKIP: local guard, uploaded moments ago (slot already done)"); return
        except (OSError, ValueError): pass
        try:
            mins, n24 = yt.upload_stats(_yt())
            if mins is not None and mins < 150: log(f"SKIP: last upload {mins:.0f} min ago (slot already done)"); return
            if is_long_slot(): mode = "long"
            elif not in_slot and mins is not None and mins < 700: log(f"SKIP: not an upload slot (last upload {mins:.0f} min ago)"); return
            if n24 >= 10: log(f"SKIP: already {n24} uploads in last 24h (safety cap)"); return
        except Exception as ex: log("upload-guard check failed, continuing:", str(ex)[:120])
    try:
        vids = yt.my_videos_stats(_yt()); _, summ, top = analyze.run(vids, [t[0] for t in stock.THEMES])
        log("ANALYSIS:", summ); [log("  top:", t) for t in top]
    except Exception as ex: log("analysis skipped:", str(ex)[:120])
    try:
        from src import music
        if not dry: music.maybe_generate_daily(log)
        render.MUSIC_SRC = music.pick_track(ep, "out/work", log)
        if not render.MUSIC_SRC:   # no library track: use the ready-made pool instead of the synth beat
            from src import ambient as _amb; _pt = _amb.pick_track(ep); render.MUSIC_SRC = _pt[0] if _pt else None
    except Exception as ex: log("music step skipped:", str(ex)[:120]); render.MUSIC_SRC = None
    if mode == "long": fmode = "long"
    if fmode == "run": fmode = ["ambient", "single", "ambient"][k]   # real places only; 04:00 and 20:00 Tashkent = US evening / morning
    if fmode == "skip": log("SKIP: no upload in this slot (two quality uploads a day)"); return
    fmode = {"ai": "dream"}.get(fmode, fmode)
    log(f"slot ep={ep} k={k} format={fmode}" + (" (dry run)" if dry else ""))
    work = "out/work"; os.makedirs(work, exist_ok=True)
    fn = {"list": fmt_list, "single": fmt_single, "dream": fmt_dream, "choose": fmt_choice, "ambient": fmt_ambient, "long": fmt_long}[fmode]
    data = fmt_long(ep, work, n_target=3, dry=True) if (fmode == "long" and dry) else fn(ep, work)
    if data is None and fmode == "ambient":
        log("ambient: not enough calm footage, using the single-place format"); data = fmt_single(ep, work)
    if data is None and fmode in ("list", "single"):
        log(f"{fmode}: not enough named-place footage, trying the other real format")
        data = (fmt_single if fmode == "list" else fmt_list)(ep, work) or fmt_generic(ep, work)
    if data is None and fmode == "long": log("long: not enough wide footage, skipping this week"); return
    if data is None: raise RuntimeError("no footage for any format")
    log("video built", os.path.getsize(data["out"]), "bytes |", data["title"])
    if dry:
        from src import music
        if os.path.getsize(data["out"]) < 45 * 1048576: music._put(f"previews/{fmode}.mp4", open(data["out"], "rb").read(), f"preview {fmode}")
        else: log("preview too big for GitHub, video file not saved")
        music._put(f"previews/{fmode}.txt", (data["title"] + "\n\n" + data["desc"]).encode(), f"preview {fmode} text")
        log("preview saved to music-library/previews/"); return
    vid, privacy = yt.upload(_yt(), data["out"], data["title"], data["desc"], data["tags"][:15], synthetic=data["synthetic"])
    log("uploaded:", vid, "privacy:", privacy, "| title:", data["title"])
    try: open("/tmp/last_upload_ts", "w").write(str(time.time()))      # local guard: the YouTube list API can lag several minutes behind a fresh upload
    except OSError: pass
    if privacy != "public": log("WARNING: upload is not public:", privacy)
    if data.get("thumb"):
        try: log("thumbnail:", yt.set_thumbnail(_yt(), vid, data["thumb"]))
        except Exception as ex: log("thumbnail set failed:", str(ex)[:120])
    pl = PLAYLISTS.get(fmode)
    if pl:
        try: yt.add_to_playlist(_yt(), vid, *pl); log("playlist:", pl[0])
        except Exception as ex: log("playlist add failed:", str(ex)[:120])
    save_record(vid, data)

BRAND = {1: {"banner": "assets/brand/dreamy_banner.png",
             "desc": ("Calm nature videos from around the world. \U0001F30D\n"
                      "Relax with misty forests, waterfalls, mountains and peaceful landscapes: perfect for sleep, study, meditation and stress relief.\n"
                      "New videos every day. Subscribe for your daily dose of calm.\n"
                      "\U0001F4F8 Instagram: @dreamyearthh\n"
                      "Footage: royalty-free stock video (Pexels, Pixabay), edited by us."),
             "kw": 'nature "nature sounds" "relaxing nature" scenery "beautiful places" "calm nature" "sleep music" meditation shorts'},
         2: {"banner": "assets/brand/nwn_banner.png",
             "desc": ("Breathtaking nature, every day. \U0001F33F\n"
                      "Mountains, forests, oceans, wildlife and skies: short, soothing nature videos to relax, unwind and escape.\n"
                      "New videos daily. Subscribe and see the world's natural wonders now.\n"
                      "Footage: royalty-free stock video (Pexels, Pixabay), edited by us."),
             "kw": 'nature "natural wonders" "nature videos" "nature sounds" scenery wildlife mountains forest ocean "relaxing nature" shorts'}}
BRAND[3] = {"banner": "assets/brand/tbl_banner.png",
            "desc": ("Satisfying physics simulations, one bounce at a time. \u26AA\n"
                     "Growing balls, plinko, escape rings and pendulum waves: every video is an original simulation made with code.\n"
                     "A new one every day. Guess the winner in the comments and subscribe to Tiny Bounce Lab."),
            "kw": 'satisfying "physics simulation" "oddly satisfying" "ball simulation" plinko pendulum "satisfying video" relaxing shorts'}
def do_brand(only=None, banner=True):
    out = []
    for ch in (1, 2, 3):
        if only and ch != only: continue
        if ch > 1 and not os.environ.get("YT_REFRESH_TOKEN" + ("" if ch == 1 else f"_{ch}")): continue
        try:
            extra = {}
            if ch == 3: extra = dict(country=yt.channel_country(_yt()), language="en")      # same country as channel 1 (monetization)
            res = yt.brand({1: _yt, 2: _yt2, 3: _yt3}[ch](), BRAND[ch]["desc"], BRAND[ch]["kw"], BRAND[ch]["banner"] if banner else None, **extra); log(f"brand[{ch}]:", res); out.append(res)
        except Exception as e: log(f"brand[{ch}] failed:", str(e)[:200])
    return "; ".join(out)
SIM_WEEK_SLOTS = {"0": [0, 6, 20], "1": [19, 22], "2": [17, 19, 21], "3": [17, 19, 21], "4": [18, 20, 22], "5": [9, 18, 20, 21, 22], "6": [8, 10, 18, 19, 20, 21, 22]}   # Tashkent hours from the Studio viewer heatmap: peak 18-23, strongest Sat/Sun 19-22; Mon-Sun = 0-6
INBOX_SLOTS_T = [7, 19]   # Tashkent hours = 11 AM, 4 PM, 9 PM US Eastern (3 per day, US audience prime times)
def inbox_slot_age(now=None, slots=None, window=90):
    """Minutes since the start of the current upload slot (window 90 min), else None."""
    now = now or (datetime.datetime.utcnow() + datetime.timedelta(hours=5)); best = None
    for h in (slots or INBOX_SLOTS_T):
        st = now.replace(hour=h, minute=0, second=0, microsecond=0)
        if st > now: st -= datetime.timedelta(days=1)
        age = (now - st).total_seconds() / 60
        if age < window and (best is None or age < best): best = age
    return best
def _yt2():
    return yt.access_token(env("GOOGLE_CLIENT_ID"), env("GOOGLE_CLIENT_SECRET"), os.environ["YT_REFRESH_TOKEN_2"].strip())
def _yt3():
    return yt.access_token(env("GOOGLE_CLIENT_ID"), env("GOOGLE_CLIENT_SECRET"), os.environ["YT_REFRESH_TOKEN_3"].strip())
def do_sim(force=False):
    """Channel 3 (Tiny Bounce Lab): upload the next pre-rendered simulation video at its slots."""
    from src import inbox, simchan
    if not simchan.enabled(): return
    st = inbox._state(); C = inbox.CH[3]
    if st.get(C["hold"]) and not force: log("SKIP[3]: Tiny Bounce Lab is stopped (/davom3)"); return
    try: slots = [int(x) for x in (st.get(C["sk"]) or [])] or None
    except Exception: slots = None
    slots = slots or C["slots"]
    # per-weekday peak slots (Tashkent): more videos on strong days, fewer on weak ones; override with state["slots3_week"] = {"0": [..], ...} (0=Mon)
    wk = dict(SIM_WEEK_SLOTS); wk.update({str(k): v for k, v in (st.get("slots3_week") or {}).items()})
    wd = str((datetime.datetime.utcnow() + datetime.timedelta(hours=5)).weekday())
    try: slots = [int(x) for x in wk[wd]] or slots
    except Exception: pass
    age = inbox_slot_age(slots=slots, window=235)   # pings come every ~4h, so a slot stays open for 235 min
    if force: age = 0.0
    if age is None: log(f"SKIP[3]: not an upload slot (slots Tashkent {slots})"); return
    guard = "/tmp/last_upload_ts3"
    try:
        if not force and time.time() - float(open(guard).read()) < age * 60: log("SKIP[3]: this slot already uploaded (local guard)"); return
    except (OSError, ValueError): pass
    access = _yt3()
    mins, n24 = yt.upload_stats(access)
    if mins is not None and mins < age + (0 if force else 90): log(f"SKIP[3]: this slot already uploaded ({mins:.0f} min ago)"); return
    other = 0
    for a in ((lambda: _yt()), (lambda: _yt2()) if inbox.ch_enabled(2) else None):
        if a is None: continue
        try: other += yt.upload_stats(a())[1] or 0
        except Exception: pass
    if (n24 or 0) + other >= 11: log(f"SKIP[3]: {(n24 or 0) + other} uploads in last 24h across all channels (safety cap; vidIQ uploads do not use our own API quota)"); return
    if simchan.upload_next(yt, access, log, st):
        try: open(guard, "w").write(str(time.time()))
        except OSError: pass
def _fmt_kind(title):
    t = title.lower()
    if "(2d)" in t and ("red or blue" in t or "race" in t): return "race2d"
    if "(2d)" in t and "domino" in t: return "dom2d"
    if "gets stuck" in t or "bigger" in t or "too big" in t: return "grow"
    if "rings" in t or "escape" in t: return "rings"
    if "domino" in t: return "dom"
    if "plinko" in t or "bucket" in t or " bins" in t: return "plinko"
    if "red or blue" in t or "blue or red" in t or "which color" in t or "pick" in t or "race" in t or "marbles" in t: return "race"
    return "loop"
def fmt_feedback():
    """Every ~12 h: measured avg view % per format (YouTube Analytics) -> state.json 'fmt_stats', read by tools/b3d/score.py in CI."""
    from src import inbox
    if not inbox.ch_enabled(3): return
    st = inbox._state()
    if time.time() - st.get("fmt_ts", 0) < 12 * 3600: return
    a = _yt3(); vids = yt.my_videos_stats(a, limit=50); ret = yt.retention(a, days=30, limit=100); agg = {}
    for v in vids:
        r = ret.get(v["id"])
        if not r or r.get("avg_pct", 0) <= 0 or v["views"] < 300: continue
        k = _fmt_kind(v["title"]); x = agg.setdefault(k, [0, 0.0]); x[0] += 1; x[1] += r["avg_pct"]
    st = inbox._state(); st["fmt_stats"] = {k: {"n": n, "avg_pct": round(t / n, 1)} for k, (n, t) in agg.items()}; st["fmt_ts"] = time.time()
    inbox._save_state(st); log("FMT3:", json.dumps(st["fmt_stats"]))
def do_stats3():
    """Tiny Bounce Lab statistics as log lines (read by the monitoring task): STAT3 per video, SOURCES3, QUEUE3."""
    from src import inbox, simchan
    if not inbox.ch_enabled(3): log("stats3: channel 3 not connected"); return
    a = _yt3(); st = inbox._state()
    vids = yt.my_videos_stats(a, limit=50)
    try: ret = yt.retention(a, days=30, limit=100)
    except Exception as ex: ret = {}; log("retention3 unavailable:", str(ex)[:160])
    try: log("SOURCES3:", json.dumps(yt.sources(a, days=7)))
    except Exception as ex: log("sources3 unavailable:", str(ex)[:160])
    for v in vids:
        r = ret.get(v["id"], {})
        log(f"STAT3 {v['id']}|{v['published'][:16]}|views={v['views']}|likes={v['likes']}|avg_s={r.get('avg_s', -1):.0f}|avg_pct={r.get('avg_pct', -1):.0f}|{v['title'][:70]}")
    log(f"QUEUE3: next sim #{st.get('sim_next', 1)}, queued {simchan.remaining(st)}, hold={bool(st.get('hold3'))}, slots={st.get('slots3') or inbox.CH[3]['slots']}")
def do_inbox(force=False, only=None):
    """Upload the next video the owner sent through the Telegram bot, per channel and per US-audience slot (YouTube quota: max 6 uploads/day in total)."""
    from src import inbox
    try: inbox.flush_outbox(log)
    except Exception as ex: log("INBOX outbox failed:", str(ex)[:150])
    try: inbox.maybe_report(yt, _yt(), log, access2=(_yt2() if inbox.ch_enabled(2) else None), access3=(_yt3() if inbox.ch_enabled(3) else None))          # statistics to the owner through the bot every ~8 h
    except Exception as ex: log("INBOX report failed:", str(ex)[:150])
    pu = os.environ.get("PAUSE_UNTIL", "").strip()      # e.g. 2026-11-24T16:00:00 (UTC): no uploads before this moment
    if pu and not force:
        try:
            if datetime.datetime.utcnow() < datetime.datetime.fromisoformat(pu.rstrip("Z")): log(f"SKIP: uploads paused until {pu} UTC"); return
        except ValueError: pass
    try: fmt_feedback()
    except Exception as ex: log("fmt_feedback failed:", str(ex)[:150])
    if not only or only == 3:
        try: do_sim(force and only == 3)
        except Exception as ex: log("SIM channel failed:", type(ex).__name__, str(ex)[:200])
    if only == 3: return
    if not inbox.pending():
        try: inbox.cleanup(log)
        except Exception as ex: log("INBOX cleanup failed:", str(ex)[:120])
        log("SKIP: inbox empty (waiting for videos from the owner)"); return
    st = inbox._state()
    for ch in (1, 2):
        if not inbox.ch_enabled(ch) or (only and ch != only): continue
        try: _inbox_channel(inbox, st, ch, force and ch == (only or 1))
        except Exception as ex: log(f"INBOX channel {ch} failed:", type(ex).__name__, str(ex)[:200])
def _inbox_channel(inbox, st, ch, force):
    C = inbox.CH[ch]
    try: slots = [int(x) for x in (st.get(C["sk"]) or [])] or None      # set from the Telegram bot (/soat, /soni)
    except Exception: slots = None
    slots = slots or C["slots"]
    age = inbox_slot_age(slots=slots)
    if force: age = 0.0
    if age is None: log(f"SKIP[{ch}]: not an upload slot (slots Tashkent {slots})"); return
    guard = f"/tmp/last_upload_ts{'' if ch == 1 else ch}"
    try:
        if not force and time.time() - float(open(guard).read()) < age * 60: log(f"SKIP[{ch}]: this slot already uploaded (local guard)"); return
    except (OSError, ValueError): pass
    if not inbox.pending(ch): log(f"SKIP[{ch}]: no videos queued for {C['name']}"); return
    if st.get(C["hold"]): log(f"SKIP[{ch}]: {C['name']} is stopped (/davom)"); return
    access = _yt() if ch == 1 else _yt2()
    mins, n24 = yt.upload_stats(access)
    if mins is not None and mins < age + (0 if force else 90): log(f"SKIP[{ch}]: this slot already uploaded ({mins:.0f} min ago)"); return
    other = 0
    if ch == 2: other = yt.upload_stats(_yt())[1] or 0
    elif inbox.ch_enabled(2):
        try: other = yt.upload_stats(_yt2())[1] or 0
        except Exception: other = 0
    if (n24 or 0) + other >= 6: log(f"SKIP[{ch}]: {(n24 or 0) + other} uploads in last 24h across both channels (safety cap; vidIQ uploads do not use our own API quota)"); return
    if inbox.upload_next(yt, access, log, ch=ch, access1=(_yt() if ch == 2 else None)):
        try: open(guard, "w").write(str(time.time()))
        except OSError: pass
import threading
RUN_LOCK = threading.Lock()
def execute(mode="run"):
    if not RUN_LOCK.acquire(blocking=False):   # never two jobs at once (memory: free instance has 512 MB)
        print(f"busy: '{mode}' ignored, another job is running", flush=True); return "busy"
    try: return _execute(mode)
    finally: RUN_LOCK.release()
def _execute(mode="run"):
    lines.clear()
    try:
        if mode == "musictest":
            from src import music; music.test(log)
        elif mode == "ttstest":
            import resource
            from src import tts
            r = tts.synth(["Number one. Hallstatt, Austria. A village on a lake."], "/tmp/ttst", log)
            log("ttstest result:", r, "peak child RSS MB:", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)
        elif mode == "brand": do_brand()
        elif mode == "brand3": do_brand(only=3, banner=False)
        elif mode == "now": do_inbox(force=True)
        elif mode == "now2": do_inbox(force=True, only=2)
        elif mode == "now3": do_inbox(force=True, only=3)
        elif mode == "stats3": do_stats3()
        elif mode in ("run", "long") and os.environ.get("ALLOW_GENERATED") != "1":
            do_inbox()
        else: main(mode)
        log("RESULT: OK")
    except BaseException as e:
        log("RESULT: FAIL", type(e).__name__, str(e)[:500]); log(traceback.format_exc()[-600:])
    finally:
        save()
    return "\n".join(lines)
if __name__ == "__main__":
    execute(sys.argv[1] if len(sys.argv) > 1 else "run")
