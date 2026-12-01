"""Telegram inbox: the owner sends his OWN videos (caption = place / title) to a bot; they are stored on the
GitHub branch `music-library` (survives Render restarts) and uploaded one by one by main.do_inbox()."""
import os, re, json, time, base64, requests
from . import music

TG = (os.environ.get("TG_API_BASE") or "https://api.telegram.org").rstrip("/")   # optional proxy (e.g. a Cloudflare Worker) if Telegram throttles this host
MAX_BYTES = 20 * 1048576          # Telegram Bot API download limit
SUB = "https://www.youtube.com/@dreamyearthh?sub_confirmation=1"
CH = {1: {"name": "Dreamy Earth", "handle": "@dreamyearthh", "env": "YT_REFRESH_TOKEN", "slots": [7, 19], "tkey": "titles", "hold": "hold", "sk": "slots", "log": "uploaded:"},
      2: {"name": "Natural Wonders Now", "handle": "@WildHorizonW", "env": "YT_REFRESH_TOKEN_2", "slots": [22, 3], "tkey": "titles2", "hold": "hold2", "sk": "slots2", "log": "uploaded2:"},
      3: {"name": "Tiny Bounce Lab", "handle": "@TinyBounceLab", "env": "YT_REFRESH_TOKEN_3", "slots": [9, 21], "tkey": "titles3", "hold": "hold3", "sk": "slots3", "log": "uploaded3:"}}
def sub_url(ch=1): return f"https://www.youtube.com/{CH[ch]['handle']}?sub_confirmation=1"
def ch_enabled(ch): return ch == 1 or bool(os.environ.get(CH[ch]["env"], "").strip())
BASE_TAGS = ["shorts", "nature", "travel", "beautiful places", "places on earth", "relaxing", "calm nature", "scenery"]


def _tok(): return os.environ.get("TG_BOT_TOKEN", "").strip()
def _api(method, **kw):
    r = requests.post(f"{TG}/bot{_tok()}/{method}", json=kw, timeout=(10, 40))
    return r.json()
def _say(chat, text):
    try: _api("sendMessage", chat_id=chat, text=text)
    except Exception: pass

# ---------- GitHub storage (branch music-library, folder inbox/) ----------
def _contents(path): return f"{music.GH}/repos/{music.REPO}/contents/{path}"
def _list(path, br=None):
    r = requests.get(_contents(path), headers=music._gh(), params={"ref": br or music.BRANCH}, timeout=30)
    return r.json() if r.status_code == 200 and isinstance(r.json(), list) else []
def _get_bytes(path, br=None):
    h = dict(music._gh()); h["Accept"] = "application/vnd.github.raw"
    r = requests.get(_contents(path), headers=h, params={"ref": br or music.BRANCH}, timeout=120)
    r.raise_for_status(); return r.content
def _delete(path, sha, br=None):
    requests.delete(_contents(path), headers=music._gh(), timeout=60,
                    json={"message": f"inbox done {path}", "sha": sha, "branch": br or music.BRANCH})
# Videos live on their own branch so it can be wiped from time to time (git history would otherwise keep every video forever).
STORE = "inbox-store"
def _ensure_store():
    g = f"{music.GH}/repos/{music.REPO}/git"
    if requests.get(f"{g}/ref/heads/{STORE}", headers=music._gh(), timeout=30).status_code == 200: return
    main = requests.get(f"{g}/ref/heads/main", headers=music._gh(), timeout=30).json()["object"]["sha"]
    r = requests.post(f"{g}/refs", headers=music._gh(), json={"ref": f"refs/heads/{STORE}", "sha": main}, timeout=30)
    if r.status_code not in (200, 201): raise RuntimeError(f"store branch: {r.status_code} {r.text[:150]}")
def _put_store(path, data, msg):
    _ensure_store()
    old = requests.get(_contents(path), headers=music._gh(), params={"ref": STORE}, timeout=30)
    body = {"message": msg, "branch": STORE, "content": base64.b64encode(data).decode()}
    if old.status_code == 200: body["sha"] = old.json()["sha"]
    r = requests.put(_contents(path), headers=music._gh(), json=body, timeout=180)
    if r.status_code not in (200, 201): raise RuntimeError(f"store put {path}: HTTP {r.status_code} {r.text[:150]}")
REFS = "refs-store"      # reference videos from other creators (analysis only, NEVER uploaded); separate branch, not wiped by cleanup
def _put_ref(path, data, msg):
    g = f"{music.GH}/repos/{music.REPO}/git"
    if requests.get(f"{g}/ref/heads/{REFS}", headers=music._gh(), timeout=30).status_code != 200:
        main = requests.get(f"{g}/ref/heads/main", headers=music._gh(), timeout=30).json()["object"]["sha"]
        requests.post(f"{g}/refs", headers=music._gh(), json={"ref": f"refs/heads/{REFS}", "sha": main}, timeout=30)
    body = {"message": msg, "branch": REFS, "content": base64.b64encode(data).decode()}
    old = requests.get(_contents(path), headers=music._gh(), params={"ref": REFS}, timeout=30)
    if old.status_code == 200: body["sha"] = old.json()["sha"]
    r = requests.put(_contents(path), headers=music._gh(), json=body, timeout=180)
    if r.status_code not in (200, 201): raise RuntimeError(f"ref put {path}: HTTP {r.status_code} {r.text[:150]}")

def cleanup(log=print):
    """Queue empty and not done for 20 h: delete the store branch (frees old video blobs); it is recreated on the next video."""
    st = _state()
    if time.time() - st.get("last_clean", 0) < 20 * 3600 or pending(): return
    r = requests.delete(f"{music.GH}/repos/{music.REPO}/git/refs/heads/{STORE}", headers=music._gh(), timeout=30)
    st["last_clean"] = time.time(); _save_state(st); log("INBOX: store branch wiped", r.status_code)
def _done_names():
    """{marker file name: sha} of 'this channel already published this video' markers (inbox/done/<base>.c<ch>)."""
    return {f["name"]: f["sha"] for f in _list("inbox/done", STORE)}
