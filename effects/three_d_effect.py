"""Pseudo-3D camera rotation, zoom and parallax."""
from __future__ import annotations

import numpy as np

from core import physics
from effects.base import Effect, FrameState


class ThreeDEffect(Effect):
    def __init__(self, yaw: float = 0.22, zoom: float = 0.07, depth_scale: float = 1.7) -> None:
        self.yaw, self.zoom, self.depth_scale = yaw, zoom, depth_scale

    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        env = float(physics.smooth(progress * 3))
        state.yaw += float(np.sin(t * 1.15)) * self.yaw * env
        state.pitch += float(np.sin(t * 0.8 + 1.0)) * self.yaw * 0.25 * env
        state.zoom *= 1 + self.zoom * float(physics.smooth(progress))
        state.z = state.z * (1 + (self.depth_scale - 1) * env)
        # depth of field: far dots get larger and softer
        far = np.clip(-p.depth, 0, 1) * env
        state.size = (state.size * (1 + far * 0.25)).astype(np.float32)
        state.alpha = (state.alpha * (1 - far * 0.3)).astype(np.float32)
