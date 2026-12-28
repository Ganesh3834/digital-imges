"""DOTVERSE entry point. GUI by default; `--image x --export out.mp4` renders headless."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import ANIMATIONS, OUTPUT_DIR, STYLES, Settings  # noqa: E402


def run_cli(args) -> int:
    from core.dot_generator import DotGenerator
    from core.image_processor import ImageProcessor
    from core.particle_engine import ParticleEngine
    from rendering.video_export import VideoExporter

    settings = Settings(style=args.style, animation=args.animation,
                        density=args.density, speed=args.speed)
    image = ImageProcessor().process(args.image)
    particles = DotGenerator().generate(image, settings)
    print(f"Faces found: {len(image.faces)}  dots: {len(particles)}")
    exporter = VideoExporter(ParticleEngine(particles, settings))
    size = (2160, 3840) if args.four_k else (1080, 1920)

    def progress(done, total):
        print(f"\rRendering {done}/{total}", end="", flush=True)

    out = Path(args.export)
    if out.suffix.lower() == ".gif":
        exporter.export_gif(out, progress=progress)
    elif out.suffix.lower() == ".mp4":
        exporter.export_mp4(out, size, args.fps, progress)
    else:
        exporter.export_png(out, size, args.fps, progress)
    print(f"\nSaved: {out.resolve()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="DOTVERSE particle portrait studio")
    parser.add_argument("--image", help="photo to use")
    parser.add_argument("--export", help="render without GUI: .mp4, .gif or a folder for PNGs")
    parser.add_argument("--style", choices=STYLES, default=STYLES[0])
    parser.add_argument("--animation", choices=list(ANIMATIONS.values()), default="timeline")
    parser.add_argument("--density", type=int, default=18000)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--fps", type=int, choices=(30, 60), default=30)
    parser.add_argument("--four-k", action="store_true")
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(exist_ok=True)
    if args.export:
        if not args.image:
            parser.error("--export needs --image")
        return run_cli(args)
    from gui.main_window import run_gui
    return run_gui(args.image)


if __name__ == "__main__":
    sys.exit(main())