def pending(ch=None):
    """[(base_name, sha_json, None)] oldest first. Only a tiny json (Telegram file_id + caption) is stored: the video stays on Telegram's servers.
    A video without suffix goes to EVERY channel (each channel publishes it once, the queue entry is removed when all channels are done);
    a video with the suffix _c1/_c2 is reserved for that one channel. ch=None returns everything."""
    r = [(f["name"][:-5], f["sha"], None) for f in sorted(_list("inbox/pending", STORE), key=lambda f: f["name"]) if f["name"].endswith(".json")]
    if ch is None: return r
    done = _done_names()
    return [x for x in r if (x[0].endswith(f"_c{ch}") or not (x[0].endswith("_c1") or x[0].endswith("_c2"))) and f"{x[0]}.c{ch}" not in done]

def _mark_done(base, ch, sj, info, log=print):
    """This channel has published (or skipped) the video. The queue entry disappears once every enabled channel is done with it."""
    if base.endswith("_c1") or base.endswith("_c2"): _delete(f"inbox/pending/{base}.json", sj, STORE); return      # reserved for one channel
    try:
        _put_store(f"inbox/done/{base}.c{ch}", json.dumps(dict(info, ts=time.time())).encode(), f"inbox done {base} ch{ch}")
        names = _done_names(); need = [c for c in (1, 2) if ch_enabled(c)]
        if all(f"{base}.c{c}" in names for c in need):
            _delete(f"inbox/pending/{base}.json", sj, STORE)
            for c in need: _delete(f"inbox/done/{base}.c{c}", names[f"{base}.c{c}"], STORE)
    except Exception as e: log("INBOX done marker failed:", str(e)[:120])
def _ch1_copy_ok(access1, vid):
    """Is the copy on channel 1 still a healthy public video (not removed, rejected, claimed away or made private)?"""
    try:
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers={"Authorization": f"Bearer {access1}"}, params={"part": "status", "id": vid}, timeout=30)
        it = (r.json().get("items") or [])
        if not it: return False, "video removed from channel 1"
        stt = it[0].get("status", {})
        if stt.get("rejectionReason"): return False, "rejected: " + stt["rejectionReason"]
        if stt.get("uploadStatus") not in ("processed", "uploaded"): return False, "status " + str(stt.get("uploadStatus"))
        if stt.get("privacyStatus") != "public": return False, "not public on channel 1"
        return True, ""
    except Exception as e: return True, ""      # a check failure must not block forever
def eligible2(items, access1, log=print):
    """Channel 2 runs behind channel 1 (default 10 days) so a problem on channel 1 (copyright, removal) never reaches channel 2."""
    st = _state(); lag = float(st.get("lag_days", 10)) * 86400; skip = set(st.get("skip_vids", []))
    names = _done_names(); out = []
    for it in items:
        base = it[0]
        if base.endswith("_c2"): out.append(it)
        else:
            if f"{base}.c1" not in names: break      # channel 1 has not published it yet (older videos go first, so the rest is not ready either)
            try: m = json.loads(_get_bytes(f"inbox/done/{base}.c1", STORE).decode())
            except Exception: m = {}
            vid = m.get("vid")
            if time.time() - float(m.get("ts", 0)) < lag: break
            ok, why = (False, "skipped by owner") if vid in skip else (_ch1_copy_ok(access1, vid) if (vid and access1) else (True, ""))
            if not ok:
                log(f"INBOX ch2 skips {base} ({vid}): {why}"); _mark_done(base, 2, it[1], {"skipped": why}, log)
                try:
                    for c in channel_targets(): _say(c, f"⚠️ Natural Wonders Now: video {vid} qo'yilmadi ({why}). Dreamy Earth")
                except Exception: pass
                continue
            out.append(it)
        if len(out) >= 4: break
    return out

# ---------- metadata ----------
def clean_cap(cap):
    """Drop zero-width chars and downloader-bot signature lines (e.g. '@utezbot orqali yuklab olindi')."""
    cap = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", cap or "")
    return "\n".join(l for l in cap.splitlines() if "utezbot" not in l.lower() and "yuklab olindi" not in l.lower() and "📥" not in l).strip()
