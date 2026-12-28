"""MP4 (H.264), GIF and PNG-sequence export. Frames are streamed, never stored in RAM."""
from __future__ import annotations

import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

import cv2
import imageio_ffmpeg

from core.particle_engine import ParticleEngine
from rendering.renderer import Renderer

Progress = Callable[[int, int], None]
Cancel = Callable[[], bool]


class ExportCancelled(Exception):
    pass


class VideoExporter:
    def __init__(self, engine: ParticleEngine) -> None:
        self.engine = engine

    def frame_count(self, fps: int) -> int:
        return max(1, math.ceil(self.engine.duration / self.engine.settings.speed * fps))

    def frames(self, size, fps: int, progress: Progress | None, cancel: Cancel | None):
        renderer = Renderer(self.engine, *size)
        total = self.frame_count(fps)
        for i in range(total):
            if cancel and cancel():
                raise ExportCancelled()
            yield renderer.render(i / fps * self.engine.settings.speed)
            if progress:
                progress(i + 1, total)

    def export_mp4(self, path, size=(1080, 1920), fps=30, progress=None, cancel=None,
                   crf: int = 19) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.stem + ".part.mp4")
        # dots compress poorly: cap the bitrate so files stay easy to upload
        mbps = max(4, round(12 * size[0] * size[1] / (1080 * 1920) * (1.5 if fps > 30 else 1)))
        rate = [] if crf < 16 else ["-maxrate", f"{mbps}M", "-bufsize", f"{mbps * 2}M"]
        writer = imageio_ffmpeg.write_frames(
            str(part), size, fps=fps, codec="libx264", pix_fmt_in="rgb24",
            pix_fmt_out="yuv420p", quality=None, macro_block_size=2,
            output_params=["-crf", str(crf), "-preset", "medium", "-movflags", "+faststart", *rate])
        writer.send(None)
        done = False
        try:
            for frame in self.frames(size, fps, progress, cancel):
                writer.send(frame)
            done = True
        finally:
            writer.close()
            if not done:
                part.unlink(missing_ok=True)
        part.replace(path)
        return path

    def export_gif(self, path, size=(540, 960), fps=15, progress=None, cancel=None) -> Path:
        """Two-pass palette GIF via a temporary video, so RAM stays low."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "frames.mp4"
            palette = Path(tmp) / "palette.png"
            self.export_mp4(video, size, fps, progress, cancel, crf=12)
            commands = (
                [ffmpeg, "-y", "-v", "error", "-i", str(video),
                 "-vf", "palettegen=stats_mode=diff", str(palette)],
                [ffmpeg, "-y", "-v", "error", "-i", str(video), "-i", str(palette),
                 "-lavfi", "paletteuse=dither=bayer:bayer_scale=3", "-loop", "0", str(path)],
            )
            for cmd in commands:
                result = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags)
                if result.returncode != 0:
                    raise RuntimeError(f"FFmpeg failed: {result.stderr.strip()[-500:]}")
        return path

    def export_png(self, folder, size=(1080, 1920), fps=30, progress=None, cancel=None) -> Path:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        for i, frame in enumerate(self.frames(size, fps, progress, cancel)):
            ok, data = cv2.imencode(".png", cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
            if not ok:
                raise RuntimeError("PNG encoding failed")
            data.tofile(str(folder / f"frame_{i:05d}.png"))  # safe for unicode paths
        return folder
