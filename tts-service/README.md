# TTS service

A small text-to-speech API for your apps. It runs on a normal CPU server (no GPU) with [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (Apache-2.0) and [FastAPI](https://fastapi.tiangolo.com/). English voices only.

- **MP3 / Ogg-Opus / WAV** output
- **Disk cache:** the same sentence is generated only once, then served instantly
- **Low memory:** one synthesis at a time with a queue; Docker limit of 1 GB
- **API keys, CORS, rate limit,** and a "busy" answer instead of crashing under load
- Cache cleans itself when it grows past `CACHE_MAX_MB`

---

## 1. Install on your Hetzner server

You need Docker with the compose plugin (`docker compose version`). If missing:

```bash
curl -fsSL https://get.docker.com | sh
```

Copy this folder to the server (for example to `~/tts-service`), then:

```bash
cd ~/tts-service
cp .env.example .env
nano .env            # set API_KEYS (use: openssl rand -hex 24) and the VOICES you want
docker compose up -d --build
```

The first build downloads the Kokoro model (~350 MB), so it takes a few minutes.

Check it:

```bash
docker compose logs -f tts         # should show "loaded voice ..."
curl http://127.0.0.1:8080/health
```

Make a test file:

```bash
curl -X POST http://127.0.0.1:8080/tts \
  -H "Content-Type: application/json" -H "X-API-Key: YOUR_KEY" \
  -d '{"text":"Welcome to Word Village!"}' -o test.mp3
```

Run it twice: the second time the `X-Cache: HIT` header shows it came from the cache (`curl -i ...`).

## 2. Voices

Set `VOICES` and `DEFAULT_VOICE` in `.env` (names like `kokoro-af_heart`, `kokoro-bm_george`), then `docker compose up -d --build`. All voices share one model, so extra voices cost almost no memory. Full voice list: <https://github.com/thewh1teagle/kokoro-onnx>.

## 3. Put it on the internet (HTTPS)

The container only listens on `127.0.0.1:8080`. Pick one:

**Option A: Cloudflare Tunnel** (no open ports; works well since your domains are on Cloudflare)

```bash
# Cloudflare dashboard → Zero Trust → Networks → Tunnels → Create tunnel → copy the token
docker run -d --name cloudflared --restart unless-stopped --network host \
  cloudflare/cloudflared:latest tunnel run --token YOUR_TUNNEL_TOKEN
```

Then in the tunnel add a public hostname, e.g. `tts.yourdomain.com` → `http://127.0.0.1:8080`.

**Option B: Nginx** (if Nginx already serves your sites)

```nginx
server {
    server_name tts.yourdomain.com;
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 120s;
    }
}
```

Then add HTTPS with `sudo certbot --nginx -d tts.yourdomain.com`.

## 4. API

| Method | Path | What it does |
|---|---|---|
| `POST` | `/tts` | JSON body `{"text", "voice"?, "speed"? (0.5–2), "format"? ("mp3"/"ogg"/"wav")}` → audio |
| `GET` | `/tts?text=...&voice=...&speed=1&format=mp3&key=...` | Same, as a URL (works in `<audio src>`) |
| `GET` | `/voices` | Loaded voices and the default |
| `GET` | `/health` | Status, queue size, counts |
| `GET` | `/docs` | Interactive API page |

Send the key as header `X-API-Key: ...` (preferred) or `?key=...`.

Errors: `401` wrong key · `404` unknown voice · `413` text too long · `422` empty/invalid · `429` too many requests · `503` busy (retry after a few seconds).

### Using it from a web page

```js
async function speak(text) {
  const r = await fetch("https://tts.yourdomain.com/tts", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-API-Key": "YOUR_KEY" },
    body: JSON.stringify({ text, speed: 0.9 })
  });
  if (!r.ok) throw new Error("TTS failed: " + r.status);
  const url = URL.createObjectURL(await r.blob());
  await new Audio(url).play();
}
```

> **About keys in web pages:** anything in front-end JavaScript is visible to users. For a public kids' app, either (a) use a separate key with a low `RATE_LIMIT_PER_MIN` and set `CORS_ORIGINS` to your site only, or (b) call the TTS service from your own backend and keep the key there. Best of all: pre-generate fixed phrases (next section) and serve them as static files.

## 5. Pre-generate fixed phrases

Put one sentence per line in `phrases.txt`, then:

```bash
python3 scripts/warm_cache.py phrases.txt --key YOUR_KEY
```

After that, those phrases never use the CPU again.

## 6. Everyday commands

```bash
docker compose logs -f tts          # live logs
docker stats tts                    # RAM / CPU use
docker compose restart tts          # restart
docker compose up -d --build        # apply changes to .env voices or code
docker compose down                 # stop
```

## 7. Tuning for your server (~2.3 GB RAM free)

- Keep `SYNTH_WORKERS=1`. Repeated text is cached, so one worker handles a lot.
- If `docker stats` shows RAM near the 1 GB limit, use fewer voices or raise `mem_limit` in `docker-compose.yml`.
- Add a 2 GB swap file as a safety net:
  ```bash
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
  ```

## 8. Run the tests (optional, no voice download needed)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest httpx
pytest -q
```

## 9. Customers: keys, limits, usage

Keys in `API_KEYS` (.env) are unmetered admin keys, so keep them private. Give each customer their own key:

```bash
docker compose exec tts python -m app.customers add "Acme School" --rate 30 --quota 200000
docker compose exec tts python -m app.customers list              # who, limits, this month's use
docker compose exec tts python -m app.customers usage 2026-11     # chars per customer (for billing)
docker compose exec tts python -m app.customers revoke "Acme School"
```

- `--rate` = new (uncached) syntheses per minute (never above `MAX_SYNTH_PER_MIN`, default 1, because the server is small); `--quota` = characters per month (0 = unlimited). Over quota returns `429`.
- Keys are shown once and stored hashed. Cached repeats still count toward the character quota.
- Data lives in the `tts-data` volume. The server backs it up nightly to `/root/backups/tts` (14 days).

## Licenses

Kokoro-82M and kokoro-onnx are Apache-2.0, so commercial use is allowed.

## 10. Web app and SMS login (Farsi)

`/` is a Farsi, right-to-left web app (ElevenLabs-style): sign in with a phone number, get a 6-digit code by SMS (sms.ir), then
write text, pick a voice, adjust speed/pitch and download the audio. Each new number gets a free plan
(`FREE_MONTHLY_CHARS`, `FREE_MAX_CHARS`, `FREE_RATE_PER_MIN`). Hard caps for every web account and customer key: `CUSTOMER_MAX_CHARS` (300 characters per request) and `MAX_SYNTH_PER_MIN` (1 new audio per minute); it is a normal customer row, so it shows up in `/admin`
(revoke it there to block a user). Set `SMSIR_API_KEY` and `SMSIR_TEMPLATE_OTP` in `.env`; without them the code cannot be sent
(`DEV_OTP=1` only logs the code, for local testing). Limits: 1 code/60 s and 5/hour per number, 15/hour per IP, 5 wrong tries per code.
The cookie session works for POST requests only; API customers keep using `X-API-Key`.

## 11. Farsi voices (tts-fa container)

Voices `fa-1` (female), `fa-2` (male), `fa-3` (male) run in a separate container (`Dockerfile.fa`, `fa/`): Pocket-TTS Farsi v2
with the GE2PE neural pronunciation model (it writes the short vowels the Persian script leaves out). The main service
sends `{text, voice}` to `http://tts-fa:8081/synth` (`FA_URL`) and does caching, quota, speed, pitch and encoding as usual.
Enable by adding `fa-1,fa-2,fa-3` to `VOICES`. About 0.9 GB RAM, ~0.7x real time on 2 CPU cores.

- **License: CC-BY-NC-4.0 (model).** Not enforced in code: keys made in `/admin` can use `fa-*` voices, so only hand them out for non-commercial use (the website says Farsi voices are non-commercial). Fine for free/internal use. For a paid product swap in an MIT/Apache model
  (e.g. Mana-Persian-Piper, MIT) behind the same `/synth` endpoint.
- Voices are cloned from short prompt clips (`fa/server.py`, env `FA_VOICES`; extra clips can be mounted at `/fa-voices`).
- Words the pronunciation model gets wrong go in `LEXICON` in `fa/textutil.py` (e.g. the brand name).
- Models and the pocket-tts fork are pinned to exact revisions in `fa/prefetch.py` and `fa/requirements.txt`.
