"""Dark neon theme and animated widgets."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QPushButton, QWidget

PINK, PURPLE = "#ff3fa4", "#9b4dff"

STYLESHEET = f"""
* {{ font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif; font-size: 13px; color: #ece8f5; }}
QMainWindow, QWidget#root {{ background: #000000; }}
QWidget#sidebar, QScrollArea {{ background: #0b0910; border: none; }}
QLabel#title {{ font-size: 26px; font-weight: 800; letter-spacing: 6px; color: {PINK}; }}
QLabel#section {{ color: {PURPLE}; font-size: 11px; font-weight: 700; letter-spacing: 2px; margin-top: 10px; }}
QPushButton {{ background: #17131f; border: 1px solid #332a47; border-radius: 14px; padding: 8px 12px; }}
QPushButton:hover {{ border-color: {PINK}; background: #221a30; }}
QPushButton:pressed {{ background: {PURPLE}; }}
QPushButton:disabled {{ color: #5d566b; border-color: #221e2c; background: #100e15; }}
QPushButton#primary {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {PINK}, stop:1 {PURPLE});
    border: none; font-weight: 700; }}
QPushButton#primary:disabled {{ background: #2a1f33; }}
QComboBox, QSpinBox, QDoubleSpinBox {{ background: #17131f; border: 1px solid #332a47;
    border-radius: 9px; padding: 5px 8px; }}
QComboBox QAbstractItemView {{ background: #17131f; selection-background-color: {PURPLE}; }}
QSlider::groove:horizontal {{ height: 5px; background: #282235; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {PURPLE}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {PINK}; width: 15px; margin: -6px 0; border-radius: 7px; }}
QProgressBar {{ background: #17131f; border: none; border-radius: 7px; height: 14px; text-align: center; }}
QProgressBar::chunk {{ background: {PINK}; border-radius: 7px; }}
QScrollBar:vertical {{ background: #0b0910; width: 9px; }}
QScrollBar::handle:vertical {{ background: #332a47; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


class NeonButton(QPushButton):
    """Rounded button whose neon glow fades in on hover."""

    def __init__(self, text: str, primary: bool = False) -> None:
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)
        if primary:
            self.setObjectName("primary")
        glow = QGraphicsDropShadowEffect(self)
        glow.setColor(QColor(PINK))
        glow.setOffset(0, 0)
        glow.setBlurRadius(0)
        self.setGraphicsEffect(glow)
        self._anim = QPropertyAnimation(glow, b"blurRadius", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def _fade(self, value: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self.graphicsEffect().blurRadius())
        self._anim.setEndValue(value)
        self._anim.start()

    def enterEvent(self, event) -> None:
        if self.isEnabled():
            self._fade(22.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._fade(0.0)
        super().leaveEvent(event)


class Spinner(QWidget):
    """Loading animation: two counter-rotating neon arcs."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(90, 90)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)
        self.hide()

    def start(self) -> None:
        self.show()
        self.raise_()
        self._timer.start(25)

    def stop(self) -> None:
        self._timer.stop()
        self.hide()

    def _step(self) -> None:
        self._angle = (self._angle + 7) % 360
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        for inset, color, direction in ((8, PINK, 1), (22, PURPLE, -1)):
            painter.setPen(QPen(QColor(color), 6, Qt.SolidLine, Qt.RoundCap))
            rect = self.rect().adjusted(inset, inset, -inset, -inset)
            painter.drawArc(rect, direction * self._angle * 16, 250 * 16)
