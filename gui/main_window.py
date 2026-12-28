"""Main window: wires the controls to processing, preview and export threads."""
from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QMainWindow,
                               QMessageBox, QProgressBar, QSlider, QVBoxLayout, QWidget)

from config import APP_NAME, OUTPUT_DIR, PREVIEW_QUALITY, SUPPORTED_EXTENSIONS, Settings
from core.dot_generator import DotGenerator
from core.image_processor import ImageProcessor
from core.particle_engine import ParticleEngine
from gui.preview_widget import PreviewWidget, start_render_thread
from gui.settings_panel import SettingsPanel
from gui.styles import STYLESHEET, NeonButton
from rendering.renderer import Renderer
from rendering.video_export import ExportCancelled, VideoExporter


class GenerateThread(QThread):
    done = Signal(object, object)  # ProcessedImage, ParticleSet
    failed = Signal(str)

    def __init__(self, processor, generator, path, cached, settings, parent=None) -> None:
        super().__init__(parent)
        self.args = (processor, generator, path, cached, settings)

    def run(self) -> None:
        processor, generator, path, image, settings = self.args
        try:
            image = image or processor.process(path)
            self.done.emit(image, generator.generate(image, settings))
        except MemoryError:
            self.failed.emit("Not enough memory. Lower the particle density and try again.")
        except Exception as exc:
            traceback.print_exc()
            self.failed.emit(str(exc))


