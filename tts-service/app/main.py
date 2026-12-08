"""
TTS service
-----------------
A small FastAPI server that turns text into speech with Kokoro (CPU only).

- POST /tts   JSON {"text": "...", "voice": "...", "speed": 1.0, "format": "mp3"}
- GET  /tts?text=...&voice=...&speed=1&format=mp3&key=...   (handy for <audio src>)
- GET  /voices
- GET  /health

Features: disk cache, one-at-a-time synthesis queue (low RAM), queue limit,
per-client rate limit, API keys, CORS, automatic cache size cleanup.
"""
import asyncio
import base64
import hashlib
import io
import json
import logging
import os
import re
import subprocess
import threading
import time
import urllib.request
import wave
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import accounts, customers, farasa_sso as social, pages, qa_sso
from . import courses as courses_mod
from . import notify

# ---------------------------------------------------------------- settings
def _list(name: str, default: str = "") -> list[str]:
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]

VOICES_DIR = Path(os.getenv("VOICES_DIR", "/voices"))
CACHE_DIR = Path(os.getenv("CACHE_DIR", "/cache"))
VOICES = _list("VOICES", "en_US-lessac-medium")
DEFAULT_VOICE = os.getenv("DEFAULT_VOICE", VOICES[0] if VOICES else "")
API_KEYS = set(_list("API_KEYS"))                 # empty = no auth (local testing only)
CORS_ORIGINS = _list("CORS_ORIGINS", "*")
MAX_CHARS = int(os.getenv("MAX_CHARS", "600"))
WORKERS = int(os.getenv("SYNTH_WORKERS", "1"))    # parallel syntheses; keep 1 on a 4 GB server
MAX_QUEUE = int(os.getenv("MAX_QUEUE", "30"))     # waiting requests before answering 503
RATE_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "60"))  # new (uncached) syntheses per client
CACHE_MAX_MB = int(os.getenv("CACHE_MAX_MB", "2000"))
CUSTOMER_MAX_CHARS = int(os.getenv("CUSTOMER_MAX_CHARS", "300"))   # hard cap on text length per request for web accounts / customer keys (0 = no cap)
CONTACT_PHONE = os.getenv("CONTACT_PHONE", "09104083669")      # shown to users who need more than the free plan
MAX_SYNTH_PER_MIN = int(os.getenv("MAX_SYNTH_PER_MIN", "1"))   # hard cap per web account / customer key (0 = no cap); admin keys exempt
MAX_LOADED = int(os.getenv("MAX_LOADED_VOICES", "4"))   # voices kept in RAM; others load on first use (~2-3 s)
MP3_BITRATE = os.getenv("MP3_BITRATE", "64k")
OPUS_BITRATE = os.getenv("OPUS_BITRATE", "32k")
TRUST_PROXY = os.getenv("TRUST_PROXY", "true").lower() == "true"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"   # set false only for http://localhost

log = logging.getLogger("tts")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")

# Gender of each voice (measured from output pitch; see README). Unlisted voices show as 'unknown'.
VOICE_GENDER = {}
try:
    VOICE_GENDER = json.loads((Path(__file__).parent / "voice_gender.json").read_text())
except Exception:
    pass

MEDIA = {"mp3": "audio/mpeg", "ogg": "audio/ogg", "wav": "audio/wav"}

# ---------------------------------------------------------------- engine
_kokoro = None
_kokoro_lock = threading.Lock()


def _get_kokoro():
    """One shared Kokoro model (~325 MB) for all kokoro-* voices, loaded on first use."""
    global _kokoro
    with _kokoro_lock:
        if _kokoro is None:
            from kokoro_onnx import Kokoro
            d = VOICES_DIR / "kokoro"
            t = time.time()
            _kokoro = Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))
            log.info("loaded kokoro model in %.1fs", time.time() - t)
        return _kokoro


class KokoroVoice:
    """One Kokoro voice; the model itself is shared."""
    def __init__(self, voice: str):
        self.voice = voice
        self.lang = "en-gb" if voice[:1] == "b" else "en-us"

    def synthesize_wav(self, text, wf, syn_config=None):
        import numpy as np
        speed = 1.0 / syn_config.length_scale if syn_config is not None else 1.0
        samples, sr = _get_kokoro().create(text, voice=self.voice, speed=speed, lang=self.lang)
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


FA_URL = os.getenv("FA_URL", "http://tts-fa:8081")        # Farsi microservice (see fa/server.py)


class FaVoice:
    """A Farsi voice, synthesized by the separate tts-fa container (Pocket-TTS). With `ref` (a short recording) it
    speaks in the voice of that recording instead of one of the built-in voices."""
    def __init__(self, voice: str, ref: Optional[bytes] = None, ref_text: str = ""):
        self.voice, self.ref = voice, ref

    def synthesize_wav(self, text, wf, syn_config=None):
        payload = {"text": text, "ref_b64": base64.b64encode(self.ref).decode()} if self.ref else {"text": text, "voice": self.voice}
        req = urllib.request.Request(f"{FA_URL}/synth", method="POST", headers={"Content-Type": "application/json"},
                                     data=json.dumps(payload).encode())
        with urllib.request.urlopen(req, timeout=180) as r:
            wav = r.read()
        speed = 1.0 / syn_config.length_scale if syn_config is not None else 1.0
        if abs(speed - 1.0) > 0.01:                              # this model has no speed control: change tempo
            p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-af",
                                f"atempo={speed:.3f}", "-f", "wav", "pipe:1"], input=wav, capture_output=True)
            if p.returncode != 0 or not p.stdout:
                raise RuntimeError("tempo change failed")
            wav = p.stdout
        with wave.open(io.BytesIO(wav)) as src:
            wf.setnchannels(src.getnchannels()); wf.setsampwidth(src.getsampwidth()); wf.setframerate(src.getframerate())
            wf.writeframes(src.readframes(src.getnframes()))