def _words(s): return [w for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", s)]
# Most-searched relevant keywords (vidIQ keyword research, Nov 2026, monthly searches in brackets)
STRONG_TAGS = ["nature sounds",              # 419k
               "nature video", "nature videos",   # 180k / 164k
               "nature 4k", "4k nature",       # 171k / 120k
               "nature sound", "nature ambience", "relaxing sounds",   # 118k / 100k / 80k
               "nature sounds relaxing music", "nature sounds for sleeping", "nature sounds for studying",   # 69k / 63k / 49k
               "sounds of nature", "asmr nature sounds", "nature sounds for relaxation", "calming nature sounds",
               "sleep nature sounds", "meditation nature sounds", "relaxing nature sounds", "sleep music", "meditation"]
STRONG_HASH = ["#naturesounds", "#nature", "#shorts", "#relaxingsounds", "#sleepmusic", "#meditation", "#naturevideo", "#4knature",
               "#natureambience", "#calmnature", "#asmr", "#relaxing", "#naturelovers", "#scenery"]

ANGLES = ["a curious question to the viewer", "a time of day or season (dawn, dusk, midnight, autumn, winter)", "a feeling or benefit (calm, sleep, focus, escape)",
          "a place type or imagined location (hidden valley, secret trail, remote lake)", "a surprising everyday detail of the scene (reflections, steam, ripples, wind in the trees)",
          "a short command to the viewer (Escape to..., Listen to..., Imagine...)", "what you would hear or smell there", "a bold statement about how beautiful it is"]
POETIC = {"whisper", "whispers", "hush", "gentle", "serene", "serenity", "tranquil", "ethereal", "enchanting", "symphony", "embrace", "timeless", "silken", "velvet", "dreamy", "lullaby", "tapestry"}
_STOP = {"the", "a", "an", "of", "in", "on", "to", "for", "and", "with", "at", "this", "that", "your", "you", "is", "here"}
def _sig(t): return {w for w in re.findall(r"[a-z]+", t.lower()) if w not in _STOP and len(w) > 2}
def _too_similar(title, recent):
    a = _sig(title)
    if not a: return True
    for r in recent[-15:]:
        b = _sig(r)
        if b and len(a & b) / len(a | b) >= 0.3: return True
    return False
def _common_words(recent, n=8):
    c = {}
    for r in recent[-15:]:
        for w in _sig(r): c[w] = c.get(w, 0) + 1
    return [w for w, k in sorted(c.items(), key=lambda x: -x[1])[:n] if k >= 2]

def ai_text(scene, recent, log=print, chname="Dreamy Earth", place=""):
    """Cloudflare Workers AI (free) writes a unique, search-oriented title + hashtags + tags for this scene. None on any failure."""
    acc, tok = os.environ.get("CF_ACCOUNT_ID", "").strip(), os.environ.get("CF_API_TOKEN", "").strip()
    if not (acc and tok): return None
    import random
    banned = _common_words(recent)
    for attempt in range(4):
        try:
            angle = random.choice(ANGLES)
            prompt = (f'Scene of a nature video: "{scene}". You are a YouTube Shorts SEO expert for a calm nature channel called {chname}.\n'
                      f'Write ONE title (max 65 characters, English, simple everyday words people type in YouTube search, calming, exactly one emoji, no quotation marks; NO poetic words such as whisper, hush, gentle, serene, tranquil, ethereal, symphony, embrace). '
                      f'Style for this title: {angle}. Use only ONE or TWO plain keywords from the scene (if the scene text is generic, choose a plain keyword yourself, for example waterfall, forest, lake, mist, mountain, ocean, river, snow) and make the rest of the title fresh. '
                      + (f'The video shows {place}: the title MUST contain the exact words "{place}". ' if place else '') +
                      f'The title must be NEW: do not reuse the words or structure of these recent titles: {json.dumps(recent[-15:])}. '
                      + (f'Avoid these overused words completely: {", ".join(banned)}. ' if banned else '') +
                      '\nAlso give 5 hashtags and 15 YouTube search tags (lowercase, 1-3 words each) specific to this exact scene (landscape, water, trees, animals, weather, place type), nothing generic.\n'
                      'Reply with ONLY this JSON: {"title": "...", "hashtags": ["#shorts", "..."], "tags": ["..."]}')
            r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/meta/llama-3.1-8b-instruct",
                              headers={"Authorization": f"Bearer {tok}"}, timeout=90,
                              json={"messages": [{"role": "user", "content": prompt}], "max_tokens": 700, "temperature": 1.0})
            txt = (r.json().get("result") or {}).get("response") or ""
            d = txt if isinstance(txt, dict) else json.loads(re.search(r"\{.*\}", str(txt), re.S).group(0))      # Cloudflare may already return the JSON parsed
            title = re.sub(r"\s+", " ", str(d.get("title", "")).replace('"', "")).strip()
            if not (12 <= len(title) <= 70) or "utezbot" in title.lower(): continue
            if place and place.lower() not in title.lower(): continue
            if re.search(r"\b\d+\s*(minutes?|mins?|hours?|hrs?)\b", title.lower()): log("INBOX title claims a duration, retry:", title); continue      # the clips last seconds: a false length is misleading
            if set(re.findall(r"[a-z]+", title.lower())) & POETIC: log("INBOX title too poetic, retry:", title); continue
            if _too_similar(title, recent): log(f"INBOX title too similar, retry {attempt + 1}: {title}"); continue
            tags_h = []
            for h in d.get("hashtags", []):
                h = "#" + re.sub(r"[^A-Za-z0-9]", "", str(h))
                if len(h) > 2 and h.lower() not in [x.lower() for x in tags_h]: tags_h.append(h)
            tags_h = ["#shorts"] + [h for h in tags_h if h.lower() != "#shorts"]
            tg = [re.sub(r"[^a-z0-9 '-]", "", str(t).lower()).strip() for t in d.get("tags", [])]
            return {"title": title, "hashtags": tags_h[:6], "tags": [t for t in dict.fromkeys(tg) if 2 < len(t) < 35][:16]}
        except Exception as e: log("INBOX ai_text failed:", str(e)[:120])
    return None

