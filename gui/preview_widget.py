"""Animation preview with a background render thread so the GUI stays responsive."""
from __future__ import annotations

from PySide6.QtCore import QObject, QRect, Qt, QThread, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QWidget

from gui.styles import Spinner


class RenderWorker(QObject):
    """Lives in its own thread; renders one frame per request."""

    ready = Signal(int, QImage)
    failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._renderer = None

    @Slot(int, object, float)
    def render(self, ticket: int, renderer, t: float) -> None:
        try:
            frame = renderer.render(t)
            h, w = frame.shape[:2]
            image = QImage(frame.data, w, h, 3 * w, QImage.Format_RGB888).copy()
            self.ready.emit(ticket, image)
        except Exception as exc:  # report instead of silently freezing
            self.failed.emit(str(exc))


class PreviewWidget(QWidget):
    file_dropped = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(320, 480)
        self.setAcceptDrops(True)
        self.image: QImage | None = None
        self.message = "Import a photo (or drop one here), then press Generate"
        self.spinner = Spinner(self)

    def set_image(self, image: QImage | None) -> None:
        self.image = image
        self.update()

    def resizeEvent(self, event) -> None:
        self.spinner.move((self.width() - self.spinner.width()) // 2,
                          (self.height() - self.spinner.height()) // 2)
        super().resizeEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#000000"))
        if self.image is None:
            painter.setPen(QColor("#8d84a0"))
            painter.drawText(self.rect().adjusted(20, 20, -20, -20),
                             Qt.AlignCenter | Qt.TextWordWrap, self.message)
            return
        size = self.image.size().scaled(self.size(), Qt.KeepAspectRatio)
        target = QRect((self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
                       size.width(), size.height())
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(target, self.image)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self.file_dropped.emit(url.toLocalFile())
                break


def start_render_thread(parent) -> tuple[QThread, RenderWorker]:
    thread = QThread(parent)
    worker = RenderWorker()
    worker.moveToThread(thread)
    thread.start()
    return thread, worker
