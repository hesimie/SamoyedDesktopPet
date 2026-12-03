from __future__ import annotations

import json
import os
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile, QPoint, QRect, QRectF, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget

from app_state import StateStore
from focus_controls import FocusControls
from focus_timer import FocusTimer
from panel_theme import interface_font, menu_styles, panel_styles
from pet_artwork import PetArtwork
from reminders import Reminder, ReminderScheduler
from settings_panel import SettingsPanel
from speech_bubble import SpeechBubble
from weather import WeatherResult, WeatherService


APP_NAME = "萨摩耶桌宠"
PET_SIZE = QSize(144, 144)
PET_BOTTOM_PADDING = 4
PET_WINDOW_SIZE = PET_SIZE * 1.5 + QSize(0, PET_BOTTOM_PADDING)
PET_POSITION_OFFSET = QPoint(
    (PET_WINDOW_SIZE.width() - PET_SIZE.width()) // 2,
    PET_WINDOW_SIZE.height() - PET_BOTTOM_PADDING - PET_SIZE.height(),
)
ANIMATION_SCALES = {"click": (1.1, 0.955), "drag": (1.2, 0.875), "focus": (1.5, 0.955)}


def visible_position(position: QPoint, size: QSize, work_areas: list[QRect]) -> QPoint:
    window = QRect(position, size)

    def overlap_area(area: QRect) -> int:
        overlap = area.intersected(window)
        return overlap.width() * overlap.height()

    area = max(work_areas, key=overlap_area)
    last_x = max(area.left(), area.right() - size.width() + 1)
    last_y = max(area.top(), area.bottom() - size.height() + 1)
    return QPoint(
        min(max(position.x(), area.left()), last_x),
        min(max(position.y(), area.top()), last_y),
    )


def prototype_icon() -> QIcon:
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#254341"), 2))
    painter.setBrush(QColor("#e1f4ee"))
    painter.drawEllipse(QRectF(4, 4, 40, 40))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#254341"))
    painter.drawRoundedRect(QRectF(15, 15, 18, 18), 3, 3)
    painter.end()
    return QIcon(pixmap)


def default_state_path() -> Path:
    app_data = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    return app_data / "SamoyedDesktopPet" / "state.json"


def default_artwork_dir() -> Path:
    root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    return root / "assets" / "pet"


def load_reminders(state: dict) -> list[Reminder]:
    reminders = []
    records = state.get("reminders")
    if not isinstance(records, list):
        return reminders
    for record in records:
        try:
            reminders.append(Reminder.from_dict(record))
        except ValueError:
            continue
    return reminders