def make_meta(caption, ai=None, ch=1):
    """Search-oriented title/description/tags from a short scene phrase (or the owner's caption: 'Title | extra')."""
    cap = (caption or "").strip()
    scene, _, extra = cap.partition("|")
    scene = re.sub(r"\s+", " ", scene).strip(" -:.") or "Beautiful nature scenery"
    scene = scene[:1].upper() + scene[1:]
    TITLES = ["{s} \U0001F33F Relaxing Nature Sounds to Calm Your Mind", "Calm Your Mind with {s} \U0001F343", "{s} \U0001F30D Beautiful Places on Earth",
              "{s} \U0001F3A7 Nature Sounds for Sleep & Study", "Relax Here: {s} \U0001F304", "{s} \u2728 Peaceful Nature Escape",
              "Just {s}. Breathe. \U0001F33F", "{s} \U0001F30E Dreamy Earth Calm", "Take a Deep Breath: {s} \U0001F343", "{s} \U0001F33F Nature Ambience to Unwind"]
    title = TITLES[int(time.time() // 10800) % len(TITLES)].format(s=scene)      # rotates, so consecutive uploads never share one title pattern
    if len(title) > 100: title = f"{scene[:60]} \U0001F33F Relaxing Nature Sounds"
    if ai: title = ai["title"]
    title = title.replace("Dreamy Earth", CH[ch]["name"])
    words = [w.lower() for w in _words(scene)]
    desc = (f"{scene}. Relax with calming nature scenery and soothing sounds, perfect for sleep, study, meditation and stress relief.\n"
            + (extra.strip() + "\n" if extra.strip() else "") +
            "\n" + (" ".join(ai["hashtags"]) if ai else "#nature #relaxing #calmnature") + "\n\n"
            f"\U0001F30D {CH[ch]['name']} shows the most beautiful places on Earth. Subscribe for new calming nature videos: {sub_url(ch)}\n\n"
            "Watch for: relaxing nature sounds, calm nature video, nature ambience, beautiful scenery, nature sounds for sleep, "
            "peaceful nature, scenic views, nature relaxation, travel destinations, places on earth.\n\n"
            "@@TAIL@@")
    spec = [h for h in (ai["hashtags"] if ai else []) if h.lower() not in [x.lower() for x in STRONG_HASH]]
    allh = STRONG_HASH[:3] + spec[:4] + STRONG_HASH[3:]
    allh = list(dict.fromkeys(allh))[:14]      # YouTube ignores ALL hashtags once a video has more than 15
    top, tail = allh, []
    desc = desc.replace("@@TAIL@@", " ".join(tail)).replace("\n" + (" ".join(ai["hashtags"]) if ai else "#nature #relaxing #calmnature") + "\n\n", "\n" + " ".join(top) + "\n\n", 1)
    tags = list(dict.fromkeys([scene.lower()] + words[:5] + ["relaxing nature sounds", "nature sounds", "calm nature", "nature ambience",
            "nature for sleep", "relaxing videos", "beautiful nature", "scenic nature", "nature shorts", "travel", "shorts"]))[:15]
    if ai:
        tags = list(dict.fromkeys([scene.lower()] + STRONG_TAGS[:8] + ai["tags"][:10] + STRONG_TAGS[8:] + ai["tags"][10:] + ["shorts", "beautiful places"]))
        while sum(len(t) + 1 + (2 if ' ' in t else 0) for t in tags) > 440: tags.pop()      # YouTube allows 500 characters in total and counts the quotes around multi-word tags
    return title, desc, tags

# ---------- Telegram polling ----------
def _state():
    t, _ = music._get_text("inbox/state.json")
    return json.loads(t) if t else {}
def _save_state(st): music._put("inbox/state.json", json.dumps(st).encode(), "inbox state")

def _handle(m, log):
    chat = m["chat"]["id"]; uid = m.get("from", {}).get("id")
    st = _state(); owner = st.get("owner")
    txt = (m.get("text") or "").strip()
    allowed = {x.strip() for x in os.environ.get("TG_CHAT_IDS", "").split(",") if x.strip()}
    if str(chat) in allowed: owner = uid = "chat"      # videos posted in the owner's own channel/group are trusted
    elif owner is None:
        if txt.startswith("/start"):
            st["owner"] = uid; _save_state(st); owner = uid
            _say(chat, "Salom! Men Dreamy Earth boti. Video yuboring, izohga joy nomini yozing (masalan: Bali). "
                       "Men uni sarlavha va heshteglar bilan YouTube'ga navbat bilan yuklayman.")
            return
        _say(chat, "Boshlash uchun /start yozing."); return
    if uid != owner: _say(chat, "Bu bot shaxsiy."); return
    mc = re.match(r"^/(\w+?)([123])?(?:@\w+)?(?:\s|$)", txt) if txt.startswith("/") else None
    cmd = ("/" + mc.group(1).lower()) if mc else ""; cn = int(mc.group(2)) if (mc and mc.group(2)) else None
    args = txt.split()[1:]
    chs = [c for c in (1, 2) if ch_enabled(c)]
    allc = chs + ([3] if ch_enabled(3) else [])
    def _slots(c): return st.get(CH[c]["sk"]) or CH[c]["slots"]
    def _hs(hs): return ", ".join(f"{h:02d}:00" for h in hs)
    if cmd in ("/davom", "/toxta"):
        targets = [cn] if cn else allc; off = cmd == "/toxta"
        for c in targets: st[CH[c]["hold"]] = off
        _save_state(st); _say(chat, ("⏸ To'xtatildi: " if off else "▶️ Yoqildi: ") + ", ".join(CH[c]["name"] for c in targets) + (". Yoqish: /davom" if off else "") + ". Dreamy Earth"); return
    if cmd == "/kanal":
        try: n = int(args[0]); assert n == 0 or n in chs
        except Exception: _say(chat, "/kanal 0 - ikkala kanalga ham (odatiy)\n/kanal 1 - faqat Dreamy Earth\n" + ("/kanal 2 - faqat Natural Wonders Now" if 2 in chs else "(ikkinchi kanal hali ulanmagan)")); return
        st["target"] = n; _save_state(st)
        _say(chat, "📌 Endi yuborgan videolaringiz: " + ("ikkala kanalga ham chiqadi" if n == 0 else f"faqat {CH[n]['name']} kanaliga") + ". Dreamy Earth"); return
    if cmd == "/kechikish":
        try: d = float(args[0]); assert 0 <= d <= 60
        except Exception: _say(chat, f"Natural Wonders Now Dreamy Earth dan necha kun orqada bo'lsin? Hozir: {st.get('lag_days', 10)} kun. Masalan: /kechikish 10 (0 = kechikishsiz)"); return
        st["lag_days"] = d; _save_state(st); _say(chat, f"⏳ Natural Wonders Now videoni Dreamy Earth dan {d:g} kun keyin qo'yadi. Dreamy Earth"); return
    if cmd == "/rad":
        if not args: _say(chat, "Qaysi videoni 2-kanalga qo'ymaslik kerak? /rad <YouTube video ID> (Dreamy Earth dagi video havolasidagi ID)"); return
        vid = args[0].strip().split("/")[-1].split("?")[0]; st["skip_vids"] = (st.get("skip_vids", []) + [vid])[-200:]; _save_state(st)
        _say(chat, f"🚫 {vid} Natural Wonders Now ga qo'yilmaydi. Dreamy Earth"); return
    if cmd == "/soat":
        c = cn or 1
        try:
            hs = sorted({int(a_) for a_ in args}); assert 1 <= len(hs) <= 4 and all(0 <= h <= 23 for h in hs)
            for i, h in enumerate(hs): assert (hs[(i + 1) % len(hs)] - h) % 24 >= 5 or len(hs) == 1      # slots at least 5 h apart (also across midnight)
        except Exception:
            _say(chat, "Soatlarni Toshkent vaqti bilan yozing, 1–4 ta, kamida 5 soat oralig'ida. Masalan: /soat1 7 19 (1-kanal) yoki /soat2 22 3 (2-kanal)"); return
        st[CH[c]["sk"]] = hs; _save_state(st); _say(chat, f"🕒 {CH[c]['name']} soatlari (Toshkent): {_hs(hs)}. Dreamy Earth"); return
    if cmd == "/soni":
        c = cn or 1
        try: n = int(args[0]); assert 1 <= n <= 4
        except Exception: _say(chat, "Kuniga nechta? 1 dan 4 gacha. Masalan: /soni1 2 (1-kanal), /soni2 1 (2-kanal)"); return
        base_h = {1: 7, 2: 22, 3: 9}[c]
        hs = sorted({(base_h + i * 24 // n) % 24 for i in range(n)})
        st[CH[c]["sk"]] = hs; _save_state(st); _say(chat, f"🔢 {CH[c]['name']}: kuniga {n} ta. Soatlar (Toshkent): {_hs(hs)}. Dreamy Earth"); return
    if cmd == "/ref":
        st["refmode"] = not st.get("refmode"); _save_state(st)
        _say(chat, "📎 Namuna rejimi YOQILDI: endi yuborgan videolar faqat tahlil uchun saqlanadi, YouTube'ga chiqmaydi. O'chirish: /ref" if st["refmode"] else "▶️ Namuna rejimi O'CHIRILDI: videolar yana YouTube navbatiga tushadi."); return
    if cmd in ("/status", "/start", "/holat"):
        tg = int(st.get("target", 0)); tg = tg if (tg == 0 or tg in chs) else 0
        lines = [f"📊 Navbatdagi videolar: {len(pending())} ta (har bir kanal hammasini o'zi boshidan oladi)"]
        lines += [f"{CH[c]['name']}: navbatda {len(pending(c))} ta | " + ("⏸ to'xtatilgan" if st.get(CH[c]["hold"]) else "▶️ yoqilgan") + f" | kuniga {len(_slots(c))} ta: {_hs(_slots(c))}" + (f" | {st.get('lag_days', 10):g} kun kechikish bilan" if c == 2 else "") for c in chs]
        if 3 in allc:
            try:
                from . import simchan
                lines.append(f"{CH[3]['name']}: navbatda {simchan.remaining(st)} ta | " + ("⏸ to'xtatilgan" if st.get(CH[3]["hold"]) else "▶️ yoqilgan") + f" | kuniga {len(_slots(3))} ta: {_hs(_slots(3))}")
            except Exception: pass
        _say(chat, "\n".join(lines) + "\n📌 Yangi videolar: " + ("ikkala kanalga ham" if tg == 0 else CH[tg]["name"]) + " (/kanal)\nVaqt: Toshkent. Dreamy Earth"); return
    if cmd in ("/yordam", "/help"):
        _say(chat, "Buyruqlar:\n/status - holat va navbat\n/kanal 0 - ikkala kanalga ham (odatiy), /kanal 1 yoki 2 - faqat shu kanal uchun\n/toxta, /davom - hammasini to'xtatish/yoqish (/toxta2 - faqat 2-kanal)\n"
                   "/soni1 2 - 1-kanalga kuniga nechta (1-4), /soni2 1 - 2-kanal\n/soat1 7 19 - aniq soatlar (Toshkent vaqti), /soat2 22 3\n/kechikish 10 - 2-kanal 1-kanaldan necha kun orqada\n/rad ID - videoni 2-kanalga qo\'ymaslik\n/stats - statistika\n/skip - joy nomini aytmaslik\nVideoni shunchaki yuboring. Dreamy Earth"); return
    if cmd == "/stats":
        try:
            from src import yt as _y
            import main as _m
            for c in (owner_targets() or [chat]): _say(c, stats_text(_y, _m._yt()) + ("\n\n" + stats_text(_y, _m._yt2(), 2) if ch_enabled(2) else "") + ("\n\n" + stats_text(_y, _m._yt3(), 3) if ch_enabled(3) else ""))
        except Exception as e: _say(chat, "Statistikani olib bo'lmadi: " + str(e)[:100])
        return
    v = m.get("video") or (m.get("document") if str((m.get("document") or {}).get("mime_type", "")).startswith("video/") else None)
    if not v:
        aw = st.get("awaiting") or []
        if aw and txt and not txt.startswith("/"):
            base = aw.pop(0)
            try:
                meta = json.loads(_get_bytes(f"inbox/pending/{base}.json", STORE).decode()); meta["caption"] = clean_cap(txt) or txt[:80]
                _put_store(f"inbox/pending/{base}.json", json.dumps(meta).encode(), f"inbox place {base}")
                st["awaiting"] = aw; _save_state(st)
                _say(chat, f"Joy nomi saqlandi: {meta['caption']}." + (f" Yana {len(aw)} ta video joy nomini kutyapti." if aw else "")); return
            except Exception as e:
                st["awaiting"] = aw; _save_state(st); log("INBOX place caption failed:", str(e)[:120])
                _say(chat, "Bu video navbatdan chiqib ketgan ekan, joy nomini saqlay olmadim."); return
        if cmd == "/skip" and aw:
            aw.pop(0); st["awaiting"] = aw; _save_state(st); _say(chat, "Yaxshi, bu video uchun joyni o'zim aniqlayman."); return
        _say(chat, "Video yuboring (izohga joy nomi). /status - navbat."); return
    capl = (m.get("caption") or "").strip().lower()
    if True:      # every video the owner sends is a reference sample now (the old channels are retired; Tiny Bounce Lab videos are generated)
        try:
            g = _api("getFile", file_id=v["file_id"]); fp = (g.get("result") or {}).get("file_path")
            if not fp: _say(chat, "Namuna videoni olib bo'lmadi (20 MB dan katta bo'lishi mumkin)."); return
            data = requests.get(f"{TG}/file/bot{_tok()}/{fp}", timeout=120).content
            rb = f"{int(time.time())}_{v.get('file_unique_id', 'x')}"
            _put_ref(f"refs/{rb}.mp4", data, f"ref video {rb}")
            _put_ref(f"refs/{rb}.json", json.dumps({"caption": (m.get("caption") or "")[:300], "dur": v.get("duration", 0), "added": time.time()}).encode(), f"ref meta {rb}")
            _say(chat, f"📎 Namuna saqlandi ({len(data) // 1024} KB). YouTube'ga chiqmaydi.")
        except Exception as e:
            log("REF save failed:", str(e)[:150]); _say(chat, "Namunani saqlab bo'lmadi: " + str(e)[:80])
        return
    if v.get("file_size", 0) > MAX_BYTES:
        _say(chat, "Video 20 MB dan katta, Telegram bot uni ololmaydi. Kichikroq (siqilgan) yuboring."); return
    dur, w, h, sz = int(v.get("duration", 0) or 0), int(v.get("width", 0) or 0), int(v.get("height", 0) or 0), int(v.get("file_size", 0) or 0)
    if dur and dur < 3: _say(chat, "Video juda qisqa (3 soniyadan kam), qabul qilmadim."); return
    if dur > 900: _say(chat, "Video 15 daqiqadan uzun, qabul qilmadim."); return
    keys = [f"u:{v.get('file_unique_id', '')}", f"f:{dur}-{w}-{h}-{sz}"]      # same file re-sent -> same unique id / same fingerprint
    seen = st.get("seen", [])
    if any(k in seen for k in keys if not k.endswith(":")) and sz:
        _say(chat, "Bu video avval qabul qilingan, qayta qo'shmadim."); return
    st["seen"] = (seen + keys)[-3000:]; _save_state(st)
    notes = []
    if w and h and w > h: notes.append("gorizontal (Shorts bo'lmaydi)")
    if dur > 180: notes.append("180 soniyadan uzun (Shorts bo'lmaydi)")
    tgt = int(st.get("target", 0)); tgt = tgt if (tgt in (1, 2) and ch_enabled(tgt)) else 0      # 0 = shared queue; 1/2 = reserved for that channel (/kanal)
    base = f"{int(time.time())}_{v.get('file_unique_id', 'x')}" + (f"_c{tgt}" if tgt else "")
    cap = clean_cap(m.get("caption"))   # downloader-bot signatures are not titles
    # empty caption -> the scene is described automatically at upload time
    _put_store(f"inbox/pending/{base}.json", json.dumps({"caption": cap, "added": time.time(), "file_id": v["file_id"], "size": v.get("file_size", 0)}).encode(), f"inbox meta {base}")
    try: _g = _api("getFile", file_id=v["file_id"]); log("INBOX getFile check at receive:", "ok" if (_g.get("result") or {}).get("file_path") else str(_g)[:150])
    except Exception as e: log("INBOX getFile check at receive failed:", str(e)[:100])
    log(f"INBOX: queued {base} ({v.get('file_size', 0) // 1024} KB) caption={cap[:40]!r}")
    if not cap:
        st = _state(); st["awaiting"] = (st.get("awaiting") or []) + [base]; _save_state(st)
    _say(chat, f"Qabul qilindi ({CH[tgt]['name'] if tgt else 'ikkala kanalga'}). Navbatda jami: {len(pending())} ta." + (" Bu video qayer? Joy nomini yozing (masalan: Lake Bled) yoki /skip." if not cap else "") + (" Eslatma: " + ", ".join(notes) if notes else ""))

def poll_loop(log=print):
    if not _tok(): return
    try: music.ensure_branch(log)
    except Exception as e: log("inbox branch:", str(e)[:100])
    off = None
    log("INBOX: telegram polling started")
    try: log("INBOX getMe:", str(_api("getMe"))[:120]); log("INBOX webhook:", str(_api("getWebhookInfo"))[:200])
    except Exception as e: log("INBOX getMe failed:", str(e)[:100])
    while True:
        try:
            r = requests.post(f"{TG}/bot{_tok()}/getUpdates", json={"timeout": 20, "offset": off, "allowed_updates": ["message", "channel_post"]}, timeout=(10, 30)).json()
            for u in r.get("result", []):
                off = u["update_id"] + 1
                try:
                    mm = u.get("message") or u.get("channel_post")
                    if mm: _handle(mm, log)
                except Exception as e: log("INBOX handle error:", type(e).__name__, str(e)[:150])
            if not r.get("ok", True): log("INBOX getUpdates not ok:", str(r)[:160]); time.sleep(20)
        except Exception as e:
            log("INBOX poll error:", str(e)[:100]); time.sleep(10)

# ---------- automatic title from the picture (Cloudflare Workers AI vision, free tier) ----------
VISION_MODEL = "@cf/moondream/moondream3.1-9B-A2B"      # llava-1.5-7b was retired by Cloudflare on 2026-11-20
VISION_FALLBACK = "@cf/google/gemma-4-26b-a4b-it"        # used when the first model gives no answer
def _answer_text(node):
    """The answer string wherever Workers AI put it: top level, under result/output (any depth), or chat 'choices'."""
    if not isinstance(node, dict): return ""
    for k in ("answer", "response", "description"):
        if isinstance(node.get(k), str) and node[k].strip(): return node[k]
    for c in node.get("choices") or []:
        t = (c.get("message") or {}).get("content") if isinstance(c, dict) else None
        if isinstance(t, str) and t.strip(): return t
    return _answer_text(node.get("result")) or _answer_text(node.get("output"))
def _vision(acc, tok, jpg, question):
    """Answer of a vision model about one JPEG frame; raises (HTTP status and response body of every model) so a failure is visible in the log."""
    uri = "data:image/jpeg;base64," + base64.b64encode(open(jpg, "rb").read()).decode()
    calls = [(VISION_MODEL, {"task": "query", "image": uri, "question": question, "reasoning": False, "max_tokens": 128}),
             (VISION_FALLBACK, {"messages": [{"role": "user", "content": [{"type": "text", "text": question}, {"type": "image_url", "image_url": {"url": uri}}]}],
                                "max_tokens": 256, "chat_template_kwargs": {"enable_thinking": False}})]
    errors = []
    for model, body in calls:
        name = model.rsplit("/", 1)[-1]
        try:
            r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}",
                              headers={"Authorization": f"Bearer {tok}"}, timeout=120, json=body)
            ans = _answer_text(r.json()) if r.status_code == 200 else ""
            if ans: return ans
            errors.append(f"{name} HTTP {r.status_code}: {r.text[:220]}")
        except Exception as e: errors.append(f"{name}: {str(e)[:150]}")
    raise RuntimeError("vision gave no answer | " + " | ".join(errors))

def describe(path, log=print):
    """3-5 word scene description of the video (e.g. 'turquoise waterfall in green forest') or '' on any failure (3 tries on different frames)."""
    import subprocess
    acc, tok = os.environ.get("CF_ACCOUNT_ID", "").strip(), os.environ.get("CF_API_TOKEN", "").strip()
    if not (acc and tok): return ""
    prompts = ["Describe the main scenery of this photo in 3 to 5 words. Answer with only those words, no punctuation, no sentence.",
               "What landscape is this? Answer in 2 to 5 words.",
               "Name the nature scene in this picture in a few words (forest, waterfall, lake, mountain, ocean, river, field, snow, sunset)."]
    try:
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                 capture_output=True, text=True).stdout.strip() or 6)
    except Exception: d = 6.0
    for i, (frac, pr) in enumerate(zip((0.33, 0.6, 0.15), prompts)):
        try:
            jpg = path + f".{i}.jpg"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{d * frac:.2f}", "-i", path, "-frames:v", "1",
                            "-vf", "scale=448:-2", "-q:v", "4", jpg], check=True)
            txt = _vision(acc, tok, jpg, pr)
            txt = re.sub(r"[^A-Za-z' -]", " ", txt).strip()
            txt = re.sub(r"^(a|an|the)\s+", "", re.sub(r"\s+", " ", txt), flags=re.I)
            if 1 <= len(txt.split()) <= 8 and len(txt) > 3 and not re.search(r"\b(image|photo|picture|sorry|cannot|unable|provided|unknown)\b", txt, re.I): return txt[:1].upper() + txt[1:]
            log(f"INBOX describe try {i + 1}: unusable answer:", txt[:60])
        except Exception as e: log(f"INBOX describe try {i + 1} failed:", str(e)[:600])
    return ""

