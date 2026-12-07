"""Farsi TTS microservice (Pocket-TTS Farsi v2 + GE2PE pronunciation). Only the main TTS service talks to it.
POST /synth {text, voice} -> audio/wav (24 kHz mono).  GET /health."""
import base64, hashlib, io, logging, os, re, sys, tempfile, threading, time, wave
from collections import OrderedDict
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from audioutil import tighten, voiced_seconds
from textutil import chunk_words, fix_phonemes, split_lexicon, split_sentences

MODELS = Path(os.getenv("MODELS_DIR", "/opt/models"))
TTS_DIR, G2P_DIR = MODELS / "pocket-tts-farsi-v2", MODELS / "ge2pe"
EXTRA_VOICES = Path(os.getenv("FA_VOICES_DIR", "/fa-voices"))        # optional: your own prompt clips
VOICES = dict(p.split("=", 1) for p in os.getenv(
    "FA_VOICES", "fa-1=prompt_short_sentence.wav,fa-2=prompt_news_paragraph.wav,fa-3=prompt_hello.wav").split(","))
# Voices whose prompt clip is mostly silence: cut the silence first, or they drop words and pause a lot.
TRIM_PROMPTS = os.getenv("FA_TRIM_PROMPTS", "fa-3").split(",")
MAX_CHARS = int(os.getenv("FA_MAX_CHARS", "1500"))
MIN_VOICED_PER_TOKEN = 0.11          # seconds of sound per token; less means words are missing
torch.set_num_threads(int(os.getenv("FA_THREADS", "2")))
log = logging.getLogger("tts-fa")
logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")

sys.path.insert(0, str(TTS_DIR))
from normalize_fa import normalize_for_model            # shipped with the model
from transformers import AutoTokenizer, T5ForConditionalGeneration
from pocket_tts import TTSModel
import sentencepiece as spm

_TO_PH = str.maketrans({"/": "a", "a": "A", "@": "?", "$": "S", "c": "C"})
_lock = threading.Lock()
S: dict = {}


def load():
    t = time.time()
    S["tok"] = AutoTokenizer.from_pretrained(str(G2P_DIR))
    S["g2p"] = T5ForConditionalGeneration.from_pretrained(str(G2P_DIR)).eval()
    S["sp"] = spm.SentencePieceProcessor(model_file=str(TTS_DIR / "tokenizer_ph.model"))
    S["tts"] = TTSModel.load_model(config=str(TTS_DIR / "model.yaml"))
    S["state"] = {}
    for name, f in VOICES.items():
        p = EXTRA_VOICES / f
        p = p if p.exists() else TTS_DIR / "samples" / f
        S["state"][name] = trimmed_state(p) if name in TRIM_PROMPTS else S["tts"].get_state_for_audio_prompt(str(p))
    log.info("loaded in %.1fs, voices=%s", time.time() - t, list(VOICES))


def trimmed_state(path: Path):
    """Voice state of a prompt clip with its silence removed."""
    a, sr = sf.read(str(path), dtype="float32")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "prompt.wav"
        sf.write(str(p), tighten(a if a.ndim == 1 else a.mean(1), sr), sr, subtype="PCM_16")
        return S["tts"].get_state_for_audio_prompt(str(p))


def phonemise(text: str) -> str:
    text = normalize_for_model(text).replace("؟", "").replace("?", "")
    if not text.strip():
        return ""
    enc = S["tok"]([text], add_special_tokens=False, return_tensors="pt")
    with torch.no_grad():
        out = S["g2p"].generate(**enc, num_beams=5, max_length=512, early_stopping=True)
    return fix_phonemes(S["tok"].batch_decode(out, skip_special_tokens=True)[0].strip().translate(_TO_PH).replace("1", ""))


def count_tokens(ph: str) -> int:
    return len(S["sp"].encode(ph))


def speak(state, ph: str, split: bool = True) -> np.ndarray:
    """Audio for one chunk. The model sometimes never ends, or returns (almost) silence: retry, then try halves."""
    sr, tok = S["tts"].sample_rate, count_tokens(ph)
    cap, tries = tok / 3.0 + 2.0, []
    for _ in range(3):
        raw = S["tts"].generate_audio(state, ph).numpy().reshape(-1)
        a = tighten(raw, sr)
        ended, voiced = len(raw) / sr <= cap, voiced_seconds(a, sr)
        if ended and voiced >= MIN_VOICED_PER_TOKEN * tok:
            return a
        tries.append((ended, voiced, a))
    words = ph.split()
    log.warning("bad audio after 3 tries (%d tokens), %s", tok, "splitting" if split and len(words) > 1 else "keeping the best")
    if split and len(words) > 1:
        mid = len(words) // 2
        return np.concatenate([speak(state, " ".join(words[:mid]), False), speak(state, " ".join(words[mid:]), False)])
    return max(tries, key=lambda t: t[:2])[2]


_ref_states: "OrderedDict[str, object]" = OrderedDict()      # sha256 of the recording -> voice state (small LRU)


def ref_state(wav: bytes):
    h = hashlib.sha256(wav).hexdigest()
    if h in _ref_states:
        _ref_states.move_to_end(h)
        return _ref_states[h]
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "ref.wav"
        p.write_bytes(wav)
        st = S["tts"].get_state_for_audio_prompt(str(p))
    _ref_states[h] = st
    while len(_ref_states) > 8:
        _ref_states.popitem(last=False)
    return st


def synth(text: str, voice: str, ref: bytes = b"") -> bytes:
    sr = S["tts"].sample_rate
    state = ref_state(ref) if ref else S["state"][voice]
    parts = []
    for sent in split_sentences(text):
        phs = []
        for kind, v in split_lexicon(sent):
            phs.append(v if kind == "ph" else phonemise(v))
        ph = " ".join(p for p in phs if p).strip()
        if not ph:
            continue
        for chunk in chunk_words(ph, count_tokens):
            parts += [speak(state, chunk), np.zeros(int(0.08 * sr), dtype=np.float32)]
        parts.append(np.zeros(int(0.2 * sr), dtype=np.float32))
    if not parts:
        raise ValueError("nothing to say")
    pcm = (np.clip(np.concatenate(parts), -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(pcm.tobytes())
    return buf.getvalue()


app = FastAPI(title="TTS Farsi")


@app.on_event("startup")
def _startup():
    load()


class Req(BaseModel):
    text: str
    voice: str = "fa-1"
    ref_b64: str = ""                       # a short recording (WAV): speak in that voice instead of a built-in one


@app.post("/synth")
def synth_route(r: Req):
    ref = b""
    if r.ref_b64:
        try:
            ref = base64.b64decode(r.ref_b64, validate=True)
        except Exception:
            raise HTTPException(422, "bad reference audio")
        if not 1000 < len(ref) < 4_000_000:
            raise HTTPException(422, "bad reference audio")
    elif r.voice not in VOICES:
        raise HTTPException(404, "unknown voice")
    text = re.sub(r"\s+", " ", r.text).strip()
    if not text or len(text) > MAX_CHARS:
        raise HTTPException(422, "bad text length")
    with _lock:                                          # one synthesis at a time (shared small server)
        t = time.time()
        try:
            wav = synth(text, r.voice, ref)
        except ValueError as e:
            raise HTTPException(422, str(e))
        log.info("synth voice=%s chars=%d %.2fs", r.voice, len(text), time.time() - t)
    return Response(wav, media_type="audio/wav")


@app.get("/health")
def health():
    return {"status": "ok" if S else "loading", "voices": list(VOICES)}
