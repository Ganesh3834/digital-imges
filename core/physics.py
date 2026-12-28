"""Vectorised easing curves and motion helpers. All stateless: f(time)."""
from __future__ import annotations

import numpy as np

from config import CANVAS_H, CANVAS_W

CENTER = np.array([CANVAS_W / 2, CANVAS_H / 2], np.float32)


def clamp01(x):
    return np.clip(x, 0.0, 1.0)


def smooth(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def ease_in_out(x):
    x = clamp01(x)
    return np.where(x < 0.5, 4 * x ** 3, 1 - (-2 * x + 2) ** 3 / 2)


def ease_out(x):
    return 1 - (1 - clamp01(x)) ** 3


def staggered(progress: float, delay: np.ndarray, spread: float = 0.45) -> np.ndarray:
    """Per-particle progress so particles do not all move at once."""
    return clamp01((progress - delay * spread) / (1.0 - spread))


def drift(seed: np.ndarray, t: float) -> np.ndarray:
    """Slowly floating random positions covering the whole canvas."""
    out = np.empty((len(seed), 2), np.float32)
    out[:, 0] = seed[:, 0] * CANVAS_W * 1.2 - CANVAS_W * 0.1
    out[:, 1] = seed[:, 1] * CANVAS_H * 1.1 - CANVAS_H * 0.05
    out[:, 0] += np.sin(t * (0.3 + seed[:, 2]) + seed[:, 3] * 6.28) * 40
    out[:, 1] += np.cos(t * (0.2 + seed[:, 3]) + seed[:, 2] * 6.28) * 40 - t * 12 * seed[:, 2]
    return out


def swirl(pos: np.ndarray, angle: np.ndarray, centre=CENTER) -> np.ndarray:
    d = pos - centre
    c, s = np.cos(angle), np.sin(angle)
    out = np.empty_like(pos)
    out[:, 0] = d[:, 0] * c - d[:, 1] * s
    out[:, 1] = d[:, 0] * s + d[:, 1] * c
    return out + centre