def find_place(path, log=print):
    """Name of a WORLD-FAMOUS place only when 2 of 3 frames agree ('Lake Bled'), else ''. A wrong name is worse than none."""
    import subprocess
    acc, tok = os.environ.get("CF_ACCOUNT_ID", "").strip(), os.environ.get("CF_API_TOKEN", "").strip()
    if not (acc and tok): return ""
    pr = ("Is this a world-famous landmark or well-known natural place that you recognize with certainty? "
          "If yes, answer with only its name, like 'Horseshoe Bend' or 'Lake Bled'. If you are not sure, answer exactly: UNKNOWN")
    try: d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip() or 6)
    except Exception: d = 6.0
    names = []
    for i, frac in enumerate((0.2, 0.5, 0.8)):
        try:
            jpg = path + f".p{i}.jpg"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{d * frac:.2f}", "-i", path, "-frames:v", "1", "-vf", "scale=448:-2", "-q:v", "4", jpg], check=True)
            r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/llava-hf/llava-1.5-7b-hf", headers={"Authorization": f"Bearer {tok}"}, timeout=120,
                              json={"image": list(open(jpg, "rb").read()), "max_tokens": 16, "prompt": pr})
            res = r.json().get("result") or {}
            t = re.sub(r"[^A-Za-z' -]", " ", res.get("description") or res.get("response") or "").strip()
            t = re.sub(r"\s+", " ", t)
            if t and "unknown" not in t.lower() and "not sure" not in t.lower() and 1 <= len(t.split()) <= 4: names.append(t)
        except Exception as e: log(f"INBOX place try {i + 1} failed:", str(e)[:100])
    log("INBOX place guesses:", names)
    for n in names:
        if sum(1 for m in names if m.lower() == n.lower()) >= 2: return n
    return ""

