"""Safe auto-replies to viewer comments on the Tiny Bounce Lab channel (YouTube token 3).
Only top-level comments from the last 3 days that have no reply yet; skips links, spam words, our own comments; max replies/day capped (quota)."""
import os, re, time, random, json, datetime, requests
from . import yt

CHANNEL = "UCkXdL8_J44XY0MKffVJF3rQ"
API = "https://www.googleapis.com/youtube/v3"
DAILY_MAX = 12
BAD = re.compile(r"(https?://|www\.|\.com|\.ru|t\.me|sub4sub|subscribe to my|check my channel|follow me|promo|whatsapp|telegram|fuck|shit|bitch|nigg|idiot|stupid|trash|hate|dislike|скам|тупой)", re.I)


def pick_reply(text):
    t = text.strip(); tl = t.lower()
    if BAD.search(t) or len(t) < 2: return None
    if not re.search(r"[A-Za-z]", t): return random.choice(["\U0001F64C", "\U0001F525", "❤️"])       # non-latin text: emoji only
    if re.search(r"\b(pip)\b", tl) and re.search(r"level|next|more|harder|again", tl): return "Pip is getting ready for the next one! \U0001F525 Thanks for watching!"
    if re.search(r"\b(red|blue|green|yellow|purple|pink|orange|bucket|color|colour|left|right|first|last)\b", tl) or re.search(r"\b\d{2,}\b", tl): return "Great guess! \U0001F440 Watch till the end to see if you were right."
    if "?" in t: return "Good question! \U0001F64C Thanks for watching, new simulations every day."
    if re.search(r"\b(love|nice|cool|great|awesome|amazing|satisfying|best|good|wow|perfect|beautiful)\b", tl): return "Thank you so much! \U0001F64F New one every day."
    return "Thanks for watching! \U0001F64C"


def _threads(access):
    r = requests.get(f"{API}/commentThreads", headers={"Authorization": f"Bearer {access}"}, timeout=30,
                     params={"part": "snippet", "allThreadsRelatedToChannelId": CHANNEL, "order": "time", "maxResults": 50, "textFormat": "plainText"})
    if r.status_code != 200: raise RuntimeError(f"list HTTP {r.status_code}: {r.text[:200]}")
    return r.json().get("items", [])


def run_once(log=print, state={"day": "", "n": 0}):
    cid, sec, rt = os.environ.get("GOOGLE_CLIENT_ID"), os.environ.get("GOOGLE_CLIENT_SECRET"), os.environ.get("YT_REFRESH_TOKEN_3", "").strip()
    if not (cid and sec and rt): return
    today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    if state["day"] != today: state["day"], state["n"] = today, 0
    if state["n"] >= DAILY_MAX: return
    access = yt.access_token(cid, sec, rt)
    now = datetime.datetime.utcnow(); ths = _threads(access); cand = 0
    log(f"REPLY scan: {len(ths)} threads, replied today {state['n']}")
    for th in ths:
        if state["n"] >= DAILY_MAX: break
        sn = th["snippet"]; top = sn["topLevelComment"]["snippet"]
        if sn.get("totalReplyCount", 0) > 0: continue
        if (top.get("authorChannelId") or {}).get("value") == CHANNEL: continue
        try: age = now - datetime.datetime.strptime(top["publishedAt"][:19], "%Y-%m-%dT%H:%M:%S")
        except Exception: continue
        if age > datetime.timedelta(days=3): continue
        msg = pick_reply(top.get("textDisplay") or top.get("textOriginal") or "")
        if not msg: continue
        cand += 1
        body = {"snippet": {"parentId": th["snippet"]["topLevelComment"]["id"], "textOriginal": msg}}
        r = requests.post(f"{API}/comments?part=snippet", headers={"Authorization": f"Bearer {access}", "Content-Type": "application/json"}, data=json.dumps(body), timeout=30)
        if r.status_code != 200: log("REPLY failed:", r.status_code, r.text[:200]); return
        state["n"] += 1; log("REPLY ok:", th["id"], "|", (top.get("textOriginal") or "")[:60].replace("\n", " "), "->", msg)
        time.sleep(random.uniform(20, 60))


def loop(log=print):
    time.sleep(120)
    while True:
        try: run_once(log)
        except Exception as e: log("REPLY loop error:", str(e)[:200])
        time.sleep(1800)
