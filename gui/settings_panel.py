"""Sidebar with every control."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QGridLayout,
                               QLabel, QScrollArea, QSlider, QVBoxLayout, QWidget)

from config import ANIMATIONS, PREVIEW_QUALITY, STYLES, TIMELINE_SECTIONS, Settings
from gui.styles import NeonButton


class SettingsPanel(QScrollArea):
    dots_changed = Signal()   # needs particles to be rebuilt
    look_changed = Signal()   # only a redraw / restart is needed
    quality_changed = Signal()

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.setWidgetResizable(True)
        self.setFixedWidth(330)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget(objectName="sidebar")
        self.layout_ = QVBoxLayout(body)
        self.layout_.setContentsMargins(18, 14, 18, 18)
        self.setWidget(body)

        self.layout_.addWidget(QLabel("DOTVERSE", objectName="title"))
        self._section("PHOTO")
        self.import_btn = self._button("Import Image", True)
        self.generate_btn = self._button("Generate Dotted Portrait", True)

        self._section("ANIMATION")
        self.animation = self._combo("Select Animation", list(ANIMATIONS))
        self.animation.currentTextChanged.connect(self._animation)
        self.preview_btn = self._button("Preview Animation")
        self.speed = self._slider("Animation Speed", 25, 250, 100, lambda v: f"{v / 100:.2f}x")
        self.speed.valueChanged.connect(self._speed)

        self._section("DOTS")
        self.style_box = self._combo("Particle Colors / Style", list(STYLES))
        self.style_box.currentTextChanged.connect(self._style)
        self.tint_btn = self._button("Change Particle Color (tint)")
        self.tint_btn.clicked.connect(self._pick_tint)
        self.dot_size = self._slider("Dot Size", 50, 200, 100, lambda v: f"{v / 100:.2f}x")
        self.dot_size.valueChanged.connect(self._dot_size)
        self.density = self._slider("Particle Density", 4, 45, settings.density // 1000,
                                    lambda v: f"{v},000 dots")
        self.density.valueChanged.connect(self._density)
        self.background_btn = self._button("Change Background")
        self.background_btn.clicked.connect(self._pick_background)
        self.black_btn = self._button("Reset Background to Black")
        self.black_btn.clicked.connect(lambda: self._set_background((0, 0, 0)))

        self._section("CINEMATIC FX")
        self.glow = self._slider("Neon Glow / Bloom", 0, 250, 100, lambda v: f"{v}%")
        self.glow.valueChanged.connect(self._glow)
        self.checks = {}
        grid = QGridLayout()
        names = (("light_rays", "Light rays"), ("lens_flare", "Lens flare"), ("dust", "Dust"),
                 ("vignette", "Vignette"), ("chromatic", "RGB shift"), ("trails", "Trails"),
                 ("outlines", "Glow outlines"))
        for i, (key, label) in enumerate(names):
            box = QCheckBox(label)
            box.setChecked(getattr(settings, key))
            box.toggled.connect(lambda on, k=key: self._toggle(k, on))
            grid.addWidget(box, i // 2, i % 2)
            self.checks[key] = box
        self.layout_.addLayout(grid)

        self._section("TIMELINE (SECONDS)")
        grid = QGridLayout()
        self.durations = {}
        for row, (key, label, default) in enumerate(TIMELINE_SECTIONS):
            spin = QDoubleSpinBox()
            spin.setRange(0.0, 20.0)
            spin.setSingleStep(0.5)
            spin.setValue(default)
            spin.valueChanged.connect(lambda v, k=key: self._duration(k, v))
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(spin, row, 1)
            self.durations[key] = spin
        self.layout_.addLayout(grid)

        self._section("PREVIEW")
        self.quality = self._combo("Preview Quality", list(PREVIEW_QUALITY))
        self.quality.setCurrentText("Medium")
        self.quality.currentTextChanged.connect(lambda _: self.quality_changed.emit())

        self._section("EXPORT")
        self.fps = self._combo("Frame Rate", ["30 FPS", "60 FPS"])
        self.four_k = QCheckBox("4K export (2160 x 3840, slow)")
        self.layout_.addWidget(self.four_k)
        self.mp4_btn = self._button("Export MP4")
        self.gif_btn = self._button("Export GIF")
        self.png_btn = self._button("Save PNG Frames")
        self.layout_.addStretch()

    # -- builders
    def _section(self, text: str) -> None:
        self.layout_.addWidget(QLabel(text, objectName="section"))

    def _button(self, text: str, primary: bool = False) -> NeonButton:
        button = NeonButton(text, primary)
        self.layout_.addWidget(button)
        return button

    def _combo(self, label: str, items: list) -> QComboBox:
        self.layout_.addWidget(QLabel(label))
        box = QComboBox()
        box.addItems(items)
        self.layout_.addWidget(box)
        return box

    def _slider(self, label: str, low: int, high: int, value: int, fmt) -> QSlider:
        caption = QLabel(f"{label}: {fmt(value)}")
        slider = QSlider(Qt.Horizontal)
        slider.setRange(low, high)
        slider.setValue(value)
        slider.valueChanged.connect(lambda v: caption.setText(f"{label}: {fmt(v)}"))
        self.layout_.addWidget(caption)
        self.layout_.addWidget(slider)
        return slider

    # -- handlers
    def _animation(self, text: str) -> None:
        self.settings.animation = ANIMATIONS[text]
        self.look_changed.emit()

    def _speed(self, value: int) -> None:
        self.settings.speed = value / 100

    def _style(self, text: str) -> None:
        self.settings.style = text
        self.dots_changed.emit()

    def _dot_size(self, value: int) -> None:
        self.settings.dot_size = value / 100
        self.dots_changed.emit()

    def _density(self, value: int) -> None:
        self.settings.density = value * 1000
        self.dots_changed.emit()

    def _glow(self, value: int) -> None:
        self.settings.glow = value / 100
        self.look_changed.emit()

    def _toggle(self, key: str, on: bool) -> None:
        setattr(self.settings, key, on)
        self.look_changed.emit()

    def _duration(self, key: str, value: float) -> None:
        self.settings.durations[key] = value
        self.look_changed.emit()

    def _pick_tint(self) -> None:
        color = QColorDialog.getColor(QColor(*self.settings.tint), self, "Particle color")
        if color.isValid():
            self.set_tint((color.red(), color.green(), color.blue()))

    def set_tint(self, rgb: tuple) -> None:
        self.settings.tint = rgb
        if self.style_box.currentText() == "Custom Tint":
            self.dots_changed.emit()
        else:
            self.style_box.setCurrentText("Custom Tint")

    def _pick_background(self) -> None:
        color = QColorDialog.getColor(QColor(*self.settings.background), self, "Background")
        if color.isValid():
            self._set_background((color.red(), color.green(), color.blue()))

    def _set_background(self, rgb: tuple) -> None:
        self.settings.background = rgb
        self.dots_changed.emit()