# language -> voice class that can speak from a reference recording
CLONE_ENGINES = {"fa": FaVoice}


def load_voice(name: str):
    """Load a voice (kept separate so tests can replace it). Voices: 'kokoro-<voice>' or 'fa-<n>'."""
    if name.startswith("fa-"):
        return FaVoice(name)
    if not name.startswith("kokoro-"):
        raise ValueError(f"Unknown voice engine for '{name}' (only kokoro-* and fa-* voices are supported)")
    return KokoroVoice(name[len("kokoro-"):])


class SynthConfig:
    def __init__(self, length_scale: float):
        self.length_scale = length_scale        # 1/speed


def synth_config(speed: float):
    return SynthConfig(length_scale=1.0 / speed)

voices: dict = {}
sem: asyncio.Semaphore
waiting = 0
inflight: dict[str, asyncio.Future] = {}
hits: dict[str, deque] = defaultdict(deque)
stats = {"synth": 0, "cache_hits": 0, "started": time.time()}


_voice_lock = threading.Lock()


def get_voice(name: str):
    """Return a loaded voice, loading it on first use and evicting the least recently used one."""
    with _voice_lock:
        if name in voices:
            voices[name] = voices.pop(name)             # mark as most recently used
            return voices[name]
        t = time.time()
        voices[name] = load_voice(name)
        log.info("loaded voice %s in %.1fs", name, time.time() - t)
        while len(voices) > MAX_LOADED:
            old = next((k for k in voices if k not in (DEFAULT_VOICE, name)), None)
            if old is None:
                break
            del voices[old]
            log.info("unloaded voice %s", old)
        return voices[name]


def _synthesize_wav(voice_name: str, text: str, speed: float, voice_obj=None) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        (voice_obj or get_voice(voice_name)).synthesize_wav(text, wf, syn_config=synth_config(speed))
    return buf.getvalue()


def _shift_pitch(wav: bytes, semitones: float) -> bytes:
    """Raise/lower pitch (and voice 'size') by resampling, then restore the original duration."""
    with wave.open(io.BytesIO(wav)) as wf:
        sr = wf.getframerate()
    f = 2 ** (semitones / 12)
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
                        "-af", f"asetrate={sr * f:.2f},aresample={sr},atempo={1 / f:.5f}", "-f", "wav", "pipe:1"],
                       input=wav, capture_output=True, check=False)
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError(f"pitch shift failed: {p.stderr.decode(errors='ignore')[:300]}")
    return p.stdout


def _encode(wav: bytes, fmt: str) -> bytes:
    if fmt == "wav":
        return wav
    args = ["-c:a", "libmp3lame", "-b:a", MP3_BITRATE, "-f", "mp3"] if fmt == "mp3" else \
           ["-c:a", "libopus", "-b:a", OPUS_BITRATE, "-f", "ogg"]
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", *args, "pipe:1"],
                       input=wav, capture_output=True, check=False)
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError(f"ffmpeg failed: {p.stderr.decode(errors='ignore')[:300]}")
    return p.stdout


# Raise this when the Farsi engine changes its sound: Farsi audio is then made again, older files stay on disk.
FA_CACHE_VERSION = "fa-v3"


def _cache_path(voice: str, text: str, speed: float, fmt: str, pitch: float = 0.0) -> Path:
    parts = [voice, text, round(speed, 2), fmt, MP3_BITRATE, OPUS_BITRATE] + ([round(pitch, 1)] if pitch else [])
    if voice.startswith(("fa-", "my-")):                # built-in and cloned voices of the Farsi engine
        parts.append(FA_CACHE_VERSION)
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    return CACHE_DIR / key[:2] / f"{key}.{fmt}"


def _cleanup_cache():
    files = [p for p in CACHE_DIR.rglob("*") if p.is_file() and not p.name.endswith(".tmp")]
    total = sum(p.stat().st_size for p in files)
    limit = CACHE_MAX_MB * 1024 * 1024
    if total <= limit:
        return
    files.sort(key=lambda p: p.stat().st_mtime)  # oldest used first
    for p in files:
        if total <= limit * 0.9:
            break
        total -= p.stat().st_size
        p.unlink(missing_ok=True)
    log.info("cache cleaned, now %.1f MB", total / 1e6)


