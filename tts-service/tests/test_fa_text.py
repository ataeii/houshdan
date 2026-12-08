import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "fa"))
import numpy as np
from audioutil import tighten, voiced_seconds
from textutil import chunk_words, fix_phonemes, is_persian, split_lexicon, split_sentences


def test_sentences():
    assert split_sentences("سلام. حال شما چطور است؟ خوبم!") == ["سلام.", "حال شما چطور است؟", "خوبم!"]
    assert split_sentences("  \n ") == []


def test_brand_word_is_phonemes():
    assert split_lexicon("به نجواکده خوش آمدید") == [("text", "به"), ("ph", "najvAkade"), ("text", "خوش آمدید")]


def test_chunking_respects_budget():
    count = lambda s: len(s.split())          # one token per word
    ch = chunk_words(" ".join(f"w{i}" for i in range(40)), count, budget=16)
    assert all(count(c) <= 16 for c in ch) and " ".join(ch).split() == [f"w{i}" for i in range(40)]


def test_chunking_avoids_breaking_a_phrase():
    count = lambda s: len(s.split())
    assert chunk_words("xAne yek ?ijant bA huSe masnu?i", count, budget=5) == ["xAne yek ?ijant", "bA huSe masnu?i"]


def test_phoneme_fixes():
    assert fix_phonemes("mesleye yek") == "mesle yek"
    assert fix_phonemes("kenAreye daryA sA?atsAzi") == "kenAre daryA sAat sAzi"
    assert fix_phonemes("sA?at Cand ?ast sA?athA") == "sAat Cand ?ast sAathA"


def test_tighten_trims_silence():
    sr = 1000
    tone, quiet = np.full(500, 0.5, dtype=np.float32), np.zeros(1000, dtype=np.float32)
    out = tighten(np.concatenate([quiet, tone, quiet, tone, quiet]), sr)
    assert abs(len(out) / sr - 1.46) < 0.05 and abs(voiced_seconds(out, sr) - 1.0) < 0.05
    assert len(tighten(quiet, sr)) == 0


def test_language_detection():
    assert is_persian("به نجواکده خوش آمدید") and not is_persian("Welcome to Najvakadeh") and not is_persian("")
