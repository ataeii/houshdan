import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "fa"))
from textutil import chunk_words, is_persian, split_lexicon, split_sentences


def test_sentences():
    assert split_sentences("سلام. حال شما چطور است؟ خوبم!") == ["سلام.", "حال شما چطور است؟", "خوبم!"]
    assert split_sentences("  \n ") == []


def test_brand_word_is_phonemes():
    assert split_lexicon("به نجواکده خوش آمدید") == [("text", "به"), ("ph", "najvAkade"), ("text", "خوش آمدید")]


def test_chunking_respects_budget():
    count = lambda s: len(s.split())          # one token per word
    ch = chunk_words(" ".join(f"w{i}" for i in range(40)), count, budget=16)
    assert all(count(c) <= 16 for c in ch) and " ".join(ch).split() == [f"w{i}" for i in range(40)]


def test_language_detection():
    assert is_persian("به نجواکده خوش آمدید") and not is_persian("Welcome to Najvakadeh") and not is_persian("")
