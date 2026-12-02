from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QInputDialog, QMenu, QSystemTrayIcon, QWidget

from focus_timer import FocusTimer

DEFAULT_MINUTES = 25


class FocusControls(QObject):
    state_changed = Signal()
    status_changed = Signal()
    completed = Signal(str)

    def __init__(
        self,
        window: QWidget,
        menu: QMenu,
        tray: QSystemTrayIcon,
        timer: FocusTimer,
    ):
        super().__init__(window)
        self.timer = timer
        self.tray = tray
        self.menu = menu.addMenu("专注倒计时")
        self.preset_action = self.menu.addAction("开始 25 分钟", self.start_preset)
        self.custom_action = self.menu.addAction("自定义时长…", self.open_custom_duration)
        self.menu.addSeparator()
        self.pause_action = self.menu.addAction("暂停", self.pause)
        self.resume_action = self.menu.addAction("继续", self.resume)
        self.cancel_action = self.menu.addAction("取消", self.cancel)

        self.duration_dialog = QInputDialog(window)
        self.duration_dialog.setWindowTitle("自定义专注时长")
        self.duration_dialog.setLabelText("时长（分钟）")
        self.duration_dialog.setInputMode(QInputDialog.InputMode.IntInput)
        self.duration_dialog.setIntRange(1, 1440)
        self.duration_dialog.setIntValue(DEFAULT_MINUTES)
        self.duration_dialog.setOkButtonText("开始")
        self.duration_dialog.setCancelButtonText("取消")
        self.duration_dialog.intValueSelected.connect(self.start)

        self.refresh = QTimer(self)
        self.refresh.setInterval(200)
        self.refresh.timeout.connect(self.update)
        self.menu.aboutToShow.connect(self.update)
        self.set_default_minutes(DEFAULT_MINUTES)
        self.update_labels()

    def start_preset(self):
        self.start(self.default_minutes)

    def set_default_minutes(self, minutes: int):
        self.default_minutes = minutes
        self.preset_action.setText(f"开始 {minutes} 分钟")
        self.duration_dialog.setIntValue(minutes)
        self.status_changed.emit()

    def open_custom_duration(self):
        self.duration_dialog.show()
        self.duration_dialog.raise_()
        self.duration_dialog.activateWindow()

    def start(self, minutes: int):
        if not self.timer.active:
            self.duration_dialog.close()
            self.timer.start(minutes * 60)
            self.state_changed.emit()
            self.update()

    def pause(self):
        self.timer.pause()
        self.state_changed.emit()
        self.update()

    def resume(self):
        self.timer.resume()
        self.state_changed.emit()
        self.update()

    def cancel(self):
        self.update()
        self.timer.cancel()
        self.state_changed.emit()
        self.update()

    def update(self, *, missed: bool = False):
        if self.timer.poll():
            self.state_changed.emit()
            self.completed.emit("上次专注倒计时已结束。" if missed else "专注时间到。")
        self.update_labels()

    @property
    def countdown_text(self) -> str:
        if not self.timer.active:
            return ""
        minutes, seconds = divmod(self.timer.remaining_seconds, 60)
        state = "已暂停" if self.timer.paused else "剩余"
        return f"{state} {minutes:02d}:{seconds:02d}"

    def update_labels(self):
        active = self.timer.active
        paused = self.timer.paused
        running = active and not paused
        if running and not self.refresh.isActive():
            self.refresh.start()
        elif not running and self.refresh.isActive():
            self.refresh.stop()

        title = "专注倒计时"
        tooltip = self.parent().windowTitle()
        if status := self.countdown_text:
            title = f"{title} · {status}"
            tooltip = f"{tooltip} · {status}"
        if self.menu.title() != title:
            self.menu.setTitle(title)
        if self.tray.toolTip() != tooltip:
            self.tray.setToolTip(tooltip)
        self.preset_action.setEnabled(not active)
        self.custom_action.setEnabled(not active)
        self.pause_action.setEnabled(running)
        self.resume_action.setEnabled(paused)
        self.cancel_action.setEnabled(active)
        self.status_changed.emit()
