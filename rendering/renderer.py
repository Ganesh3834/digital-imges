"""CPU particle renderer: NumPy sprite splatting with anti-aliasing."""
from __future__ import annotations

import cv2
import numpy as np

from config import CANVAS_H, CANVAS_W, Settings
from core.particle_engine import ParticleEngine
from effects.base import FrameState
from rendering import transitions
from rendering.glow import PostProcessor

SUB = 4           # sub-pixel positions per axis
RSTEP = 0.25      # radius quantisation in pixels
MAX_RADIUS = 72.0


class SpriteCache:
    """Pre-computed pixel offsets and coverage for dots and hearts."""

    def __init__(self) -> None:
        self._cache: dict = {}

    def get(self, rbin: int, sx: int, sy: int, kind: str = "dot"):
        key = (rbin, sx, sy, kind)
        if key not in self._cache:
            r = max(rbin * RSTEP, 0.5)
            ext = int(np.ceil(r + 1))
            yy, xx = np.mgrid[-ext:ext + 1, -ext:ext + 1].astype(np.float32)
            xx = xx - (sx + 0.5) / SUB + 0.5
            yy = yy - (sy + 0.5) / SUB + 0.5
            if kind == "heart":
                u, v = xx / r * 1.2, -yy / r * 1.2 + 0.15
                f = (u * u + v * v - 1) ** 3 - u * u * v ** 3
                cov = np.clip(0.5 - f * r * 0.9, 0, 1)
            else:
                cov = np.clip(r + 0.5 - np.hypot(xx, yy), 0, 1)
                if rbin * RSTEP < 0.5:
                    cov *= max(rbin * RSTEP, 0.1) / 0.5
            ys, xs = np.nonzero(cov > 0.02)
            self._cache[key] = (xs - ext, ys - ext, cov[ys, xs].astype(np.float32))
        return self._cache[key]


class Renderer:
    def __init__(self, engine: ParticleEngine, width: int, height: int) -> None:
        self.engine = engine
        self.width, self.height = width, height
        self.scale = width / CANVAS_W
        self.sprites = SpriteCache()
        self.post = PostProcessor(width, height)

    @property
    def settings(self) -> Settings:
        return self.engine.settings

    def _splat(self, buf, weight, pos, radius, color, alpha, kind="dot") -> None:
        """Accumulate premultiplied colour (buf, 3 x HW) and coverage (HW)."""
        w, h = self.width, self.height
        margin = MAX_RADIUS + 2
        ok = ((alpha > 0.01) & (pos[:, 0] > -margin) & (pos[:, 0] < w + margin)
              & (pos[:, 1] > -margin) & (pos[:, 1] < h + margin))
        if not ok.any():
            return
        pos, color, alpha = pos[ok], color[ok], alpha[ok]
        radius = np.clip(radius[ok], 0.1, MAX_RADIUS)
        base = np.floor(pos).astype(np.int32)
        sub = np.minimum(((pos - base) * SUB).astype(np.int32), SUB - 1)
        rbin = np.maximum(np.rint(radius / RSTEP).astype(np.int32), 1)
        big = rbin > 32  # quantise large sprites more coarsely
        rbin[big] = (rbin[big] // 4) * 4
        keys = rbin * SUB * SUB + sub[:, 1] * SUB + sub[:, 0]
        order = np.argsort(keys, kind="stable")
        uniq, starts = np.unique(keys[order], return_index=True)
        ends = np.append(starts[1:], len(order))

        idx_parts, a_parts, src_parts = [], [], []
        for key, i0, i1 in zip(uniq.tolist(), starts.tolist(), ends.tolist()):
            rb, rest = divmod(key, SUB * SUB)
            sy, sx = divmod(rest, SUB)
            ox, oy, cov = self.sprites.get(rb, sx, sy, kind)
            members = order[i0:i1]
            x = base[members, 0:1] + ox
            y = base[members, 1:2] + oy
            inside = (x >= 0) & (x < w) & (y >= 0) & (y < h)
            idx_parts.append((y * w + x)[inside])
            a_parts.append((alpha[members, None] * cov)[inside])
            src_parts.append(np.broadcast_to(members[:, None], x.shape)[inside])
        idx = np.concatenate(idx_parts)
        if idx.size == 0:
            return
        a = np.concatenate(a_parts)
        src = np.concatenate(src_parts)
        size = w * h
        weight += np.bincount(idx, a, size).astype(np.float32)
        for c in range(3):
            buf[c] += np.bincount(idx, a * color[src, c], size).astype(np.float32)

    def render(self, t: float) -> np.ndarray:
        """Return an H x W x 3 uint8 RGB frame at animation time t."""
        s = self.settings
        p = self.engine.p
        state: FrameState = self.engine.evaluate(t)
        pos = (state.pos * self.scale).astype(np.float32)
        radius = p.radius * state.size * self.scale
        color = transitions.dynamic_light(state.color, state.pos, t)
        if s.outlines:
            rim = np.clip(p.edge - 0.55, 0, 1)[:, None]
            color = np.clip(color + rim * (0.25 * max(state.glow - 1, 0)), 0, 1)

        size = self.width * self.height
        buf = np.zeros((3, size), np.float32)
        weight = np.zeros(size, np.float32)

        if s.trails:
            prev = self.engine.evaluate(max(t - 0.05, 0.0))
            prev_pos = (prev.pos * self.scale).astype(np.float32)
            speed = np.linalg.norm(pos - prev_pos, axis=1)
            moving = np.flatnonzero((speed > 2.0 * self.scale) & (speed < 500 * self.scale)
                                    & (state.alpha > 0.05))
            if len(moving) > 9000:
                moving = moving[::len(moving) // 9000 + 1]
            for back, fade in ((0.6, 0.35), (1.4, 0.18)):
                trail = pos[moving] + (prev_pos[moving] - pos[moving]) * back
                self._splat(buf, weight, trail, radius[moving] * 0.75, color[moving],
                            state.alpha[moving] * fade)

        self._splat(buf, weight, pos, radius, color, state.alpha)

        norm = np.maximum(weight, 1.0)
        frame = (buf / norm).T.reshape(self.height, self.width, 3).astype(np.float32)
        cover = np.minimum(weight, 1.0).reshape(self.height, self.width, 1)
        if tuple(s.background) != (0, 0, 0):
            frame += (1 - cover) * (np.array(s.background, np.float32) / 255.0)
        frame = np.ascontiguousarray(frame, np.float32)

        for spos, sradius, scolor, salpha, kind in state.sprites:
            sbuf = np.zeros((3, size), np.float32)
            sweight = np.zeros(size, np.float32)
            self._splat(sbuf, sweight, spos * self.scale, sradius * self.scale, scolor, salpha, kind)
            layer = (sbuf / np.maximum(sweight, 1.0)).T.reshape(self.height, self.width, 3)
            layer = np.ascontiguousarray(layer, np.float32)
            frame += layer + cv2.GaussianBlur(layer, (0, 0), 9 * self.scale + 1) * 1.2

        frame = self.post.apply(frame, state, s, t)
        return (np.clip(frame * state.fade, 0, 1) * 255 + 0.5).astype(np.uint8)
