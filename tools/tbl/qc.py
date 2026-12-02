"""QC for generated Shorts. Usage: python3 qc.py a.mp4 [b.mp4 ...]  -> prints JSON, exit 1 if any FAIL.
Checks: decodes, 1080x1920, duration 12-60s, audio stream, black frames, frozen segments,
first-second motion (hook), last-frame vs first-frame match (loop)."""
import sys, json, subprocess
import numpy as np, cv2


def probe(p):
    o = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', p],
                       capture_output=True, text=True)
    return json.loads(o.stdout or '{}')


def qc(p):
    r = {'file': p, 'checks': {}, 'fail': []}
    try:
        j = probe(p)
        v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    except Exception as e:
        return {'file': p, 'pass': False, 'fail': ['cannot probe: %s' % e]}
    dur = float(j['format']['duration'])
    r['checks'].update(w=v['width'], h=v['height'], dur=round(dur, 1),
                       audio=any(s['codec_type'] == 'audio' for s in j['streams']))
    if (v['width'], v['height']) != (1080, 1920): r['fail'].append('resolution')
    if not 12 <= dur <= 60: r['fail'].append('duration %.1f' % dur)
    if not r['checks']['audio']: r['fail'].append('no audio')
    cap = cv2.VideoCapture(p)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, int(fps // 5))  # 5 samples/s
    prev, i, n, diffs, black, frames, first, last = None, 0, 0, [], 0, [], None, None
    while True:
        ok, f = cap.read()
        if not ok: break
        if i % step == 0:
            g = cv2.cvtColor(cv2.resize(f, (108, 192)), cv2.COLOR_BGR2GRAY).astype(np.float32)
            if first is None: first = g
            last = g
            if g.mean() < 6: black += 1
            if prev is not None: diffs.append(float(np.abs(g - prev).mean()))
            prev = g
            n += 1
        i += 1
    cap.release()
    if n < 10: r['fail'].append('decode: only %d samples' % n); r['pass'] = False; return r
    d = np.array(diffs)
    frozen = 0; run = 0; worst = 0
    for x in d:
        run = run + 1 if x < 0.02 else 0
        worst = max(worst, run)
    r['checks'].update(black_samples=black, longest_frozen_s=round(worst / 5, 1),
                       hook_motion=round(float(d[:5].mean()), 3), loop_diff=round(float(np.abs(first - last).mean()), 2))
    if black > 2: r['fail'].append('black frames')
    if worst / 5 > 1.5: r['fail'].append('frozen segment %.1fs' % (worst / 5))
    if d[:5].mean() < 0.15: r['fail'].append('weak hook (no motion in first second)')
    r['pass'] = not r['fail']
    return r


if __name__ == '__main__':
    res = [qc(p) for p in sys.argv[1:]]
    print(json.dumps(res, indent=1))
    sys.exit(0 if all(x['pass'] for x in res) else 1)
