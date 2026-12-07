"""Audio helpers for the Farsi service (numpy only, so they are unit-tested)."""
import numpy as np

SILENCE_RMS = 0.01
FRAME = 0.02                                            # seconds


def _loud_frames(a: np.ndarray, sr: int) -> tuple[np.ndarray, int]:
    n = int(FRAME * sr)
    return np.array([np.sqrt(np.mean(a[i:i + n] ** 2)) > SILENCE_RMS for i in range(0, len(a), n)], dtype=bool), n


def voiced_seconds(a: np.ndarray, sr: int) -> float:
    return float(_loud_frames(a, sr)[0].sum()) * FRAME


def tighten(a: np.ndarray, sr: int, pad: float = 0.08, max_gap: float = 0.3) -> np.ndarray:
    """Cut the silence before and after the speech (keeping `pad`) and shorten inner silences to `max_gap`."""
    loud, n = _loud_frames(a, sr)
    idx = np.flatnonzero(loud)
    if not len(idx):
        return a[:0]
    p, half = round(pad / FRAME), round(max_gap / FRAME / 2)
    keep = np.zeros(len(loud), dtype=bool)
    keep[max(idx[0] - p, 0):idx[-1] + p + 1] = True
    for left, right in zip(idx[:-1], idx[1:]):
        if right - left - 1 > 2 * half:
            keep[left + 1 + half:right - half] = False
    return a[np.repeat(keep, n)[:len(a)]]
