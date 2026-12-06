"""
Pre-generate audio for fixed phrases so users never wait for them.

Usage:
  python scripts/warm_cache.py phrases.txt --url http://127.0.0.1:8080 --key YOUR_KEY [--voice en_US-lessac-medium]

phrases.txt: one sentence per line (blank lines and lines starting with # are skipped).
Uses only the Python standard library.
"""
import argparse, json, sys, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("file")
ap.add_argument("--url", default="http://127.0.0.1:8080")
ap.add_argument("--key", required=True)
ap.add_argument("--voice")
ap.add_argument("--format", default="mp3", choices=["mp3", "ogg", "wav"])
a = ap.parse_args()

lines = [l.strip() for l in open(a.file, encoding="utf-8") if l.strip() and not l.startswith("#")]
made = hit = failed = 0
t0 = time.time()
for i, text in enumerate(lines, 1):
    body = {"text": text, "format": a.format}
    if a.voice:
        body["voice"] = a.voice
    req = urllib.request.Request(f"{a.url}/tts", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-API-Key": a.key})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            r.read()
            if r.headers.get("X-Cache") == "HIT": hit += 1
            else: made += 1
    except Exception as e:
        failed += 1
        print(f"  ✗ {text[:50]!r}: {e}", file=sys.stderr)
    print(f"\r{i}/{len(lines)}  new={made} cached={hit} failed={failed}", end="", flush=True)
print(f"\nDone in {time.time() - t0:.1f}s")
