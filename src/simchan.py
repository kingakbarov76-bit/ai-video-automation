"""Tiny Bounce Lab (channel 3): original physics-simulation Shorts that are rendered in advance and stored on the
branch `sim-store` (sims/NNN.mp4 + sims/NNN.json with title/description/tags). main.do_sim() uploads the next one per slot."""
import os, json
from . import inbox

STORE = "sim-store"


def enabled(): return bool(os.environ.get("YT_REFRESH_TOKEN_3", "").strip())


def remaining(st):
    """How many videos are still queued (counts the json files from the next pointer on)."""
    n = int(st.get("sim_next", 1))
    try: names = {f["name"] for f in inbox._list("sims", STORE)}
    except Exception: return 0
    return sum(1 for x in names if x.endswith(".json") and int(x[:-5]) >= n)


def first_comment(title):
    t = title.lower()
    if "pip" in t: return "What should Pip face next? Tell me the level you want! \U0001F447"
    if "press" in t or "red or blue" in t or "red vs blue" in t: return "Red or Blue? Drop your guess before the end! \U0001F447"
    if any(k in t for k in ("katana", "fan", "claws", "clock", "fill the whole circle")): return "How long until the circle is full? Guess in the comments! \U0001F447"
    return "Which one did you pick? Tell me below! \U0001F447"


def upload_next(yt, access, log, st):
    n = int(st.get("sim_next", 1))
    try: meta = json.loads(inbox._get_bytes(f"sims/{n:03d}.json", STORE).decode())
    except Exception: log("SKIP[3]: no more simulation videos in the queue"); return False
    path = f"/tmp/sim_{n:03d}.mp4"
    with open(path, "wb") as f: f.write(inbox._get_bytes(f"sims/{n:03d}.mp4", STORE))
    vid, privacy = yt.upload(access, path, meta["title"], meta["description"], meta["tags"], synthetic=False)
    log(inbox.CH[3]["log"], vid, "privacy:", privacy, "| title:", meta["title"], f"| sim #{n}")
    st["sim_next"] = n + 1; inbox._save_state(st)
    try:      # first comment from the channel (engagement); never blocks the upload
        import time as _t; _t.sleep(20)
        log("comment:", yt.comment(access, vid, first_comment(meta["title"])))
    except Exception as e: log("first comment failed (upload is fine):", str(e)[:200])
    try:      # same video to the Tiny Bounce Lab Instagram (token 3); the YouTube upload above is already done
        from . import igpost
        os.makedirs("out/ig", exist_ok=True); igf = f"out/ig/{vid}.mp4"
        import shutil; shutil.copy(path, igf)
        base_url = os.environ.get("RENDER_EXTERNAL_URL", "https://yt-auto-shorts.onrender.com").rstrip("/")
        igpost.publish_reel(f"{base_url}/media/{vid}.mp4", meta["title"] + "\n\nFollow @TinyBounceLab for a new simulation every day\n#shorts #satisfying #physics #simulation #oddlysatisfying #reels", log, acct=3)
    except Exception as e: log("IG[3] failed (YouTube upload is fine):", str(e)[:200])
    finally:
        try: os.remove(f"out/ig/{vid}.mp4")
        except OSError: pass
    try: os.remove(path)
    except OSError: pass
    try:
        left = remaining(st)
        for c in inbox.channel_targets():
            inbox._say(c, f"\U0001F30D Tiny Bounce Lab\n▶️ YouTube'ga joylandi: {meta['title']}\nhttps://youtube.com/shorts/{vid}\nNavbatda qoldi: {left}")
    except Exception as e: log("sim notice failed:", str(e)[:100])
    return True
