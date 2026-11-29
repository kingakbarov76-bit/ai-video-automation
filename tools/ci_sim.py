"""Tiny Bounce Lab: upload the next queued simulation video from GitHub Actions (no server needed).
Env: GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, YT_REFRESH_TOKEN_3. Queue = ./store (git branch sim-store): sims/NNN.mp4|json, next.txt."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import yt
STORE = os.environ.get("STORE_DIR", "store")
nf = os.path.join(STORE, "next.txt")
n = int(open(nf).read().strip())
mp4, js = os.path.join(STORE, "sims", f"{n:03d}.mp4"), os.path.join(STORE, "sims", f"{n:03d}.json")
if not (os.path.exists(mp4) and os.path.exists(js)):
    print("QUEUE EMPTY at", n); sys.exit(0)
meta = json.load(open(js))
access = yt.access_token(os.environ["GOOGLE_CLIENT_ID"].strip(), os.environ["GOOGLE_CLIENT_SECRET"].strip(), os.environ["YT_REFRESH_TOKEN_3"].strip())
vid, privacy = yt.upload(access, mp4, meta["title"], meta["description"], meta["tags"], synthetic=False)
open(nf, "w").write(str(n + 1))          # advance right away; the workflow commits it
print("uploaded3:", vid, privacy, "|", meta["title"], f"| sim #{n}")
try:
    rest = len([f for f in os.listdir(os.path.join(STORE, "sims")) if f.endswith(".mp4") and int(f[:3]) > n])
    print("QUEUE3 left:", rest)
except Exception: pass