def default_weather_fetch(url: str) -> dict:
    from urllib.request import Request, urlopen

    request = Request(url, headers={"User-Agent": "SamoyedDesktopPet/0.3"})
    with urlopen(request, timeout=10) as response:
        if response.status < 200 or response.status >= 300:
            raise OSError(f"天气服务返回 HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


class PetWindow(QWidget):
    closed = Signal()

    def __init__(
        self,
        settings: QSettings,
        *,
        focus_timer: FocusTimer | None = None,
        state_store: StateStore | None = None,
        reminder_scheduler: ReminderScheduler | None = None,
        weather_service: WeatherService | None = None,
        artwork_dir: Path | None = None,
    ):
        super().__init__()
        self.settings = settings
        self.state_store = state_store or StateStore(default_state_path())
        state = self.state_store.load()
        self.reminder_scheduler = reminder_scheduler or ReminderScheduler(load_reminders(state))
        self.weather_service = weather_service or WeatherService(default_weather_fetch, datetime.now)
        self.press_point: QPoint | None = None
        self.drag_origin = QPoint()
        self.dragging = False
        self.interaction: str | None = None
        self.artwork = PetArtwork(
            artwork_dir if artwork_dir is not None else default_artwork_dir(), self
        )
        self.artwork.changed.connect(self.update)
        self.artwork.action_finished.connect(self.finish_interaction)

        self.setWindowTitle(APP_NAME)
        self.setAccessibleName(APP_NAME)
        self.setAccessibleDescription("拖动调整位置，右键打开菜单")
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
        self.setWindowFlags(flags)
        self.setWindowFlag(
            Qt.WindowType.WindowStaysOnTopHint,
            self.settings.value("alwaysOnTop", True, type=bool),
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(PET_WINDOW_SIZE)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.bubble = SpeechBubble(self)
        self.bubble.acknowledged.connect(self.dismiss_bubble)
        self.reminder_message = ""
        self.focus_message = ""
        self.weather_message = ""
        self.weather_display_timer = QTimer(self)
        self.weather_display_timer.setSingleShot(True)
        self.weather_display_timer.setInterval(8000)
        self.weather_display_timer.timeout.connect(self.clear_weather_message)
        self.displayed_message = None

        self.menu = QMenu(self)
        self.menu.setFont(interface_font())
        self.topmost_action = self.menu.addAction("窗口置顶")
        self.topmost_action.setCheckable(True)
        self.topmost_action.setChecked(bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
        self.topmost_action.toggled.connect(self.set_topmost)
        self.visibility_action = self.menu.addAction("隐藏桌宠", self.toggle_visibility)
        self.menu.addAction("恢复默认位置", self.reset_position)
        self.eat_action = self.menu.addAction("吃饭", self.start_eating)
        self.menu.aboutToShow.connect(self.update_menu)

        icon = QIcon(str(default_artwork_dir().parent / "samoyed-icon.png"))
        if icon.isNull():
            icon = prototype_icon()
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(APP_NAME)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.menu.addSeparator()
        timer = focus_timer or FocusTimer()
        timer.restore(state.get("focus"))
        self.focus = FocusControls(self, self.menu, self.tray, timer)
        self.focus.menu.setFont(self.menu.font())
        self.focus.duration_dialog.setFont(interface_font())
        QApplication.styleHints().colorSchemeChanged.connect(self.apply_popup_theme)
        self.apply_popup_theme()
        self.menu.addSeparator()
        self.menu.addAction("查天气", self.check_weather)
        self.settings_action = self.menu.addAction("打开设置", self.open_settings)
        self.menu.addSeparator()
        self.menu.addAction("退出", self.close)
        self.tray.show()
        self.update_menu()

        self.settings_panel = SettingsPanel(
            self.state_store,
            self.weather_service,
            self.reminder_scheduler,
            self,
        )
        self.focus.set_default_minutes(self.settings_panel.focus_minutes.value())
        self.settings_panel.default_minutes_changed.connect(self.focus.set_default_minutes)
        self.focus.state_changed.connect(self.persist_focus)
        self.settings_panel.bind_focus(self.focus)
        self.settings_panel.weather_started.connect(self.show_weather_loading)
        self.settings_panel.weather_resolved.connect(self.show_weather_result)
        self.settings_panel.city_combo.currentTextChanged.connect(self.clear_weather_message)
        self.focus.completed.connect(self.show_focus_completion)
        self.focus.status_changed.connect(self.update_artwork)
        self.settings_panel.rain_changed.connect(self.update_artwork)
        self.focus.update(missed=True)
        self.reminder_timer = QTimer(self)
        self.reminder_timer.setInterval(500)
        self.reminder_timer.timeout.connect(self.poll_reminders)
        self.poll_reminders(missed=True)
        self.reminder_timer.start()

        self.restore_position()
        app = QApplication.instance()
        for screen in app.screens():
            screen.availableGeometryChanged.connect(self.recover_position)
        app.screenAdded.connect(self.on_screen_added)
        app.screenRemoved.connect(self.recover_position)

    def apply_popup_theme(self, scheme=None):
        if scheme is None:
            scheme = QApplication.styleHints().colorScheme()
        dark = scheme == Qt.ColorScheme.Dark
        self.menu.setStyleSheet(menu_styles(dark))
        self.focus.duration_dialog.setStyleSheet(panel_styles(dark))

    def open_settings(self):
        self.settings_panel.refresh_reminders()
        self.settings_panel.show()
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            self.settings_panel.fit_to_screen(screen.availableGeometry())
        self.settings_panel.raise_()
        self.settings_panel.activateWindow()

    def start_eating(self):
        if not self.eat_action.isEnabled():
            return
        self.interaction = "eat"
        self.update_artwork()
        if self.isHidden():
            self.show_pet()

    def finish_interaction(self):
        self.interaction = None
        self.update_artwork()

    def check_weather(self):
        if self.settings_panel.refresh_button.isEnabled():
            self.settings_panel.refresh_weather()

    def show_weather_loading(self, city: str):
        self.weather_display_timer.stop()
        self.weather_message = f"正在查询{city}天气…"
        self.refresh_bubble()

    def show_weather_result(self, result: WeatherResult):
        if result.temperature_c is None:
            self.weather_message = f"{result.city} · 查询失败，暂无缓存。"
        else:
            updated = result.observed_at.astimezone().strftime("%m-%d %H:%M")
            cached = f"缓存于 {updated}\n" if result.from_cache else ""
            self.weather_message = (
                f"{result.city} · {result.weather_text} · {result.temperature_c:.1f}°C\n"
                f"{cached}最低 {result.low_c:.1f}°C  最高 {result.high_c:.1f}°C"
            )
        self.weather_display_timer.start()
        self.refresh_bubble()

    def clear_weather_message(self):
        self.weather_display_timer.stop()
        self.weather_message = ""
        self.refresh_bubble()

    def show_focus_completion(self, message: str):
        self.focus_message = message
        self.update_artwork()

    def dismiss_bubble(self):
        if self.reminder_message:
            self.reminder_message = ""
        elif self.focus_message:
            self.focus_message = ""
        else:
            self.clear_weather_message()
            return
        self.update_artwork()

    def refresh_bubble(self):
        if self.reminder_message:
            message = ("桌宠提醒", self.reminder_message, True)
        elif self.focus_message:
            message = ("专注倒计时", self.focus_message, True)
        elif self.weather_message:
            message = ("天气", self.weather_message, True)
        elif self.isVisible() and self.focus.countdown_text:
            message = ("专注倒计时", self.focus.countdown_text, False)
        else:
            self.displayed_message = None
            self.bubble.hide()
            return
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        anchor = self.frameGeometry()
        if self.isHidden() and self.tray.geometry().isValid():
            anchor = self.tray.geometry()
            screen = QApplication.screenAt(anchor.center()) or screen
        elif self.isVisible():
            top = 144 if self.artwork.state == "focus" and self.artwork.frames["focus"] else 63
            anchor.adjust(0, top, 0, -5)
        area = screen.availableGeometry()
        placement = (*message, anchor, area)
        if not self.bubble.isVisible() or self.displayed_message != placement:
            self.bubble.present(*placement)
            self.displayed_message = placement

    def update_artwork(self):
        if self.dragging:
            state = "drag"
        elif self.reminder_message or self.focus_message:
            state = "alert"
        elif self.interaction is not None:
            state = self.interaction
        elif self.focus.timer.active and not self.focus.timer.paused:
            state = "focus"
        elif self.settings_panel.rainy:
            state = "rain"
        else:
            state = "idle"
        if state != self.interaction:
            self.interaction = None
        self.artwork.set_state(state)
        self.update_eat_action()
        self.refresh_bubble()

    def poll_reminders(self, *, missed: bool = False):
        now = datetime.now()
        due = self.reminder_scheduler.due(now)
        if not due:
            return
        delivered = {}
        for reminder in due:
            updated = replace(reminder)
            self.reminder_scheduler.mark_delivered(updated, now)
            delivered[reminder.id] = updated
        records = [
            delivered.get(reminder.id, reminder).to_dict()
            for reminder in self.reminder_scheduler.reminders
        ]
        if not self.settings_panel.save_values(reminders=records):
            return
        for reminder in due:
            updated = delivered[reminder.id]
            reminder.delivered_at = updated.delivered_at
            reminder.next_due = updated.next_due
        self.settings_panel.refresh_reminders()
        lines = [f"已错过 · {reminder.title}" if missed else reminder.title for reminder in due]
        if self.reminder_message:
            lines.insert(0, self.reminder_message)
        self.reminder_message = "\n".join(lines)
        self.update_artwork()

    def persist_focus(self):
        if not self.settings_panel.save_values(focus=self.focus.timer.snapshot()):
            self.tray.showMessage(APP_NAME, "无法保存专注倒计时。")

    def on_screen_added(self, screen):
        screen.availableGeometryChanged.connect(self.recover_position)
        self.recover_position()

    def recover_position(self):
        QTimer.singleShot(0, self, self.keep_on_screen)
        QTimer.singleShot(0, self, self.refresh_bubble)

    def work_areas(self) -> list[QRect]:
        primary = QApplication.primaryScreen()
        return [
            screen.availableGeometry()
            for screen in [primary, *(screen for screen in QApplication.screens() if screen != primary)]
            if screen is not None
        ]

    def default_position(self, area: QRect) -> QPoint:
        margin = 24
        return QPoint(area.right() - self.width() - margin + 1, area.bottom() - self.height() - margin + 1)

    def restore_position(self):
        areas = self.work_areas()
        if areas:
            saved = self.settings.value("position")
            position = saved - PET_POSITION_OFFSET if isinstance(saved, QPoint) else self.default_position(areas[0])
            self.move(visible_position(position, self.size(), areas))

    def keep_on_screen(self):
        areas = self.work_areas()
        if areas:
            self.move(visible_position(self.pos(), self.size(), areas))

    def save_position(self):
        # Store the original sprite's top-left so older settings retain their visual position.
        self.settings.setValue("position", self.pos() + PET_POSITION_OFFSET)
        self.settings.sync()

    def reset_position(self):
        areas = self.work_areas()
        if areas:
            self.move(visible_position(self.default_position(areas[0]), self.size(), areas))
            self.save_position()
        self.show_pet()

    def show_pet(self):
        self.keep_on_screen()
        self.show()
        self.raise_()
        self.update_menu()

    def set_topmost(self, enabled: bool):
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if was_visible:
            self.show_pet()
        self.settings.setValue("alwaysOnTop", enabled)
        self.settings.sync()

    def update_menu(self):
        visible = self.isVisible()
        self.visibility_action.setText("隐藏桌宠" if visible else "显示桌宠")
        self.visibility_action.setEnabled(not visible or QSystemTrayIcon.isSystemTrayAvailable())
        self.update_eat_action()

    def update_eat_action(self):
        self.eat_action.setEnabled(
            bool(self.artwork.frames["eat"]) and self.artwork.state not in ("eat", "drag", "alert")
        )

    def toggle_visibility(self):
        if self.isHidden():
            self.show_pet()
        elif QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            self.update_menu()

    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_pet()

    def contextMenuEvent(self, event):
        self.menu.popup(event.globalPos())
        event.accept()

    def showEvent(self, event):
        super().showEvent(event)
        self.artwork.set_visible(True)
        self.refresh_bubble()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.artwork.set_visible(False)
        self.refresh_bubble()

    def moveEvent(self, event):
        super().moveEvent(event)
        self.refresh_bubble()

    def frame_target(self, source_size: QSize, state: str) -> QRectF:
        size = source_size.scaled(PET_SIZE, Qt.AspectRatioMode.KeepAspectRatio)
        scale, anchor = ANIMATION_SCALES.get(state, (1.0, 1.0))
        width, height = size.width() * scale, size.height() * scale
        x = (self.width() - width) / 2
        foot = self.height() - PET_BOTTOM_PADDING - size.height() * (1 - anchor)
        return QRectF(x, foot - height * anchor, width, height)

    def paintEvent(self, event):
        painter = QPainter(self)
        frame = self.artwork.pixmap
        if frame is not None:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            state = self.artwork.state if self.artwork.frames[self.artwork.state] else "idle"
            target = self.frame_target(frame.size(), state)
            painter.drawPixmap(target, frame, QRectF(frame.rect()))
            return
        painter.translate(PET_POSITION_OFFSET)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#254341"), 3))
        fill = {
            "idle": "#e1f4ee",
            "click": "#a9d7ca",
            "eat": "#ffe1bf",
            "drag": "#a9d7ca",
            "focus": "#dfeaff",
            "alert": "#ffe1bf",
            "rain": "#ddeef8",
        }[self.artwork.state]
        if self.press_point is not None:
            fill = "#a9d7ca"
        painter.setBrush(QColor(fill))
        painter.drawEllipse(QRectF(16, 16, 112, 112))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#254341"))
        painter.drawRoundedRect(QRectF(54, 54, 36, 36), 5, 5)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.press_point = event.globalPosition().toPoint()
            self.drag_origin = self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.press_point is not None and event.buttons() & Qt.MouseButton.LeftButton:
            offset = event.globalPosition().toPoint() - self.press_point
            if not self.dragging and offset.manhattanLength() >= QApplication.startDragDistance():
                self.dragging = True
                self.update_artwork()
            if self.dragging:
                self.move(self.drag_origin + offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.press_point is not None:
            if self.dragging:
                self.keep_on_screen()
                self.save_position()
            elif self.interaction != "eat":
                self.interaction = "click"
            self.press_point = None
            self.dragging = False
            self.update_artwork()
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def closeEvent(self, event):
        self.reminder_timer.stop()
        self.focus.refresh.stop()
        self.focus.duration_dialog.hide()
        self.weather_display_timer.stop()
        self.weather_message = self.focus_message = self.reminder_message = ""
        self.bubble.hide()
        self.settings_panel.close()
        self.tray.hide()
        super().closeEvent(event)
        self.closed.emit()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationDisplayName(APP_NAME)
    store = StateStore(default_state_path())
    try:
        store.path.parent.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(store.path.with_suffix(".lock")))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            if lock.error() == QLockFile.LockError.LockFailedError:
                return 0
            raise OSError("Cannot lock the data directory.")
    except OSError:
        QMessageBox.warning(None, APP_NAME, "无法写入桌宠数据目录，请检查 Windows 用户目录权限。")
        return 1
    settings = QSettings(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, "SamoyedDesktopPet", "Prototype"
    )
    app.setQuitOnLastWindowClosed(False)
    try:
        window = PetWindow(settings, state_store=store)
        window.closed.connect(app.quit)
        window.show_pet()
        return app.exec()
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
