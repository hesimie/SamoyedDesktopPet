from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QImageReader, QPixmap


class PetArtwork(QObject):
    changed = Signal()
    action_finished = Signal()

    states = ("idle", "click", "eat", "drag", "focus", "alert", "rain", "walk")
    one_shot_states = ("click", "eat")
    frame_interval_ms = 100

    def __init__(self, directory: Path, parent: QObject):
        super().__init__(parent)
        self.frames = {state: self.load_frames(directory / state) for state in self.states}
        self.state = "idle"
        self.index = 0
        self.visible = False
        self.timer = QTimer(self)
        self.timer.setInterval(self.frame_interval_ms)
        self.timer.timeout.connect(self.advance)

    @staticmethod
    def load_frames(directory: Path) -> list[QPixmap]:
        frames = []
        for path in sorted(directory.glob("*.png")):
            reader = QImageReader(str(path), b"png")
            size = reader.size()
            if not size.isValid() or max(size.width(), size.height()) > 2048:
                continue
            frame = reader.read()
            if frame.isNull() or not frame.hasAlphaChannel():
                continue
            rgba = frame.convertToFormat(QImage.Format.Format_RGBA8888)
            alpha = bytes(rgba.constBits())[3::4]
            transparent = alpha.count(0)
            if 0 < transparent < len(alpha):
                if max(size.width(), size.height()) > 576:
                    frame = frame.scaled(
                        QSize(576, 576), Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                frames.append(QPixmap.fromImage(frame))
        return frames

    def current_frames(self) -> list[QPixmap]:
        return self.frames[self.state] or self.frames["idle"]

    @property
    def pixmap(self) -> QPixmap | None:
        frames = self.current_frames()
        return frames[self.index] if frames else None

    def set_state(self, state: str):
        if state == self.state:
            return
        self.state = state
        self.index = 0
        self.timer.stop()
        self.update_timer()
        self.changed.emit()

    def set_visible(self, visible: bool):
        self.visible = visible
        self.update_timer()

    def update_timer(self):
        should_play = self.visible and (
            self.state in self.one_shot_states or len(self.current_frames()) > 1
        )
        if should_play:
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()

    def advance(self):
        frames = self.current_frames()
        next_index = self.index + 1
        if self.state in self.one_shot_states and next_index >= max(1, len(self.frames[self.state])):
            self.timer.stop()
            self.action_finished.emit()
        elif frames:
            self.index = next_index % len(frames)
            self.changed.emit()
