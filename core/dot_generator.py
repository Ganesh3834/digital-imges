"""Turns a processed photograph into a set of particles."""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from config import CANVAS_H, CANVAS_W, Settings
from core.depth_engine import DepthEngine
from core.image_processor import ProcessedImage


@dataclass
class ParticleSet:
    home: np.ndarray    # N x 2 canvas position
    color: np.ndarray   # N x 3 RGB 0..1
    radius: np.ndarray  # N
    depth: np.ndarray   # N, -1..1
    edge: np.ndarray    # N, 0..1
    seed: np.ndarray    # N x 4 uniform random

    def __len__(self) -> int:
        return len(self.radius)


class DotGenerator:
    def __init__(self) -> None:
        self.depth_engine = DepthEngine()

    def generate(self, image: ProcessedImage, settings: Settings) -> ParticleSet:
        rng = np.random.default_rng(7)
        h, w = image.rgb.shape[:2]
        fit = min(CANVAS_W / w, CANVAS_H / h)
        dw, dh = w * fit, h * fit
        ox, oy = (CANVAS_W - dw) / 2, (CANVAS_H - dh) / 2

        target = settings.density
        size_mul = 1.0
        if settings.style == "Large Artistic":
            target, size_mul = max(3000, target // 4), 1.05
        elif settings.style == "Fine Halftone":
            target, size_mul = int(target * 1.6), 0.95

        # Base layer: jittered hexagonal grid. Detail layer: extra small dots.
        base_count = target * 0.68
        step = max(3.0, float(np.sqrt(dw * dh / (base_count * 0.866))))
        row_h = step * 0.866
        rows, cols = int(dh / row_h), int(dw / step)
        gx, gy = np.meshgrid(np.arange(cols, dtype=np.float32), np.arange(rows, dtype=np.float32))
        px = (gx + 0.25 + 0.5 * (gy % 2)) * step
        py = (gy + 0.5) * row_h
        base = np.stack([px.ravel(), py.ravel()], 1)
        base += rng.normal(0, step * 0.05, base.shape)

        extra = int(target * 0.32)
        prob = image.importance.ravel().astype(np.float64) ** 2 + 1e-6
        idx = rng.choice(prob.size, size=extra, p=prob / prob.sum())
        ey, ex = np.divmod(idx, w)
        detail = np.stack([ex + rng.random(extra), ey + rng.random(extra)], 1) * fit

        local = np.concatenate([base, detail]).astype(np.float32)
        is_detail = np.zeros(len(local), bool)
        is_detail[len(base):] = True
        ix = np.clip((local[:, 0] / fit).astype(int), 0, w - 1)
        iy = np.clip((local[:, 1] / fit).astype(int), 0, h - 1)

        # Average colour under each dot (area filter), lightly sharpened.
        sigma = max(0.6, step / fit * 0.22)
        soft = cv2.GaussianBlur(image.rgb, (0, 0), sigma)
        sharp = cv2.addWeighted(image.rgb, 1.35, cv2.GaussianBlur(image.rgb, (0, 0), 2.5), -0.35, 0)
        color = soft[iy, ix].astype(np.float32) / 255.0
        color[is_detail] = sharp[iy[is_detail], ix[is_detail]].astype(np.float32) / 255.0
        lum = color @ np.array([0.299, 0.587, 0.114], np.float32)
        imp = image.importance[iy, ix]

        # Brightness controls dot size; important areas get tighter, finer dots.
        radius = step * (0.27 + 0.27 * np.sqrt(np.clip(lum, 0, 1)))
        radius *= 1.0 - 0.18 * np.clip(imp, 0, 1)
        radius[is_detail] *= 0.55
        radius *= size_mul * settings.dot_size

        depth = self.depth_engine.depth_map(image)[iy, ix]
        keep = lum > 0.012  # pure black pixels add nothing on a black background
        if tuple(settings.background) != (0, 0, 0):
            keep = np.ones_like(keep)
        home = local + np.array([ox, oy], np.float32)
        color = self.apply_style(color, lum, home, settings, rng)
        order = np.flatnonzero(keep)
        return ParticleSet(
            home=home[order].astype(np.float32),
            color=color[order].astype(np.float32),
            radius=radius[order].astype(np.float32),
            depth=depth[order].astype(np.float32),
            edge=image.edges[iy, ix][order].astype(np.float32),
            seed=rng.random((len(order), 4)).astype(np.float32),
        )

    @staticmethod
    def apply_style(color, lum, home, settings: Settings, rng) -> np.ndarray:
        style = settings.style
        tone = np.clip((lum - 0.04) * 1.12, 0, 1)[:, None]

        def ramp(*stops):
            stops = np.array(stops, np.float32) / 255.0
            xs = np.linspace(0, 1, len(stops))
            return np.stack([np.interp(tone[:, 0], xs, stops[:, c]) for c in range(3)], 1)

        if style == "Classic Black & White":
            return np.repeat(np.clip((tone - 0.5) * 1.15 + 0.5, 0, 1), 3, 1)
        if style == "White Glow":
            return np.repeat(tone ** 1.1, 3, 1) * np.array([0.93, 0.96, 1.0])
        if style == "Pink-Purple Neon":
            return ramp((10, 0, 30), (110, 20, 190), (255, 45, 165), (255, 215, 245))
        if style == "Red Romantic":
            return ramp((20, 0, 0), (150, 0, 35), (255, 50, 80), (255, 215, 210))
        if style == "Cyber Cyan-Blue":
            return ramp((0, 3, 25), (10, 55, 190), (0, 215, 255), (225, 255, 255))
        if style == "RGB Colorful":
            out = color * 0.25
            channel = rng.integers(0, 3, len(color))
            out[np.arange(len(color)), channel] += np.clip(tone[:, 0] * 1.15, 0, 1)
            return np.clip(out, 0, 1)
        if style in ("Gradient Glow", "3D Depth Portrait"):
            g = home[:, 1] / CANVAS_H
            stops = np.array([(0, 220, 255), (150, 80, 255), (255, 50, 170), (255, 140, 90)],
                             np.float32) / 255.0
            xs = np.array([0.1, 0.4, 0.68, 0.92])
            grad = np.stack([np.interp(g, xs, stops[:, c]) for c in range(3)], 1)
            mixed = grad * tone * 1.25 + tone ** 3 * 0.25
            if style == "3D Depth Portrait":
                mixed = color * 0.65 + mixed * 0.35
            return np.clip(mixed, 0, 1)
        if style == "Custom Tint":
            tint = np.array(settings.tint, np.float32) / 255.0
            return np.clip(tint * tone * 1.2 + tone ** 3 * 0.3, 0, 1)
        # Original colours (also used by Fine Halftone / Large Artistic)
        sat = color + (color - lum[:, None]) * 0.12
        return np.clip(sat * 1.04, 0, 1)