class ExportThread(QThread):
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, job, parent=None) -> None:
        super().__init__(parent)
        self.job = job
        self.cancelled = False

    def run(self) -> None:
        try:
            result = self.job(self.progress.emit, lambda: self.cancelled)
            self.done.emit(str(result))
        except ExportCancelled:
            self.failed.emit("Export cancelled.")
        except MemoryError:
            self.failed.emit("Not enough memory. Turn off 4K or lower the density.")
        except Exception as exc:
            traceback.print_exc()
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    render_requested = Signal(int, object, float)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} - Dot Matrix Portrait Studio")
        self.resize(1180, 820)
        self.settings = Settings()
        self.processor = ImageProcessor()
        self.generator = DotGenerator()
        self.image_path: str | None = None
        self.image = None
        self.engine = None
        self.renderer = None
        self.generator_thread = None
        self.export_thread = None
        self.regenerate_pending = False
        self.playing = False
        self.position = 0.0       # animation seconds
        self._clock = time.perf_counter()
        self._busy = False
        self._dirty = False
        self._ticket = 0
        self._build()

        self.render_thread, self.worker = start_render_thread(self)
        self.render_requested.connect(self.worker.render)
        self.worker.ready.connect(self._frame_ready)
        self.worker.failed.connect(self._render_failed)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)
        self.debounce = QTimer(self, singleShot=True, interval=350)
        self.debounce.timeout.connect(self.generate)
        self._update_buttons()

    # -- layout
    def _build(self) -> None:
        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        self.panel = SettingsPanel(self.settings)
        row.addWidget(self.panel)

        column = QVBoxLayout()
        column.setContentsMargins(14, 14, 14, 10)
        row.addLayout(column, 1)
        self.preview = PreviewWidget()
        column.addWidget(self.preview, 1)

        self.seek = QSlider(Qt.Horizontal)
        self.seek.setRange(0, 1000)
        self.seek.sliderMoved.connect(self._seek)
        column.addWidget(self.seek)

        controls = QHBoxLayout()
        self.play_btn = NeonButton("Play", True)
        self.pause_btn = NeonButton("Pause")
        self.restart_btn = NeonButton("Restart")
        self.cancel_btn = NeonButton("Cancel Export")
        self.time_label = QLabel("0.0 / 0.0 s")
        for widget in (self.play_btn, self.pause_btn, self.restart_btn):
            controls.addWidget(widget)
        controls.addStretch()
        controls.addWidget(self.time_label)
        controls.addWidget(self.cancel_btn)
        column.addLayout(controls)
        self.progress = QProgressBar()
        self.progress.hide()
        column.addWidget(self.progress)
        self.status = QLabel("Ready")
        self.status.setWordWrap(True)
        column.addWidget(self.status)
        self.cancel_btn.hide()

        p = self.panel
        p.import_btn.clicked.connect(self.import_image)
        p.generate_btn.clicked.connect(self.generate)
        p.preview_btn.clicked.connect(self.preview_animation)
        p.mp4_btn.clicked.connect(self.export_mp4)
        p.gif_btn.clicked.connect(self.export_gif)
        p.png_btn.clicked.connect(self.export_png)
        p.dots_changed.connect(self._dots_changed)
        p.look_changed.connect(self._look_changed)
        p.quality_changed.connect(self._quality_changed)
        self.preview.file_dropped.connect(self.load_path)
        self.play_btn.clicked.connect(self.play)
        self.pause_btn.clicked.connect(self.pause)
        self.restart_btn.clicked.connect(self.restart)
        self.cancel_btn.clicked.connect(self.cancel_export)

    def _update_buttons(self) -> None:
        generating = self.generator_thread is not None
        exporting = self.export_thread is not None
        ready = self.engine is not None and not generating and not exporting
        p = self.panel
        p.import_btn.setEnabled(not generating and not exporting)
        p.generate_btn.setEnabled(self.image_path is not None and not generating and not exporting)
        for button in (p.preview_btn, p.mp4_btn, p.gif_btn, p.png_btn):
            button.setEnabled(ready)
        for button in (self.play_btn, self.pause_btn, self.restart_btn):
            button.setEnabled(self.engine is not None and not exporting)

    # -- import / generate
    def import_image(self) -> None:
        pattern = " ".join(f"*{e}" for e in SUPPORTED_EXTENSIONS)
        path, _ = QFileDialog.getOpenFileName(self, "Import image", "", f"Images ({pattern})")
        if path:
            self.load_path(path)

    def load_path(self, path: str) -> None:
        if self.generator_thread or self.export_thread:
            self.status.setText("Please wait for the current task to finish.")
            return
        try:
            rgb = self.processor.load(path)
        except Exception as exc:
            self._error("Could not open image", str(exc))
            return
        self.pause()
        self.image_path, self.image = path, None
        self.engine = self.renderer = None
        h, w = rgb.shape[:2]
        self.preview.set_image(QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy())
        self.status.setText(f"Loaded {Path(path).name}. Press Generate Dotted Portrait.")
        self._update_buttons()

    def generate(self) -> None:
        if self.image_path is None or self.export_thread:
            return
        if self.generator_thread:
            self.regenerate_pending = True
            return
        self.preview.spinner.start()
        self.status.setText("Creating dots...")
        self.generator_thread = GenerateThread(self.processor, self.generator, self.image_path,
                                               self.image, self.settings.copy(), self)
        self.generator_thread.done.connect(self._generated)
        self.generator_thread.failed.connect(self._generate_failed)
        self._update_buttons()
        self.generator_thread.start()

    def _finish_generate(self) -> None:
        self.generator_thread.wait()
        self.generator_thread = None
        self.preview.spinner.stop()

    def _generated(self, image, particles) -> None:
        first = self.engine is None
        self._finish_generate()
        self.image = image
        self.engine = ParticleEngine(particles, self.settings)
        self._make_renderer()
        faces = f"{len(image.faces)} face(s) detected" if image.faces else \
            "no face detected, using centre focus"
        self.status.setText(f"{len(particles):,} dots ready - {faces}.")
        self._update_buttons()
        if first:
            self.restart()
        if self.regenerate_pending:
            self.regenerate_pending = False
            self.generate()

    def _generate_failed(self, message: str) -> None:
        self._finish_generate()
        self._update_buttons()
        self._error("Generation failed", message)

    def _dots_changed(self) -> None:
        if self.engine is not None or self.generator_thread:
            self.debounce.start()

    def _look_changed(self) -> None:
        self.position = min(self.position, self.engine.duration if self.engine else 0.0)
        self._dirty = True

    def _quality_changed(self) -> None:
        if self.engine:
            self._make_renderer()

    def _make_renderer(self) -> None:
        width, height = PREVIEW_QUALITY[self.panel.quality.currentText()]
        self.renderer = Renderer(self.engine, width, height)
        self._ticket += 1
        self._dirty = True

    # -- playback
    def play(self) -> None:
        if not self.engine:
            return
        if self.position >= self.engine.duration:
            self.position = 0.0
        self.playing = True
        self._clock = time.perf_counter()

    def pause(self) -> None:
        self.playing = False

    def restart(self) -> None:
        self.position = 0.0
        self._dirty = True
        self.play()

    def preview_animation(self) -> None:
        """Replay the selected animation from the start."""
        self.restart()
        if self.engine:
            self.status.setText(f"Previewing: {self.panel.animation.currentText()}")

    def _seek(self, value: int) -> None:
        if self.engine:
            self.position = value / 1000 * self.engine.duration
            self._dirty = True

    def _tick(self) -> None:
        now = time.perf_counter()
        elapsed, self._clock = now - self._clock, now
        if not self.engine or not self.renderer or self.export_thread:
            return
        if self.playing:
            self.position += elapsed * self.settings.speed
            if self.position >= self.engine.duration:
                self.position %= self.engine.duration  # loop
            self._dirty = True
        duration = self.engine.duration
        if not self.seek.isSliderDown():
            self.seek.setValue(int(self.position / duration * 1000))
        self.time_label.setText(f"{self.position / self.settings.speed:.1f} / "
                                f"{duration / self.settings.speed:.1f} s")
        if self._dirty and not self._busy:  # drop frames rather than queue them
            self._busy, self._dirty = True, False
            self.render_requested.emit(self._ticket, self.renderer, self.position)

    def _frame_ready(self, ticket: int, image) -> None:
        self._busy = False
        if ticket == self._ticket and self.engine:
            self.preview.set_image(image)

    def _render_failed(self, message: str) -> None:
        self._busy = False
        self.pause()
        self.status.setText(f"Preview error: {message}")

    # -- export
    def _exporter(self) -> VideoExporter:
        # a private copy of the settings so the export cannot change half-way
        return VideoExporter(ParticleEngine(self.engine.p, self.settings.copy()))

    def _export_options(self):
        size = (2160, 3840) if self.panel.four_k.isChecked() else (1080, 1920)
        return size, int(self.panel.fps.currentText().split()[0])

    def export_mp4(self) -> None:
        path = self._save_path("Export MP4", "dotverse.mp4", "MP4 video (*.mp4)", ".mp4")
        if path:
            exporter, (size, fps) = self._exporter(), self._export_options()
            self._start_export(lambda pr, ca: exporter.export_mp4(path, size, fps, pr, ca))

    def export_gif(self) -> None:
        path = self._save_path("Export GIF", "dotverse.gif", "GIF animation (*.gif)", ".gif")
        if path:
            exporter = self._exporter()
            self._start_export(lambda pr, ca: exporter.export_gif(path, progress=pr, cancel=ca))

    def export_png(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Folder for PNG frames", str(OUTPUT_DIR))
        if folder:
            target = Path(folder) / f"dotverse_frames_{time.strftime('%Y%m%d_%H%M%S')}"
            exporter, (size, fps) = self._exporter(), self._export_options()
            self._start_export(lambda pr, ca: exporter.export_png(target, size, fps, pr, ca))

    def _save_path(self, title, name, filters, suffix) -> str:
        OUTPUT_DIR.mkdir(exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, title, str(OUTPUT_DIR / name), filters)
        if path and not path.lower().endswith(suffix):
            path += suffix
        return path

    def _start_export(self, job) -> None:
        self.pause()
        self._export_start = time.perf_counter()
        self.export_thread = ExportThread(job, self)
        self.export_thread.progress.connect(self._export_progress)
        self.export_thread.done.connect(self._export_done)
        self.export_thread.failed.connect(self._export_failed)
        self.progress.setValue(0)
        self.progress.show()
        self.cancel_btn.show()
        self.status.setText("Rendering...")
        self._update_buttons()
        self.export_thread.start()

    def _export_progress(self, done: int, total: int) -> None:
        self.progress.setMaximum(total)
        self.progress.setValue(done)
        left = (time.perf_counter() - self._export_start) / done * (total - done)
        self.status.setText(f"Rendering frame {done} of {total} - about "
                            f"{int(left // 60)} min {int(left % 60)} s left")

    def _finish_export(self, message: str) -> None:
        self.export_thread.wait()
        self.export_thread = None
        self.progress.hide()
        self.cancel_btn.hide()
        self.status.setText(message)
        self._dirty = True
        self._update_buttons()

    def _export_done(self, path: str) -> None:
        self._finish_export(f"Saved: {path}")

    def _export_failed(self, message: str) -> None:
        self._finish_export(message)
        if message != "Export cancelled.":
            self._error("Export failed", message)

    def cancel_export(self) -> None:
        if self.export_thread:
            self.export_thread.cancelled = True
            self.status.setText("Cancelling...")

    def _error(self, title: str, message: str) -> None:
        self.status.setText(message)
        QMessageBox.warning(self, title, message)

    def closeEvent(self, event) -> None:
        self.timer.stop()
        if self.export_thread:
            self.export_thread.cancelled = True
            self.export_thread.wait()
        if self.generator_thread:
            self.generator_thread.wait()
        self.render_thread.quit()
        self.render_thread.wait()
        super().closeEvent(event)


def run_gui(image: str | None = None) -> int:
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    if image:
        window.load_path(image)
    return app.exec()
