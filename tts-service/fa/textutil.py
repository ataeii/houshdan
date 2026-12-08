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


# A pause right after these sounds broken: they belong to the next word. A final "e" is usually the ezafe (qeymate monAseb).
_NO_BREAK_AFTER = {"va", "bA", "dar", "tA", "az", "bar", "yek", "?in", "?An", "har"}
# Whole-word phoneme mistakes of the pronunciation model -> correct form.
PH_FIXES = {"mesleye": "mesle", "kenAreye": "kenAre"}
# Word beginnings the voice model says badly although the phonemes are right (first match wins).
# ساعت: no glottal stop; the compound «ساعت‌ساز» also needs to be read as two words.
PH_PREFIX_FIXES = (("sA?atsAz", "sAat sAz"), ("sA?at", "sAat"))


def _fix_word(word: str) -> str:
    word = PH_FIXES.get(word, word)
    for bad, good in PH_PREFIX_FIXES:
        if word.startswith(bad):
            return good + word[len(bad):]
    return word


def fix_phonemes(phonemes: str) -> str:
    return " ".join(_fix_word(w) for w in phonemes.split())


def _can_break(prev: str, nxt: str) -> bool:
    return not (prev.endswith("e") or prev in _NO_BREAK_AFTER) and nxt != "rA"


def chunk_words(phonemes: str, count_tokens, budget: int = 16) -> list[str]:
    """Split a phoneme string at word boundaries so each piece has at most `budget` model tokens, preferring
    places where a short pause sounds natural.
    (The model was trained on ~11-token utterances and runs away above ~20.)"""
    chunks, words = [], phonemes.split()
    while words:
        n = 1
        while n < len(words) and count_tokens(" ".join(words[:n + 1])) <= budget:
            n += 1
        if n < len(words):                              # must cut: take the last natural place, if not too early
            n = next((i for i in range(n, 0, -1) if _can_break(words[i - 1], words[i])
                      and count_tokens(" ".join(words[:i])) >= budget // 4), n)
        chunks.append(" ".join(words[:n]))
        words = words[n:]
    return chunks


def is_persian(text: str) -> bool:
    letters = re.findall(r"[A-Za-z؀-ۿ]", text or "")
    fa = [c for c in letters if c >= "؀"]
    return bool(letters) and len(fa) / len(letters) > 0.5
