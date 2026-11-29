# Tiny Bounce Lab video generator

Original physics-simulation Shorts (1080x1920, with sound), made only with numpy/opencv/PIL/scipy + ffmpeg. Run: `cd tools/tbl && python3 batch.py <index> ...`
(index = 0-based position in `batch.order`; output `out/NNN.mp4` + `out/NNN.json` (title, description, tags), NNN = index+1).

Mechanics (gen.py): `grow` (ball grows with every bounce), `escape` (colored balls, spinning gap, last color wins), `plinko` (balls -> buckets), `pendulum` (pendulum wave, chaos -> order).

Videos are queued on the git branch `sim-store` as `sims/NNN.mp4` + `sims/NNN.json`; the server (src/simchan.py) uploads sims/<sim_next>.mp4 at the channel slots
(inbox state key `sim_next`, Tashkent 09:00 and 21:00). 001-008 are live/queued in the first version (no progress bar, slower growth).
gen.py/batch.py in this folder are version 2 (progress bar at the top, faster growth/escape/plinko/pendulum, shorter end tail): a draft that has NOT been published yet.
To queue more: render, copy `out/NNN.mp4/.json` into a worktree of `sim-store` under `sims/`, commit, push the branch (pushing `sim-store` does not redeploy the server; pushing `main` does).

## Status (2026-11-29)
The Render server (yt-auto-shorts) was suspended for billing, so the Telegram bot, the old channels (Dreamy Earth, Natural Wonders Now) and all their schedules are stopped; the GitHub workflows that pinged it were removed.
Only Tiny Bounce Lab is active: videos are published through vidIQ (scheduled drafts), made with tools/tbl. tools/ci_sim.py is an unused alternative (GitHub Actions upload; needs secrets GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, YT_REFRESH_TOKEN_3).