# ---------- channel-name watermark ----------
def brand(path, out, text="Dreamy Earth", log=print):
    """Burns a small semi-transparent channel name into the upper third (clear of the Shorts UI). Returns out, or path on failure."""
    import subprocess
    from PIL import Image, ImageDraw, ImageFont
    try:
        w, h = [int(x) for x in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                "-of", "csv=p=0:s=x", path], capture_output=True, text=True).stdout.strip().split("x")]
        if w > 1080: h = round(h * 1080 / w / 2) * 2; w = 1080
        fs = max(24, int(w * 0.05)); font = None
        for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
            if os.path.exists(fp): font = ImageFont.truetype(fp, fs); break
        font = font or ImageFont.load_default()
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        x = int(w * 0.05); y = int(h * 0.075)
        d.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 110)); d.text((x, y), text, font=font, fill=(255, 255, 255, 200))
        png = path + ".wm.png"; im.save(png)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-i", png, "-filter_complex",
                        f"[0:v]scale={w}:{h}[b];[b][1:v]overlay=0:0,format=yuv420p[v]", "-map", "[v]", "-map", "0:a?", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "23", "-threads", "1", "-c:a", "copy", "-movflags", "+faststart", out], check=True, timeout=600)
        return out
    except Exception as e:
        log("INBOX brand failed, uploading without watermark:", str(e)[:150]); return path