async def _janitor():
    while True:
        await asyncio.sleep(600)
        try:
            await asyncio.to_thread(_cleanup_cache)
        except Exception as e:  # never crash the server over cleanup
            log.warning("cache cleanup failed: %s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global sem
    sem = asyncio.Semaphore(WORKERS)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if DEFAULT_VOICE not in VOICES:
        raise RuntimeError(f"DEFAULT_VOICE '{DEFAULT_VOICE}' is not in VOICES")
    get_voice(DEFAULT_VOICE)                            # others load on first use
    if DEFAULT_VOICE.startswith("kokoro-"):
        await asyncio.to_thread(_get_kokoro)            # warm up so the first request is not slow
    if not API_KEYS:
        log.warning("API_KEYS is empty: the service is open to anyone. Set it before going public.")
    task = asyncio.create_task(_janitor())
    yield
    task.cancel()

app = FastAPI(title="TTS service", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type", "X-API-Key"])

# ---------------------------------------------------------------- helpers
def client_id(request: Request) -> str:
    if TRUST_PROXY:
        ip = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if ip:
            return ip
    return request.client.host if request.client else "unknown"


LEGACY = customers.Customer(key_id="legacy", name="legacy", rate_per_min=0, monthly_chars=0)


SESSION_COOKIE = "nv_session"


def check_key(request: Request, x_api_key: Optional[str] = Header(default=None), key: Optional[str] = Query(default=None),
              nv_session: Optional[str] = Cookie(default=None)):
    """Returns the Customer for the key. Keys from API_KEYS (.env) are unmetered 'legacy/admin' keys;
    per-customer keys come from the database (python -m app.customers add ...).
    A logged-in web session (cookie) also works, for POST requests only."""
    k = x_api_key or key
    if not k and nv_session and request.method != "GET":
        c = accounts.customer_for_session(nv_session)
        if c is None:
            raise HTTPException(401, "نشست شما منقضی شده یا حساب غیرفعال است. دوباره وارد شوید.")
        return c
    if not API_KEYS and not k:
        return LEGACY                                   # auth disabled (local testing only)
    if k and k in API_KEYS:
        return LEGACY
    c = (customers.lookup(k) or accounts.customer_for_api_key(k)) if k else None
    if c is None:
        if k and customers.is_expired(k):
            raise HTTPException(401, f"API key expired. Contact {CONTACT_PHONE} to renew. | کلید منقضی شده است؛ برای تمدید با {CONTACT_PHONE} تماس بگیرید.")
        raise HTTPException(401, "Missing or wrong API key")
    return c


def rate_limit(cid: str, limit: int, contact: bool = False) -> float:
    """Takes one of this minute's turns (or answers 429). Returns its time stamp, to give the turn back."""
    now = time.time()
    q = hits[cid]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= limit:
        wait = max(1, int(60 - (now - q[0])) + 1)
        raise HTTPException(429, f"Too many requests: limit is {limit} new audio per minute. Try again in {wait} s. | "
                                 f"محدودیت: در هر دقیقه {limit} صدای جدید. {wait} ثانیه دیگر دوباره تلاش کنید."
                                 + (f" برای استفاده‌ی بیشتر با {CONTACT_PHONE} تماس بگیرید." if contact else ""),
                            headers={"Retry-After": str(wait)})
    q.append(now)
    return now


def clean_text(text: str, limit: int = 0) -> str:
    limit = limit or MAX_CHARS
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        raise HTTPException(422, "Text is empty")
    if len(text) > limit:
        raise HTTPException(413, f"Text is too long (max {limit} characters)")
    return text


class TTSRequest(BaseModel):
    text: str = Field(..., examples=["Welcome to Word Village!"])
    voice: Optional[str] = None
    speed: float = Field(1.0, ge=0.5, le=2.0)
    format: Literal["mp3", "ogg", "wav"] = "mp3"
    pitch: float = Field(0.0, ge=-8.0, le=8.0, description="semitones: + younger/smaller, - older/deeper")


def char_limit(cust) -> int:
    """Longest text per request. Free web accounts: capped at CUSTOMER_MAX_CHARS. Paid keys (made in /admin) use their
    own max_chars (0 = MAX_CHARS); admin (.env) keys use MAX_CHARS."""
    limit = (cust.max_chars or MAX_CHARS) if cust is not LEGACY else MAX_CHARS
    return min(limit, CUSTOMER_MAX_CHARS) if cust.free and CUSTOMER_MAX_CHARS > 0 else limit


async def make_audio(req: TTSRequest, request: Request, cust):
    try:
        text = clean_text(req.text, char_limit(cust))
    except HTTPException as e:
        if e.status_code == 413 and cust.free:
            e.detail += f" | برای متن بلندتر با {CONTACT_PHONE} تماس بگیرید."
        raise
    allowed = [v for v in cust.allowed_voices.split(",") if v] if cust is not LEGACY else []
    voice = req.voice or (DEFAULT_VOICE if not allowed or DEFAULT_VOICE in allowed else allowed[0])
    custom = None
    if voice.startswith("my-"):                         # the user's own cloned voice (private to the owner)
        got = accounts.get_voice(cust.owner_id, voice[3:])
        if got is None or got[0] not in CLONE_ENGINES:
            raise HTTPException(404, "Unknown voice. See /me/voices")
        custom = CLONE_ENGINES[got[0]](voice, got[2], got[1])
    elif voice not in VOICES:
        raise HTTPException(404, f"Unknown voice '{voice}'. See /voices")
    elif allowed and voice not in allowed:
        raise HTTPException(403, f"Your key cannot use voice '{voice}'")
    month = customers.month_now()
    if cust is not LEGACY and not customers.charge(cust, len(text), False):
        raise HTTPException(429, "Monthly character quota exceeded" + (
            f" | سهمیه‌ی ماهانه‌ی شما تمام شده است. برای استفاده‌ی بیشتر با {CONTACT_PHONE} تماس بگیرید." if cust.free else ""),
            headers={"Retry-After": "3600"})
    try:                                                # the quota is reserved above, so parallel requests cannot exceed it
        return await _deliver(req, request, cust, voice, text, custom)
    except BaseException:                               # refused or failed: no audio, so give the characters back
        if cust is not LEGACY:
            customers.refund(cust, len(text), month)
        raise


async def _deliver(req: TTSRequest, request: Request, cust, voice: str, text: str, custom):
    global waiting
    path = _cache_path(voice, text, req.speed, req.format, req.pitch)
    headers = {"Cache-Control": "public, max-age=2592000, immutable"}

    if path.exists():                                   # 1) cache hit: no CPU needed
        stats["cache_hits"] += 1
        os.utime(path)                                  # mark as recently used
        return FileResponse(path, media_type=MEDIA[req.format], headers={**headers, "X-Cache": "HIT"})

    key = path.name
    if key in inflight:                                 # 2) same text already being made: wait for it
        await asyncio.shield(inflight[key])
        return FileResponse(path, media_type=MEDIA[req.format], headers={**headers, "X-Cache": "WAIT"})

    if waiting >= MAX_QUEUE:                            # checked first: a "busy" answer must not use up a turn
        raise HTTPException(503, "Server is busy, try again shortly", headers={"Retry-After": "5"})
    if cust is LEGACY:                                  # 3) new synthesis
        turn_id = client_id(request)
        turn = rate_limit(turn_id, RATE_PER_MIN)
    else:
        limit = cust.rate_per_min                           # paid keys: the limit set in /admin
        if cust.free and MAX_SYNTH_PER_MIN > 0:             # free accounts: hard cap
            limit = min(limit, MAX_SYNTH_PER_MIN)
        turn_id = cust.key_id
        turn = rate_limit(turn_id, limit, contact=cust.free)

    fut = asyncio.get_running_loop().create_future()
    inflight[key] = fut
    waiting += 1
    try:
        async with sem:
            t = time.time()
            wav = await asyncio.to_thread(_synthesize_wav, voice, text, req.speed, custom)
            if req.pitch:
                wav = await asyncio.to_thread(_shift_pitch, wav, req.pitch)
            data = await asyncio.to_thread(_encode, wav, req.format)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)                           # atomic: never serve half-written files
            stats["synth"] += 1
            log.info("synth voice=%s chars=%d %.2fs", voice, len(text), time.time() - t)
        fut.set_result(True)
    except Exception as e:
        fut.set_exception(e)
        fut.exception()  # mark retrieved
        log.exception("synthesis failed")
        if turn in hits[turn_id]:                       # our failure: the user can try again right away
            hits[turn_id].remove(turn)
        raise HTTPException(500, "Could not make audio") from e
    finally:
        waiting -= 1
        inflight.pop(key, None)
    return FileResponse(path, media_type=MEDIA[req.format], headers={**headers, "X-Cache": "MISS"})

# ---------------------------------------------------------------- routes
_qa_use: dict = {}          # user id -> characters today (resets daily and on restart)
_qa_total = [0, 0]          # (day, characters) over all users


def _qa_check(body: "TTSRequest", request: Request, cust):
    """Extra limits for signed-in users of the Qatar AI Institute site: English voices only, daily character caps."""
    if _host(request) != QA_HOST or not cust.user_id:
        return
    voice = body.voice or DEFAULT_VOICE
    lang = _voice_lang(voice)
    if lang != "en":
        raise HTTPException(403, "Only the English voices are available on this site.")
    n = len(re.sub(r"\s+", " ", body.text or "").strip())
    day = int(time.time() // 86400)
    if _qa_total[0] != day:
        _qa_total[:] = [day, 0]
        _qa_use.clear()
    used = _qa_use.get(cust.user_id, 0)
    if used + n > QA_USER_DAILY_CHARS:
        raise HTTPException(429, f"Daily limit reached ({QA_USER_DAILY_CHARS} characters). Please try again tomorrow.",
                            headers={"Retry-After": "3600"})
    if _qa_total[1] + n > QA_GLOBAL_DAILY_CHARS:
        raise HTTPException(503, "The free service is at capacity for today. Please try again tomorrow.",
                            headers={"Retry-After": "3600"})
    _qa_use[cust.user_id] = used + n
    _qa_total[1] += n


@app.post("/tts")
async def tts_post(body: TTSRequest, request: Request, cust=Depends(check_key)):
    _qa_check(body, request, cust)
    resp = await make_audio(body, request, cust)
    if cust.user_id:                                    # web account: keep a short history
        accounts.add_history(cust.user_id, body.text, body.voice or DEFAULT_VOICE, body.speed, body.pitch,
                             body.format, len(body.text))
    return resp


@app.get("/tts")
async def tts_get(request: Request, text: str, cust=Depends(check_key), voice: Optional[str] = None,
                  speed: float = Query(1.0, ge=0.5, le=2.0),
                  format: Literal["mp3", "ogg", "wav"] = "mp3", pitch: float = Query(0.0, ge=-8.0, le=8.0)):
    return await make_audio(TTSRequest(text=text, voice=voice, speed=speed, format=format, pitch=pitch), request, cust)


def _voice_lang(v: str) -> str:
    return "en" if v.startswith("kokoro-") else v.split("-")[0]


@app.get("/voices")
async def list_voices(request: Request):
    """The public sites list English + Farsi voices (every voice still works by API)."""
    drop = "ar" if _host(request) == AR_HOST or _is_site_host(request) else ""
    vs = [v for v in VOICES if _voice_lang(v) != drop]
    if _host(request) == QA_HOST:                                # the Qatar AI Institute site offers the English voices
        vs = [v for v in VOICES if _voice_lang(v) == "en"]
    return {"default": DEFAULT_VOICE, "voices": vs, "free_chars": accounts.FREE_CHARS, "contact": CONTACT_PHONE,
            "info": {v: {"lang": _voice_lang(v), "gender": VOICE_GENDER.get(v, "unknown")} for v in vs}}


@app.get("/health")
async def health():
    return {"status": "ok", "voices": VOICES, "loaded": list(voices), "queue": waiting,
            "synthesized": stats["synth"], "cache_hits": stats["cache_hits"],
            "uptime_s": int(time.time() - stats["started"])}


NOINDEX = {"X-Robots-Tag": "noindex, nofollow"}


@app.get("/ui", include_in_schema=False)
def ui():
    return FileResponse(Path(__file__).parent / "ui.html", media_type="text/html", headers=NOINDEX)


QA_URL = os.getenv("QA_URL", "https://tts.ai2qatar.com").rstrip("/")          # the English site of Qatar AI Institute (sign in with Google, free plan)
QA_HOST = QA_URL.split("//", 1)[-1]
QA_USER_DAILY_CHARS = int(os.getenv("QA_USER_DAILY_CHARS", "1000"))            # characters per signed-in user per day on the Qatar AI Institute site
QA_GLOBAL_DAILY_CHARS = int(os.getenv("QA_GLOBAL_DAILY_CHARS", "30000"))      # all users of that site together, per day (protects the shared CPU)
SITE_URL = os.getenv("SITE_URL", "https://houshdan.ir").rstrip("/")
SITE_HOST = SITE_URL.split("//", 1)[-1]
AR_URL = os.getenv("AR_URL", "https://tts.farasa-iq.com").rstrip("/")      # the Arabic site (Google / Apple sign-in)
AR_HOST = AR_URL.split("//", 1)[-1]
_AR_HTML = None


def _host(request: Request) -> str:
    return (request.headers.get("host") or "").split(":")[0].lower()


def _is_site_host(request: Request) -> bool:
    return _host(request) in (SITE_HOST, AR_HOST, QA_HOST)


_SITE_PAGES: dict = {}


def _ar_page(name: str = "ar.html") -> str:
    """The Arabic page (ar.html) or its English version (en.html, built by scripts/gen_en.py); both reuse the stylesheet
    of the Farsi home page."""
    if name not in _SITE_PAGES:
        css = re.search(r"<style>(.*?)</style>", (WEB / "index.html").read_text(), re.S).group(1)
        _SITE_PAGES[name] = (WEB / name).read_text().replace("/*CSS*/", css)
    return _SITE_PAGES[name]


@app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
def robots(request: Request):
    if not _is_site_host(request):                      # other hostnames are not for search engines
        return Response("User-agent: *\nDisallow: /\n", media_type="text/plain")
    base = AR_URL if _host(request) == AR_HOST else QA_URL if _host(request) == QA_HOST else SITE_URL
    return Response("User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /ui\nDisallow: /auth/\nDisallow: /me/\n"
                    f"Disallow: /tts\nDisallow: /health\n\nSitemap: {base}/sitemap.xml\n", media_type="text/plain")


@app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
def sitemap(request: Request):
    def day(path): return time.strftime("%Y-%m-%d", time.gmtime(path.stat().st_mtime))
    if _host(request) == QA_HOST:
        urls = [(f"{QA_URL}/", day(WEB / "qa.html"), "1.0")]
    elif _host(request) == AR_HOST:
        urls = [(f"{AR_URL}/", day(WEB / "ar.html"), "1.0"), (f"{AR_URL}/en", day(WEB / "en.html"), "0.9")]
    else:
        urls = [(f"{SITE_URL}/", day(WEB / "home.html"), "1.0"), (f"{SITE_URL}/text-to-speech", day(WEB / "index.html"), "0.9")] + [
            (f"{SITE_URL}/{slug}", day(Path(pages.__file__)), "0.8") for slug in pages.PAGES]
    body = "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod><changefreq>monthly</changefreq><priority>{pr}</priority></url>\n"
                   for u, d, pr in urls)
    return Response('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    + body + '</urlset>\n', media_type="application/xml")


def _page_headers(request: Request, extra: Optional[dict] = None) -> dict:
    h = {"Cache-Control": "no-cache", **(extra or {})}
    if not _is_site_host(request):
        h["X-Robots-Tag"] = "noindex"
    return h


def _register_page(slug: str):
    @app.api_route(f"/{slug}", methods=["GET", "HEAD"], include_in_schema=False, name=f"page_{slug}")
    def info_page(request: Request):
        if _host(request) in (AR_HOST, QA_HOST):        # the Farsi guide pages belong to the Farsi site only
            raise HTTPException(404, "Not found")
        return Response(pages.render(slug, SITE_URL), media_type="text/html", headers=_page_headers(request))


for _slug in pages.PAGES:
    _register_page(_slug)


WEB = Path(__file__).parent / "web"
class CachedStatic(StaticFiles):
    """Static files (font, share image) with a 30-day browser cache."""
    def file_response(self, *args, **kwargs):
        r = super().file_response(*args, **kwargs)
        r.headers["Cache-Control"] = "public, max-age=2592000"
        return r


app.mount("/assets", CachedStatic(directory=WEB), name="assets")


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def root(request: Request):
    if _host(request) == QA_HOST:
        return FileResponse(WEB / "qa.html", media_type="text/html", headers=_page_headers(request))
    if _host(request) == AR_HOST:
        return HTMLResponse(_ar_page(), headers=_page_headers(request))
    return HTMLResponse(_ar_page("home.html"), headers=_page_headers(request))      # Houshdan home page


@app.api_route("/text-to-speech", methods=["GET", "HEAD"], include_in_schema=False)
def tts_tool_page(request: Request):
    """The Farsi text-to-speech tool (landing + studio); the home page links to it from the top tab."""
    if _host(request) in (AR_HOST, QA_HOST):
        raise HTTPException(404, "Not found")
    return FileResponse(WEB / "index.html", media_type="text/html", headers=_page_headers(request))


@app.api_route("/en", methods=["GET", "HEAD"], include_in_schema=False)
def english_page(request: Request):
    if _host(request) != AR_HOST:                       # the English site lives on the Farasa host only
        raise HTTPException(404, "Not found")
    return HTMLResponse(_ar_page("en.html"), headers=_page_headers(request))


# ---------------------------------------------------------------- course registration
class CourseRequest(BaseModel):
    name: str = Field(..., max_length=80)
    phone: str = Field(..., max_length=20)
    course: str = Field(..., max_length=20)
    level: str = "unsure"
    mode: str = "any"
    note: str = Field("", max_length=500)
    website: str = ""                                    # honeypot: real people leave it empty


_COURSE_KEYS = set(courses_mod.CHOICES)
_course_hits: dict[str, deque] = defaultdict(deque)


@app.post("/courses/register")
async def course_register(body: CourseRequest, request: Request):
    """Pre-registration for a course (no account needed). Stored for the admin page."""
    cid = client_id(request)
    if body.website.strip():                             # a bot filled the hidden field: pretend it worked
        return {"ok": True}
    now = time.time()
    q = _course_hits[cid]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= 5:
        raise HTTPException(429, "تعداد درخواست‌ها زیاد است؛ لطفاً بعداً دوباره تلاش کنید یا تماس بگیرید.", headers={"Retry-After": "3600"})
    name = re.sub(r"\s+", " ", body.name).strip()
    phone = body.phone.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")).replace(" ", "").replace("-", "")
    if phone.startswith("+98"):
        phone = "0" + phone[3:]
    elif phone.startswith("0098"):
        phone = "0" + phone[4:]
    if len(name) < 2:
        raise HTTPException(422, "نام را وارد کنید.")
    if not re.fullmatch(r"09\d{9}", phone):
        raise HTTPException(422, "شماره موبایل معتبر نیست (مثال: 09123456789).")
    if body.course not in _COURSE_KEYS:
        raise HTTPException(422, "دوره‌ی نامعتبر.")
    level = body.level if body.level in ("beginner", "advanced", "unsure") else "unsure"
    mode = body.mode if body.mode in ("inperson", "online", "any") else "any"
    q.append(now)
    rid = accounts.add_course_request(name, phone, body.course, level, mode, body.note.strip(), cid)
    log.info("course request #%s course=%s level=%s mode=%s", rid, body.course, level, mode)
    notify.send(f"هوشدان: درخواست ثبت‌نام جدید #{rid}",
                f"نام: {name}\nموبایل: {phone}\nدوره: {courses_mod.CHOICES[body.course]}\n"
                f"سطح: {level}\nبرگزاری: {mode}\nتوضیحات: {body.note.strip() or '-'}\n\nhttps://houshdan.ir/admin")
    return {"ok": True}


# ---------------------------------------------------------------- web accounts (SMS login)
class PhoneBody(BaseModel):
    phone: str = Field(..., max_length=40)


class VerifyBody(PhoneBody):
    code: str = Field(..., max_length=20)


def _me(user) -> dict:
    cust = customers.get_by_id(user[2])
    chars, reqs = customers.usage_month(user[2])
    return {"phone": user[1], "name": user[3] or user[1], "active": cust is not None, "plan": "رایگان",
            "month_chars": chars, "month_requests": reqs,
            "quota": cust.monthly_chars if cust else 0, "max_chars": char_limit(cust) if cust else 0}


@app.post("/auth/request-otp")
async def auth_request_otp(body: PhoneBody, request: Request):
    phone = accounts.normalize_phone(body.phone)
    if not phone:
        raise HTTPException(422, "شماره موبایل معتبر نیست. مثال: ۰۹۱۲۳۴۵۶۷۸۹")
    try:
        code = accounts.prepare_otp(phone, client_id(request))
    except accounts.AuthError as e:
        raise HTTPException(e.status, e.message)
    try:
        await asyncio.to_thread(accounts.send_sms, phone, code)
    except Exception:
        log.exception("sending the login SMS failed")
        accounts.drop_otp(phone)
        raise HTTPException(502, "ارسال پیامک ممکن نشد. کمی بعد دوباره تلاش کنید.")
    return {"ok": True, "ttl": accounts.OTP_TTL, "cooldown": accounts.OTP_COOLDOWN}


@app.post("/auth/verify")
async def auth_verify(body: VerifyBody, response: Response):
    phone = accounts.normalize_phone(body.phone)
    code = accounts.normalize_code(body.code)
    if not phone or not code:
        raise HTTPException(422, "شماره یا کد معتبر نیست.")
    try:
        accounts.check_otp(phone, code)
    except accounts.AuthError as e:
        raise HTTPException(e.status, e.message)
    token = accounts.login(phone)
    response.set_cookie(SESSION_COOKIE, token, max_age=accounts.SESSION_DAYS * 86400, httponly=True,
                        secure=COOKIE_SECURE, samesite="lax", path="/")
    return {"ok": True, **_me(accounts.session_user(token))}


class GoogleBody(BaseModel):
    credential: str = Field(..., max_length=4096)


class AppleBody(BaseModel):
    id_token: str = Field(..., max_length=4096)
    name: str = Field("", max_length=120)             # Apple sends the name only on the first approval


@app.get("/auth/config")
async def auth_config(request: Request):
    """Which social sign-in buttons the website should show (the client ids are public)."""
    if _host(request) == QA_HOST:                       # Qatar AI Institute: its own Google client, no Apple
        return {"google": qa_sso.QA_GOOGLE_CLIENT_ID, "apple": ""}
    return {"google": social.GOOGLE_CLIENT_ID, "apple": social.APPLE_CLIENT_ID}


async def _social_login(provider: str, verify, args: tuple, request: Request, response: Response):
    """Sign in through Farasa's own login (same account as farasa-iq.com)."""
    rate_limit("auth:" + client_id(request), 20)
    try:
        farasa_id, who = await asyncio.to_thread(verify, *args)
    except social.FarasaUnavailable as e:
        log.error("farasa sign-in unavailable: %s", e)
        raise HTTPException(502, "Sign-in service is unavailable. | خدمة تسجيل الدخول غير متاحة الآن. حاول لاحقاً.")
    except social.SocialError as e:
        log.warning("%s sign-in refused: %s", provider, e)
        raise HTTPException(401, "Sign-in failed. Please try again. | تعذّر تسجيل الدخول. حاول مرة أخرى.")
    session = accounts.login(f"farasa:{farasa_id}", who)
    response.set_cookie(SESSION_COOKIE, session, max_age=accounts.SESSION_DAYS * 86400, httponly=True,
                        secure=COOKIE_SECURE, samesite="lax", path="/")
    return {"ok": True, **_me(accounts.session_user(session))}


async def _qa_google_login(body: GoogleBody, request: Request, response: Response):
    """Sign-in for tts.ai2qatar.com: verified here against the ai2qatar Google client, separate from Farasa accounts."""
    rate_limit("auth:" + client_id(request), 20)
    try:
        acct, who = await asyncio.to_thread(qa_sso.login_google, body.credential)
    except qa_sso.QaSignInUnavailable as e:
        log.error("ai2qatar google sign-in unavailable: %s", e)
        raise HTTPException(502, "Sign-in is unavailable right now. Please try again later.")
    except qa_sso.QaSignInError as e:
        log.warning("ai2qatar google sign-in refused: %s", e)
        raise HTTPException(401, "Sign-in failed. Please try again.")
    session = accounts.login(acct, who)
    response.set_cookie(SESSION_COOKIE, session, max_age=accounts.SESSION_DAYS * 86400, httponly=True,
                        secure=COOKIE_SECURE, samesite="lax", path="/")
    return {"ok": True, **_me(accounts.session_user(session))}


@app.post("/auth/google")
async def auth_google(body: GoogleBody, request: Request, response: Response):
    if _host(request) == QA_HOST:
        return await _qa_google_login(body, request, response)
    return await _social_login("google", social.login_google, (body.credential,), request, response)


@app.post("/auth/apple")
async def auth_apple(body: AppleBody, request: Request, response: Response):
    if _host(request) == QA_HOST:
        raise HTTPException(404, "Not found")
    return await _social_login("apple", social.login_apple, (body.id_token, body.name), request, response)


@app.post("/auth/logout")
async def auth_logout(response: Response, nv_session: Optional[str] = Cookie(default=None)):
    if nv_session:
        accounts.logout(nv_session)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/auth/me")
async def auth_me(nv_session: Optional[str] = Cookie(default=None)):
    user = accounts.session_user(nv_session)
    if not user:
        raise HTTPException(401, "وارد نشده‌اید")
    return _me(user)


def _user_or_401(token):
    user = accounts.session_user(token)
    if not user:
        raise HTTPException(401, "وارد نشده‌اید")
    return user


@app.get("/me/api-key")
async def api_key_get(nv_session: Optional[str] = Cookie(default=None)):
    return accounts.api_key_info(_user_or_401(nv_session)[0])


@app.post("/me/api-key")
async def api_key_create(nv_session: Optional[str] = Cookie(default=None)):
    user = _user_or_401(nv_session)
    if customers.get_by_id(user[2]) is None:
        raise HTTPException(403, "حساب شما غیرفعال است.")
    return {"key": accounts.create_api_key(user[0]), **accounts.api_key_info(user[0])}


@app.post("/me/api-key/revoke")
async def api_key_revoke(nv_session: Optional[str] = Cookie(default=None)):
    accounts.revoke_api_key(_user_or_401(nv_session)[0])
    return {"exists": False}


MAX_REF_UPLOAD = 8 * 1024 * 1024
REF_MIN_SECS, REF_MAX_SECS = 3.0, 20.0


def _prepare_reference(raw: bytes) -> tuple[bytes, float]:
    """Any audio/video recording -> clean 24 kHz mono WAV (silence trimmed at both ends, first 20 s)."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "in.bin", Path(d) / "out.wav"
        src.write_bytes(raw)
        trim = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15"
        p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-vn", "-t", "40",
                            "-ac", "1", "-ar", "24000", "-af", f"{trim},areverse,{trim},areverse", "-t", str(REF_MAX_SECS),
                            str(dst)], capture_output=True)
        if p.returncode != 0 or not dst.exists() or dst.stat().st_size < 1000:
            raise ValueError("not an audio file")
        wav = dst.read_bytes()
    with wave.open(io.BytesIO(wav)) as w:
        secs = w.getnframes() / float(w.getframerate())
    return wav, secs


@app.get("/me/voices")
async def my_voices(nv_session: Optional[str] = Cookie(default=None)):
    user = _user_or_401(nv_session)
    return {"voices": accounts.list_voices(user[0], include_shared=True), "max": accounts.voice_limit(accounts.customer_for_session(nv_session)),
            "langs": list(CLONE_ENGINES), "min_secs": REF_MIN_SECS, "max_secs": REF_MAX_SECS}


@app.post("/me/voices")
async def my_voice_create(request: Request, name: str = Query(..., min_length=1, max_length=40), lang: str = "fa",
                          consent: int = 0, transcript: str = Query("", max_length=400),
                          nv_session: Optional[str] = Cookie(default=None)):
    """Body = the recording (any audio format a browser can record or a phone can export). Needs the owner's consent."""
    user = _user_or_401(nv_session)
    cust = accounts.customer_for_session(nv_session)
    if cust is None:
        raise HTTPException(403, "حساب شما غیرفعال است.")
    if consent != 1:
        raise HTTPException(422, "برای ساخت صدا باید تأیید کنید که صدای خودتان است یا اجازه‌ی صاحب صدا را دارید.")
    if lang not in CLONE_ENGINES:
        raise HTTPException(422, "این زبان هنوز برای ساخت صدا پشتیبانی نمی‌شود.")
    if len(accounts.list_voices(user[0])) >= accounts.voice_limit(cust):
        raise HTTPException(409, "به حداکثر تعداد صداهای مجاز رسیده‌اید. یکی را حذف کنید.")
    rate_limit(f"voice:{user[0]}", 5)
    if int(request.headers.get("content-length") or 0) > MAX_REF_UPLOAD:
        raise HTTPException(413, "فایل بیش از ۸ مگابایت است.")
    raw = await request.body()
    if not raw or len(raw) > MAX_REF_UPLOAD:
        raise HTTPException(413 if raw else 422, "فایل صوتی خالی یا بیش از حد بزرگ است.")
    try:
        wav, secs = await asyncio.to_thread(_prepare_reference, raw)
    except ValueError:
        raise HTTPException(422, "فایل صوتی معتبر نیست.")
    if secs < REF_MIN_SECS:
        raise HTTPException(422, f"ضبط خیلی کوتاه است؛ دست‌کم {int(REF_MIN_SECS)} ثانیه‌ی گفتار لازم است.")
    v = accounts.create_voice(user[0], name.strip(), lang, transcript.strip(), client_id(request), wav, round(secs, 1))
    log.info("cloned voice created user=%s lang=%s secs=%.1f", user[0], lang, secs)
    return v


@app.post("/me/voices/{vid}/delete")
async def my_voice_delete(vid: str, nv_session: Optional[str] = Cookie(default=None)):
    user = _user_or_401(nv_session)
    if not accounts.delete_voice(user[0], vid):
        raise HTTPException(404, "صدا پیدا نشد.")
    return {"ok": True}


@app.get("/me/history")
async def my_history(nv_session: Optional[str] = Cookie(default=None)):
    user = accounts.session_user(nv_session)
    if not user:
        raise HTTPException(401, "وارد نشده‌اید")
    return {"items": accounts.list_history(user[0])}


# ---------------------------------------------------------------- admin panel (admin key = API_KEYS in .env)
def check_admin(x_api_key: Optional[str] = Header(default=None)):
    if not API_KEYS or x_api_key not in API_KEYS:
        raise HTTPException(401, "Admin key required")


def _voices_ok(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    names = [x.strip() for x in v.split(",") if x.strip()]
    bad = [x for x in names if x not in VOICES]
    if bad:
        raise HTTPException(422, f"Unknown voice(s): {', '.join(bad)}")
    return ",".join(names)


def _expiry(v: Optional[str]) -> Optional[float]:
    """'YYYY-MM-DD' -> end of that day (UTC) as epoch; '' -> never (0)."""
    if v is None:
        return None
    if v == "":
        return 0.0
    try:
        return time.mktime(time.strptime(v, "%Y-%m-%d")) + 86399
    except ValueError:
        raise HTTPException(422, "expires must be YYYY-MM-DD or empty")


class NewCustomer(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    rate_per_min: int = Field(30, ge=1, le=1000)
    monthly_chars: int = Field(100000, ge=0)
    allowed_voices: str = ""                 # comma list, empty = all
    max_chars: int = Field(0, ge=0, le=5000)  # 0 = server default
    expires: str = ""                        # YYYY-MM-DD, empty = never
    note: str = Field("", max_length=300)


class EditCustomer(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=80)
    active: Optional[bool] = None
    rate_per_min: Optional[int] = Field(None, ge=1, le=1000)
    monthly_chars: Optional[int] = Field(None, ge=0)
    allowed_voices: Optional[str] = None
    max_chars: Optional[int] = Field(None, ge=0, le=5000)
    expires: Optional[str] = None
    note: Optional[str] = Field(None, max_length=300)


@app.get("/admin", include_in_schema=False)
def admin_page():
    return FileResponse(Path(__file__).parent / "admin.html", media_type="text/html", headers=NOINDEX)


@app.get("/admin/api/course-requests", dependencies=[Depends(check_admin)])
def admin_course_requests():
    return accounts.list_course_requests()


@app.post("/admin/api/course-requests/{rid}/handled", dependencies=[Depends(check_admin)])
def admin_course_request_handled(rid: int, handled: int = 1):
    if not accounts.set_course_request_handled(rid, bool(handled)):
        raise HTTPException(404, "Unknown request")
    return {"ok": True}


@app.get("/admin/api/signups", dependencies=[Depends(check_admin)])
def admin_signups():
    return accounts.list_signups()


@app.get("/admin/api/customers", dependencies=[Depends(check_admin)])
def admin_list():
    return {"month": customers.month_now(), "customers": customers.list_all()}


@app.post("/admin/api/customers", dependencies=[Depends(check_admin)])
def admin_create(body: NewCustomer):
    key = customers.create(body.name.strip(), body.rate_per_min, body.monthly_chars, _voices_ok(body.allowed_voices) or "",
                           body.max_chars, _expiry(body.expires) or 0.0, body.note.strip())
    return {"name": body.name, "key": key, "note": "Shown once. Save it now."}


@app.patch("/admin/api/customers/{key_id}", dependencies=[Depends(check_admin)])
def admin_edit(key_id: str, body: EditCustomer):
    f = body.model_dump()
    f["allowed_voices"], f["expires"] = _voices_ok(f["allowed_voices"]), _expiry(f["expires"])
    if not customers.update(key_id, **f):
        raise HTTPException(404, "Customer not found")
    return {"ok": True}
