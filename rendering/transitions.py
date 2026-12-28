"""Dynamic lighting and crossfades."""
from __future__ import annotations

import numpy as np

from config import CANVAS_H, CANVAS_W


def dynamic_light(color: np.ndarray, pos: np.ndarray, t: float) -> np.ndarray:
    """A soft light orbiting the portrait brightens nearby particles."""
    lx = CANVAS_W * (0.5 + 0.55 * np.cos(t * 0.8))
    ly = CANVAS_H * (0.45 + 0.35 * np.sin(t * 0.55))
    d2 = (pos[:, 0] - lx) ** 2 + (pos[:, 1] - ly) ** 2
    gain = 0.96 + 0.16 * np.exp(-d2 / (2 * 430.0 ** 2))
    return np.clip(color * gain[:, None], 0, 1).astype(np.float32)


def crossfade(a: np.ndarray, b: np.ndarray, amount: float) -> np.ndarray:
    amount = min(max(amount, 0.0), 1.0)
    return (a.astype(np.float32) * (1 - amount) + b.astype(np.float32) * amount).astype(np.uint8)