# ---------- statistics report ----------
def _q(chn):
    if chn == 3:
        try:
            from . import simchan
            return simchan.remaining(_state())
        except Exception: return "?"
    return len(pending(chn))
def stats_text(yt_mod, access, chn=1):
    h = {"Authorization": f"Bearer {access}"}
    cs = requests.get("https://www.googleapis.com/youtube/v3/channels", headers=h, params={"part": "statistics", "mine": "true"}, timeout=30).json()["items"][0]["statistics"]
    vids = yt_mod.my_videos_stats(access, limit=50)
    vids.sort(key=lambda v: v["published"], reverse=True)
    lines = [f"\U0001F30D Dreamy Earth | {CH[chn]['name']}\n\U0001F4CA YouTube statistikasi", f"Obunachilar: {cs.get('subscriberCount', '?')} | Jami ko'rish: {cs.get('viewCount', '?')} | Videolar: {cs.get('videoCount', '?')}",
             f"Navbatda: {_q(chn)} ta video", "", "So'nggi videolar:"]
    for v in vids[:6]:
        lines.append(f"- {v['title'][:45]}: {v['views']} ko'rish, {v['likes']} layk ({v['published'][5:10]})")
    top = sorted(vids, key=lambda v: v["views"], reverse=True)[:1]
    if top: lines += ["", f"Eng ko'p ko'rilgan: {top[0]['title'][:45]} ({top[0]['views']})"]
    return "\n".join(lines)
