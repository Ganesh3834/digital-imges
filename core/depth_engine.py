"""Pseudo-3D depth estimation and perspective projection (no AI model needed)."""
from __future__ import annotations

import cv2
import numpy as np

from config import CANVAS_H, CANVAS_W
from core.image_processor import ProcessedImage

FOCAL = 2200.0


class DepthEngine:
    def depth_map(self, image: ProcessedImage) -> np.ndarray:
        """Return H x W depth in -1 (far) .. 1 (near)."""
        h, w = image.rgb.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        if image.faces:
            x, y, bw, bh = image.faces[0]
            cx, cy, rx, ry = x + bw / 2, y + bh / 2, bw * 0.85, bh * 1.0
        else:
            cx, cy, rx, ry = w / 2, h * 0.42, w * 0.4, h * 0.34
        dist = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        dome = np.sqrt(np.clip(1.0 - dist * 0.55, 0, 1))
        lum = cv2.cvtColor(image.rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
        lum = cv2.GaussianBlur(lum, (0, 0), max(h, w) / 70)
        depth = dome * 1.5 - 0.7 + (lum - 0.5) * 0.5
        return np.clip(depth, -1, 1).astype(np.float32)

    @staticmethod
    def project(pos: np.ndarray, z: np.ndarray, yaw: float, pitch: float,
                zoom: float = 1.0, pan=(0.0, 0.0)):
        """Rotate (pos, z) around the canvas centre; return 2D positions and scale."""
        x = pos[:, 0] - CANVAS_W / 2
        y = pos[:, 1] - CANVAS_H / 2
        cy, sy = np.cos(yaw), np.sin(yaw)
        cp, sp = np.cos(pitch), np.sin(pitch)
        x2 = x * cy + z * sy
        z2 = -x * sy + z * cy
        y2 = y * cp - z2 * sp
        z3 = y * sp + z2 * cp
        scale = (FOCAL / np.maximum(FOCAL - z3, 200.0)) * zoom
        out = np.empty_like(pos)
        out[:, 0] = x2 * scale + CANVAS_W / 2 + pan[0]
        out[:, 1] = y2 * scale + CANVAS_H / 2 + pan[1]
        return out, scale.astype(np.float32)
