"""Free comment auto-replies for Tiny Bounce Lab via YouTube Data API (no paid credits)."""
import os, random, requests
from src import yt
API = "https://www.googleapis.com/youtube/v3"
CHAN = "UCkXdL8_J44XY0MKffVJF3rQ"
REPLIES = [
    "Thanks for watching! New simulation every day, subscribe so you don't miss the next one 🎯",
    "Glad you liked it! Which simulation should we make next? 👇",
    "Thank you! More satisfying physics coming soon 🔵",
    "Appreciate it! Tell us what you want to see next 🙌",
    "Thanks! Your guess helps the next video 😉 keep them coming",
]
def run(log=print, max_replies=15):
    tok = os.environ.get("YT_REFRESH_TOKEN_3", "").strip()
    if not tok: log("COMMENTS: no token 3"); return 0
    a = yt.access_token(os.environ["GOOGLE_CLIENT_ID"], os.environ["GOOGLE_CLIENT_SECRET"], tok)
    h = {"Authorization": f"Bearer {a}"}
    r = requests.get(API + "/commentThreads", headers=h, timeout=30, params={
        "part": "snippet", "allThreadsRelatedToChannelId": CHAN, "order": "time", "maxResults": 50, "textFormat": "plainText"})
    if r.status_code != 200: log("COMMENTS list failed", r.status_code, r.text[:200]); return 0
    n = 0
    for t in r.json().get("items", []):
        s = t["snippet"]; top = s["topLevelComment"]["snippet"]
        if s.get("totalReplyCount", 0) > 0: continue
        if (top.get("authorChannelId") or {}).get("value") == CHAN: continue
        txt = (top.get("textDisplay") or "").lower()
        if "http" in txt or "subscribe to my" in txt: continue
        body = {"snippet": {"parentId": s["topLevelComment"]["id"], "textOriginal": random.choice(REPLIES)}}
        p = requests.post(API + "/comments?part=snippet", headers=h, json=body, timeout=30)
        log("COMMENTS reply", p.status_code, s["topLevelComment"]["id"])
        if p.status_code == 200: n += 1
        if n >= max_replies: break
    log(f"COMMENTS replied {n}")
    return n
