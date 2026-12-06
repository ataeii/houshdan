"""Arabic TTS microservice (Habibi-TTS, F5-TTS based): Modern Standard Arabic + Iraqi. Only the main TTS service talks to it.
POST /synth {text, voice | ref_b64+ref_text+dialect} -> audio/wav (24 kHz mono).  GET /health.
One model is kept in RAM at a time and dropped after AR_IDLE_SECS without use (small shared server)."""
import base64, io, logging, os, re, tempfile, threading, time, wave
from importlib.resources import files
from pathlib import Path

import numpy as np
import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

torch.set_num_threads(int(os.getenv("AR_THREADS", "2")))
NFE = int(os.getenv("AR_NFE", "24"))
IDLE = int(os.getenv("AR_IDLE_SECS", "300"))
MAX_CHARS = int(os.getenv("AR_MAX_CHARS", "600"))
log = logging.getLogger("tts-ar")
logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")

from f5_tts.infer.utils_infer import load_model, load_vocoder, preprocess_ref_audio_text
from habibi_tts.infer.utils_infer import infer_process
from hydra.utils import get_class
from omegaconf import OmegaConf
from huggingface_hub import hf_hub_download

import f5_tts.infer.utils_infer as _f5u


def _stream_checkpoint(model, ckpt_path, device, dtype=None, use_ema=True):
    """Copy the weights tensor by tensor from the memory-mapped file. The stock loader reads the whole 1.3 GB file into RAM
    next to the model (about 2.7 GB peak), which does not fit this small server."""
    from safetensors import safe_open
    sd = model.state_dict()
    with safe_open(ckpt_path, "pt", device="cpu") as f:
        for k in f.keys():
            name = k.replace("ema_model.", "")
            if name in ("initted", "step") or name not in sd or name.startswith("mel_spec."):
                continue
            sd[name].copy_(f.get_tensor(k))
    return model.to(device)


_f5u.load_checkpoint = _stream_checkpoint
ASSETS = Path(str(files("habibi_tts").joinpath("assets")))
STEP = {"MSA": 200000, "IRQ": 100000}
# built-in voices: dialect, reference clip shipped with Habibi-TTS, and its exact transcript (required by the model)
VOICES = {
    "ar-msa": ("MSA", "MSA.mp3", "كان اللعيب حاضرًا في العديد من الأنشطة والفعاليات المرتبطة بكأس العالم، مما سمح للجماهير بالتفاعل معه والتقاط الصور التذكارية."),
    "ar-iraqi": ("IRQ", "IRQ.wav", "يعني ااا ما نقدر ناخذ وقت أكثر، ااا لأنه شروط كلش يحتاجلها وقت."),
}
_lock = threading.Lock()
S: dict = {"dialect": None, "model": None, "last": 0.0}
_refs: dict = {}


def _vocoder():
    if "voc" not in S:
        S["voc"] = load_vocoder(vocoder_name="vocos", is_local=False, device="cpu")
    return S["voc"]


def _model(dialect: str):
    if S["dialect"] != dialect:
        S["model"] = None                                  # free the other model first
        import gc; gc.collect()
        t = time.time()
        cfg = OmegaConf.load(str(files("f5_tts").joinpath("configs/F5TTS_v1_Base.yaml")))
        ck = hf_hub_download("SWivid/Habibi-TTS", f"Specialized/{dialect}/model_{STEP[dialect]}.safetensors")
        vo = hf_hub_download("SWivid/Habibi-TTS", f"Specialized/{dialect}/vocab.txt")
        S["model"] = load_model(get_class(f"f5_tts.model.{cfg.model.backbone}"), cfg.model.arch, ck,
                                mel_spec_type="vocos", vocab_file=vo, device="cpu")
        S["dialect"] = dialect
        log.info("loaded %s in %.1fs", dialect, time.time() - t)
    S["last"] = time.time()
    return S["model"]


def _ref(key: str, audio_path: str, text: str):
    if key not in _refs:
        _refs[key] = preprocess_ref_audio_text(audio_path, text, show_info=lambda *_: None)
    return _refs[key]


def synth(text: str, dialect: str, ref_audio: str, ref_text: str, key: str, speed: float = 1.0) -> bytes:
    ra, rt = _ref(key, ref_audio, ref_text)
    wav, sr, _ = infer_process(ra, rt, text, _model(dialect), _vocoder(), mel_spec_type="vocos", nfe_step=NFE,
                               speed=speed, device="cpu", dialect_id=None, show_info=lambda *_: None, progress=None)
    pcm = (np.clip(np.asarray(wav, dtype=np.float32), -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _reaper():
    while True:
        time.sleep(30)
        if S["model"] is not None and time.time() - S["last"] > IDLE and _lock.acquire(blocking=False):
            try:
                S["model"], S["dialect"] = None, None
                import gc; gc.collect()
                log.info("model unloaded (idle)")
            finally:
                _lock.release()


app = FastAPI(title="TTS Arabic")


@app.on_event("startup")
def _startup():
    threading.Thread(target=_reaper, daemon=True).start()


class Req(BaseModel):
    text: str
    voice: str = "ar-msa"
    speed: float = 1.0
    ref_b64: str = ""                       # a short recording (WAV): speak in that voice instead of a built-in one
    ref_text: str = ""                      # what is said in that recording (the model needs it)
    dialect: str = "MSA"                    # which model to use for a recording: MSA | IRQ


@app.post("/synth")
def synth_route(r: Req):
    text = re.sub(r"\s+", " ", r.text).strip()
    if not text or len(text) > MAX_CHARS:
        raise HTTPException(422, "bad text length")
    if r.ref_b64:
        try:
            raw = base64.b64decode(r.ref_b64, validate=True)
        except Exception:
            raise HTTPException(422, "bad reference audio")
        if not 1000 < len(raw) < 4_000_000 or not r.ref_text.strip() or r.dialect not in STEP:
            raise HTTPException(422, "bad reference audio or transcript")
        import hashlib
        key = hashlib.sha256(raw + r.ref_text.encode()).hexdigest()
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False); tmp.write(raw); tmp.close()
        args = (text, r.dialect, tmp.name, r.ref_text.strip(), key)
    elif r.voice in VOICES:
        d, f, t = VOICES[r.voice]
        tmp = None
        args = (text, d, str(ASSETS / f), t, r.voice)
    else:
        raise HTTPException(404, "unknown voice")
    try:
        with _lock:
            t0 = time.time()
            wav = synth(*args, speed=min(max(r.speed, 0.5), 2.0))
            log.info("synth voice=%s chars=%d %.1fs", r.voice, len(text), time.time() - t0)
    finally:
        if tmp:
            Path(tmp.name).unlink(missing_ok=True)
    return Response(wav, media_type="audio/wav")


@app.get("/health")
def health():
    return {"status": "ok", "voices": list(VOICES), "loaded": S["dialect"]}
