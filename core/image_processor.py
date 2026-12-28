"""Image loading, frame trimming, face detection and detail analysis."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from config import SUPPORTED_EXTENSIONS

MAX_WORK_SIDE = 1600  # keeps memory low on 8 GB machines


@dataclass
class ProcessedImage:
    rgb: np.ndarray         # H x W x 3 uint8
    importance: np.ndarray  # H x W float32, 0..1: where fine dots are needed
    edges: np.ndarray       # H x W float32, 0..1
    faces: list             # [(x, y, w, h)]


class ImageProcessor:
    def __init__(self) -> None:
        base = Path(cv2.data.haarcascades)
        self._face = self._cascade(base / "haarcascade_frontalface_default.xml")
        self._profile = self._cascade(base / "haarcascade_profileface.xml")
        self._eye = self._cascade(base / "haarcascade_eye.xml")

    @staticmethod
    def _cascade(path: Path):
        cascade = cv2.CascadeClassifier(str(path))
        return None if cascade.empty() else cascade

    def load(self, path: str | Path) -> np.ndarray:
        path = Path(path)
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file type '{path.suffix}'. Use JPG, PNG or WEBP.")
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")
        with Image.open(path) as img:  # Pillow handles non-ASCII Windows paths
            img = ImageOps.exif_transpose(img).convert("RGBA")
            flat = Image.new("RGBA", img.size, (0, 0, 0, 255))
            flat.alpha_composite(img)
            flat = flat.convert("RGB")
            flat.thumbnail((MAX_WORK_SIDE, MAX_WORK_SIDE), Image.LANCZOS)
            rgb = np.asarray(flat, dtype=np.uint8).copy()
        if min(rgb.shape[:2]) < 64:
            raise ValueError("Image is too small (minimum 64 x 64 pixels).")
        return self.trim_frame(rgb)

    @staticmethod
    def trim_frame(rgb: np.ndarray) -> np.ndarray:
        """Remove plain white/black borders (photo frames) around the picture."""
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        h, w = gray.shape

        def is_border(line: np.ndarray) -> bool:
            return np.mean(line > 232) > 0.93 or np.mean(line < 14) > 0.985

        def depth(lines) -> int:
            """Lines to cut from one side: up to the last border line near the edge."""
            n = len(lines)
            reach, cut = max(6, n // 25), 0
            i = 0
            while i < n // 8 and i < cut + reach:
                if is_border(lines[i]):
                    cut = i + 1
                i += 1
            return cut

        columns = gray.T
        top, bottom = depth(gray), depth(gray[::-1])
        left, right = depth(columns), depth(columns[::-1])
        # Only treat it as a frame when at least three sides had one.
        if sum(v > 2 for v in (top, bottom, left, right)) < 3:
            return rgb
        pad = 3  # thin keyline that frames often have inside the white margin
        return rgb[top + pad:h - bottom - pad, left + pad:w - right - pad].copy()

    def detect_faces(self, rgb: np.ndarray) -> list:
        gray = cv2.equalizeHist(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
        h, w = gray.shape
        scale = min(1.0, 720 / max(h, w))
        small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        min_side = max(40, int(min(small.shape) * 0.14))
        found: list = []
        for cascade, flip in ((self._face, False), (self._profile, False), (self._profile, True)):
            if cascade is None:
                continue
            src = cv2.flip(small, 1) if flip else small
            boxes = cascade.detectMultiScale(src, 1.08, 5, minSize=(min_side, min_side))
            for x, y, bw, bh in boxes:
                if flip:
                    x = src.shape[1] - x - bw
                found.append(tuple(int(v / scale) for v in (x, y, bw, bh)))
            if found:
                break
        found.sort(key=lambda b: b[2] * b[3], reverse=True)
        if found:  # drop tiny false positives (hands, jewellery)
            largest = found[0][2] * found[0][3]
            found = [b for b in found if b[2] * b[3] > largest * 0.3]
        return found[:3]

    def process(self, path: str | Path) -> ProcessedImage:
        rgb = self.load(path)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        h, w = gray.shape

        smooth = cv2.GaussianBlur(gray, (0, 0), 1.0)
        gx = cv2.Scharr(smooth, cv2.CV_32F, 1, 0)
        gy = cv2.Scharr(smooth, cv2.CV_32F, 0, 1)
        edges = cv2.magnitude(gx, gy)
        edges = np.clip(edges / (np.percentile(edges, 97) + 1e-6), 0, 1).astype(np.float32)
        local = cv2.GaussianBlur(edges, (0, 0), max(1.5, max(h, w) / 400))

        faces = self.detect_faces(rgb)
        face_mask = np.zeros((h, w), np.float32)
        feature_mask = np.zeros((h, w), np.float32)
        for x, y, bw, bh in faces:
            centre = (x + bw // 2, y + bh // 2)
            cv2.ellipse(face_mask, centre, (int(bw * 0.62), int(bh * 0.78)), 0, 0, 360, 1.0, -1)
            eyes = []
            if self._eye is not None:
                roi = gray[y:y + int(bh * 0.6), x:x + bw]
                eyes = self._eye.detectMultiScale(roi, 1.1, 6, minSize=(bw // 9, bw // 9))
            for ex, ey, ew, eh in eyes:
                cv2.ellipse(feature_mask, (int(x + ex + ew / 2), int(y + ey + eh / 2)),
                            (int(ew * 0.7), int(eh * 0.5)), 0, 0, 360, 1.0, -1)
            # mouth area
            cv2.ellipse(feature_mask, (x + bw // 2, y + int(bh * 0.79)),
                        (int(bw * 0.28), int(bh * 0.13)), 0, 0, 360, 1.0, -1)
        if not faces:  # fall back to a centre-weighted map
            cv2.ellipse(face_mask, (w // 2, int(h * 0.42)), (int(w * 0.34), int(h * 0.30)),
                        0, 0, 360, 0.7, -1)

        blur = max(2.0, max(h, w) / 90)
        face_mask = cv2.GaussianBlur(face_mask, (0, 0), blur)
        feature_mask = cv2.GaussianBlur(feature_mask, (0, 0), blur / 2)
        importance = np.clip(0.55 * local * (0.35 + face_mask) + 0.35 * face_mask
                             + 0.6 * feature_mask, 0, 1).astype(np.float32)
        return ProcessedImage(rgb, importance, edges, faces)