def owner_targets():
    st = _state(); return [st["owner"]] if st.get("owner") else []
def channel_targets():
    return [x.strip() for x in os.environ.get("TG_CHAT_IDS", "").split(",") if x.strip()]
def maybe_report(yt_mod, access, log=print, every_h=20, force=False, access2=None, access3=None):
    """Once a day, at 09:00-09:59 Tashkent time."""
    st = _state()
    hour = (time.gmtime(time.time() + 5 * 3600)).tm_hour
    if not force and (hour != 9 or time.time() - st.get("last_report", 0) < every_h * 3600): return
    txt = stats_text(yt_mod, access)
    if access2:
        try: txt += "\n\n" + stats_text(yt_mod, access2, 2)
        except Exception as e: log("INBOX stats ch2 failed:", str(e)[:100])
    if access3:
        try: txt += "\n\n" + stats_text(yt_mod, access3, 3)
        except Exception as e: log("INBOX stats ch3 failed:", str(e)[:100])
    for c in owner_targets(): _say(c, txt)
    st["last_report"] = time.time(); _save_state(st); log("INBOX: stats report sent")

# ---------- outbox: messages written by other jobs (e.g. Instagram posting/stats) are forwarded to Telegram ----------
def flush_outbox(log=print):
    for f in _list("inbox/outbox"):
        if not f["name"].endswith(".txt"): continue
        try:
            txt = _get_bytes(f"inbox/outbox/{f['name']}").decode()[:3500]
            if not txt.lstrip().startswith("\U0001F30D"): txt = "\U0001F30D Dreamy Earth\n" + txt
            for c in (owner_targets() if f["name"].startswith("igstats") else channel_targets()): _say(c, txt)
            _delete(f"inbox/outbox/{f['name']}", f["sha"]); log("INBOX: outbox message sent:", f["name"])
        except Exception as e: log("INBOX outbox error:", str(e)[:120])

# ---------- upload ----------
def upload_next(yt_mod, access, log=print, work="out", ch=1, access1=None):
    items = pending(ch)
    if ch == 2: items = eligible2(items, access1, log)
    if not items: log(f"INBOX[{ch}]: nothing ready to upload"); return False
    os.makedirs(work, exist_ok=True); path = f"{work}/inbox.mp4"
    fp = None
    for k, (base, sj, sm) in enumerate(items[:4]):      # a video Telegram refuses must not block the ones behind it
        meta = json.loads(_get_bytes(f"inbox/pending/{base}.json", STORE).decode())
        if not meta.get("file_id"): break
        for _try in range(2):
            try: r = _api("getFile", file_id=meta["file_id"])
            except Exception as e: r = {"description": str(e)[:100]}
            fp = (r.get("result") or {}).get("file_path")
            if fp: break
            time.sleep(3)
        if fp: break
        log(f"INBOX getFile failed for {base}: {str(r)[:200]} -> trying next")
    else:
        if not fp: raise RuntimeError("telegram getFile failed for all of the first queued videos")
    if meta.get("file_id"):
        open(path, "wb").write(requests.get(f"{TG}/file/bot{_tok()}/{fp}", timeout=180).content)
    else:      # legacy item queued before the file_id change: the video itself is on the store branch
        open(path, "wb").write(_get_bytes(f"inbox/pending/{base}.mp4", STORE))
    own = clean_cap(meta.get("caption"))
    cap = own or describe(path, log)
    place = "" if own else find_place(path, log)
    if place: log("INBOX place accepted:", place)
    log("INBOX caption used:", cap[:60])
    recent = _state().get(CH[ch]["tkey"], [])
    scene = cap.partition("|")[0].strip() or "Beautiful nature scenery"
    ai = ai_text(scene, recent, log, CH[ch]["name"], place)
    log("INBOX title source:", "ai" if ai else "template")
    title, desc, tags = make_meta(cap, ai, ch)
    path = brand(path, f"{work}/inbox_wm.mp4", text=CH[ch]["name"], log=log)
    try: vid, privacy = yt_mod.upload(access, path, title, desc, tags, synthetic=False)
    except RuntimeError as e:
        if "invalidTags" not in str(e) and "keywords" not in str(e): raise
        log("INBOX invalid tags, retrying with a short tag list"); vid, privacy = yt_mod.upload(access, path, title, desc, tags[:10], synthetic=False)
    log(CH[ch]["log"], vid, "privacy:", privacy, "| title:", title, f"| inbox left: {len(items) - 1}")
    try: st = _state(); st[CH[ch]["tkey"]] = (st.get(CH[ch]["tkey"], []) + [title])[-40:]; _save_state(st)
    except Exception as e: log("INBOX save titles failed:", str(e)[:80])
    try:      # same video to Instagram Reels (first channel only)
        if ch != 1: raise RuntimeError("instagram is linked to the first channel only")
        from . import igpost
        os.makedirs("out/ig", exist_ok=True); igf = f"out/ig/{vid}.mp4"; import shutil; shutil.copy(path, igf)
        base_url = os.environ.get("RENDER_EXTERNAL_URL", "https://yt-auto-shorts.onrender.com").rstrip("/")
        igpost.publish_reel(f"{base_url}/media/{vid}.mp4", title + "\n\nFollow @dreamyearthh for more beautiful places\n" +
                            "#nature #relaxing #calmnature #naturesounds #scenery #beautifulplaces #travel #reels #asmr #peaceful", log)
    except Exception as e:
        if ch == 1: log("IG failed (YouTube upload is fine):", str(e)[:200])
    finally:
        try: os.remove(f"out/ig/{vid}.mp4")
        except OSError: pass
    _mark_done(base, ch, sj, {"vid": vid}, log)
    if not meta.get("file_id"):
        for f in _list("inbox/pending", STORE):
            if f["name"] == base + ".mp4": _delete(f"inbox/pending/{base}.mp4", f["sha"], STORE)
    try:
        for c in channel_targets(): _say(c, f"\U0001F30D Dreamy Earth | {CH[ch]['name']}\n\u25B6\uFE0F YouTube'ga joylandi: {title}\nhttps://youtube.com/shorts/{vid}\nNavbatda qoldi: {len(items) - 1}")
    except Exception: pass
    return True
