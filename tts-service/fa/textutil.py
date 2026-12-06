"""Pure text helpers for the Farsi service (no torch needed, so they are unit-tested)."""
import re

# Words the pronunciation model gets wrong, written directly as phonemes (notation of the model:
# A=long a, a=short a, S=sh, C=ch, ;=zh, x, q, ?=glottal stop).
LEXICON = {"هوشدان": "huSdAn", "هوشدان‌ی": "huSdAn"}
_LEX_RE = re.compile("(" + "|".join(re.escape(k) for k in sorted(LEXICON, key=len, reverse=True)) + ")")
_SENT_RE = re.compile(r"(?<=[.!؟?!؛;])\s+|\n+")


def split_sentences(text: str) -> list[str]:
    """Sentences for separate synthesis (the model works on short chunks and G2P drops punctuation)."""
    return [s.strip() for s in _SENT_RE.split(text or "") if s and s.strip()]


def split_lexicon(sentence: str) -> list[tuple[str, str]]:
    """[('text', 'سلام'), ('ph', 'huSdAn'), ...]: words from LEXICON become ready-made phonemes."""
    out = []
    for part in _LEX_RE.split(sentence):
        if not part.strip():
            continue
        out.append(("ph", LEXICON[part]) if part in LEXICON else ("text", part.strip()))
    return out


def chunk_words(phonemes: str, count_tokens, budget: int = 16) -> list[str]:
    """Split a phoneme string at word boundaries so each piece has at most `budget` model tokens.
    (The model was trained on ~11-token utterances and runs away above ~20.)"""
    chunks, cur = [], []
    for w in phonemes.split():
        if cur and count_tokens(" ".join(cur + [w])) > budget:
            chunks.append(" ".join(cur))
            cur = []
        cur.append(w)
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def is_persian(text: str) -> bool:
    letters = re.findall(r"[A-Za-z؀-ۿ]", text or "")
    fa = [c for c in letters if c >= "؀"]
    return bool(letters) and len(fa) / len(letters) > 0.5
