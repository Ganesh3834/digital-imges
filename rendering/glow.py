"""Cinematic post processing: bloom, rays, flare, grading, vignette."""
from __future__ import annotations

import cv2
import numpy as np

from config import CANVAS_H, Settings
from effects.base import FrameState


class PostProcessor:
    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
        d = ((xx / width - 0.5) / 0.75) ** 2 + ((yy / height - 0.5) / 0.68) ** 2
        self.vignette = (1.0 - 0.38 * np.clip(d - 0.12, 0, 1))[..., None].astype(np.float32)
        self.qw, self.qh = max(width // 4, 8), max(height // 4, 8)
        qy, qx = np.mgrid[0:self.qh, 0:self.qw].astype(np.float32)
        self.qx, self.qy = qx / self.qw, qy / self.qw  # square units

    def apply(self, frame: np.ndarray, state: FrameState, s: Settings, t: float) -> np.ndarray:
        small = cv2.resize(frame, (self.qw, self.qh), interpolation=cv2.INTER_AREA)
        bg = np.array(s.background, np.float32) / 255.0
        small = np.clip(small - bg, 0, 1).astype(np.float32)
        unit = self.qw / 270.0
        near = cv2.GaussianBlur(small, (0, 0), 2.0 * unit)
        wide = cv2.GaussianBlur(small, (0, 0), 11.0 * unit)
        light = (near * near * 0.20 + wide * wide * 0.22 + wide * 0.06) * (s.glow * state.glow)
        if s.light_rays and state.rays > 0.01:
            light += self._rays(small, t) * (0.20 * state.rays)
        if s.lens_flare and state.flare > 0.01:
            light += self._flare(t) * state.flare
        light = cv2.resize(light, (self.w, self.h), interpolation=cv2.INTER_LINEAR)
        # screen blend keeps highlights from clipping
        frame = 1.0 - (1.0 - np.clip(frame, 0, 1)) * (1.0 - np.clip(light, 0, 1))

        if state.scan_y is not None:
            self._scan_line(frame, state.scan_y)
        if s.dust:
            self._dust(frame, t)
        if s.chromatic:
            shift = max(1, int(round(self.w / 720)))
            frame[:, shift:, 0] = frame[:, :-shift, 0] * 0.6 + frame[:, shift:, 0] * 0.4
            frame[:, :-shift, 2] = frame[:, shift:, 2] * 0.6 + frame[:, :-shift, 2] * 0.4
        # gentle filmic grade
        frame = np.clip(frame, 0, 1)
        frame = frame + 0.10 * frame * (1 - frame) * (2 * frame - 1)
        if s.vignette:
            frame = frame * self.vignette
        return frame

    def _rays(self, small: np.ndarray, t: float) -> np.ndarray:
        bright = np.clip(small - 0.35, 0, 1)
        centre = (self.qw * (0.5 + 0.25 * np.sin(t * 0.5)), self.qh * 0.18)
        acc = bright.copy()
        for i in range(1, 9):
            m = cv2.getRotationMatrix2D(centre, 0, 1 + i * 0.045)
            acc += cv2.warpAffine(bright, m, (self.qw, self.qh)) * (1 - i / 10)
        return acc.astype(np.float32) / 4.0

    def _flare(self, t: float) -> np.ndarray:
        aspect = self.qh / self.qw
        cx, cy = 0.18 + 0.12 * np.sin(t * 0.7), 0.22 * aspect
        out = np.zeros((self.qh, self.qw, 3), np.float32)
        ghosts = ((0.0, 0.07, (1.0, 0.75, 0.9), 0.8), (0.45, 0.05, (0.4, 0.6, 1.0), 0.22),
                  (0.8, 0.09, (1.0, 0.35, 0.7), 0.16), (1.35, 0.13, (0.35, 0.9, 1.0), 0.12))
        for k, radius, color, power in ghosts:
            x = cx + (0.5 - cx) * 2 * k
            y = cy + (0.5 * aspect - cy) * 2 * k
            blob = np.exp(-((self.qx - x) ** 2 + (self.qy - y) ** 2) / radius ** 2) * power
            out += blob[..., None] * np.array(color, np.float32)
        streak = np.exp(-((self.qy - cy) / 0.006) ** 2) * np.exp(-((self.qx - cx) / 0.45) ** 2)
        out += streak[..., None] * np.array((0.45, 0.5, 1.0), np.float32) * 0.6
        return out

    def _scan_line(self, frame: np.ndarray, scan_y: float) -> None:
        y = scan_y * self.h / CANVAS_H
        half = max(6, self.h // 60)
        y0, y1 = max(0, int(y) - half), min(self.h, int(y) + half)
        if y1 <= y0:
            return
        d = np.arange(y0, y1, dtype=np.float32) - y
        profile = np.exp(-(d / (half * 0.28)) ** 2) * 0.16 + np.exp(-(d / 1.5) ** 2) * 0.45
        frame[y0:y1] += profile[:, None, None] * np.array((0.1, 0.9, 1.0), np.float32)

    def _dust(self, frame: np.ndarray, t: float) -> None:
        rng = np.random.default_rng(5)
        seed = rng.random((90, 4))
        for x, y, z, phase in seed:
            px = int(((x + 0.012 * np.sin(t + phase * 9)) % 1) * self.w)
            py = int(((y - t * 0.006 * (0.3 + z)) % 1) * self.h)
            a = 0.12 + 0.3 * max(0.0, np.sin(t * 1.7 + phase * 30))
            radius = max(1, int((1 + 2.2 * z) * self.w / 1080))
            color = (a, a * 0.6, a * 0.9) if phase < 0.5 else (a * 0.6, a * 0.8, a)
            x0, y0 = max(px - radius, 0), max(py - radius, 0)
            frame[y0:py + radius, x0:px + radius] += np.array(color, np.float32)
