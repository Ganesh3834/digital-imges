"""Global settings and presets for DOTVERSE."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

APP_NAME = "DOTVERSE"
ROOT = Path(__file__).resolve().parent
ASSETS_DIR = ROOT / "assets"
OUTPUT_DIR = ROOT / "output"

# All particle coordinates live on this virtual 9:16 canvas.
CANVAS_W, CANVAS_H = 1080, 1920
SUPPORTED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")

STYLES = (
    "Original Colors", "Classic Black & White", "White Glow", "Pink-Purple Neon",
    "Red Romantic", "Cyber Cyan-Blue", "RGB Colorful", "Fine Halftone",
    "Large Artistic", "3D Depth Portrait", "Gradient Glow", "Custom Tint",
)

# label -> internal key. "timeline" plays the full cinematic sequence.
ANIMATIONS = {
    "Full Cinematic Timeline": "timeline",
    "A. Particle Formation": "formation",
    "B. Particle Explosion": "explosion",
    "C. Liquid Wave": "wave",
    "D. Magnetic Attraction": "magnetic",
    "E. Heart Particles": "hearts",
    "F. Particle Rain": "rain",
    "G. Digital Scanning": "scan",
    "H. 3D Depth": "depth",
    "I. Particle Trails": "trails",
    "J. Particle Rotation": "rotation",
}

# Timeline section names and default durations in seconds (total 20 s).
TIMELINE_SECTIONS = (
    ("dust", "Floating dust", 3.0),
    ("gather", "Formation", 3.0),
    ("portrait", "Neon portrait", 3.0),
    ("wave", "Liquid wave", 3.0),
    ("explode", "Explosion", 3.0),
    ("finale", "Cinematic finale", 5.0),
)

PREVIEW_QUALITY = {"Low": (360, 640), "Medium": (540, 960), "High": (720, 1280)}


@dataclass
class Settings:
    style: str = "Original Colors"
    animation: str = "timeline"
    density: int = 18000          # approximate number of dots
    dot_size: float = 1.0
    speed: float = 1.0
    background: tuple = (0, 0, 0)
    tint: tuple = (255, 70, 180)  # used by the "Custom Tint" style
    glow: float = 1.0
    light_rays: bool = True
    lens_flare: bool = True
    dust: bool = True
    vignette: bool = True
    chromatic: bool = True
    trails: bool = True
    outlines: bool = True
    durations: dict = field(default_factory=lambda: {k: d for k, _, d in TIMELINE_SECTIONS})

    def copy(self) -> "Settings":
        return replace(self, durations=dict(self.durations))
