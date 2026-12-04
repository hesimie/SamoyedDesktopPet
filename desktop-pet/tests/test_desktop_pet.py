import ctypes
import os
import subprocess
import sys
import tempfile
import unittest
from ctypes import wintypes
from pathlib import Path
from unittest.mock import patch

import desktop_pet as pet
from app_state import StateStore

from PySide6.QtCore import QAbstractAnimation, QEvent, QPoint, QPointF, QRect, QSettings, QSize, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget




class PlacementTests(unittest.TestCase):
    def test_keeps_position_on_a_monitor_to_the_left(self):
        primary = QRect(0, 0, 1280, 680)
        left = QRect(-900, 0, 900, 600)
        position = QPoint(-700, 150)
        self.assertEqual(
            pet.visible_position(position, QSize(144, 144), [primary, left]), position
        )

    def test_recovers_position_from_a_removed_monitor(self):
        primary = QRect(0, 0, 1280, 680)
        result = pet.visible_position(QPoint(-700, 150), QSize(144, 144), [primary])
        self.assertTrue(primary.contains(QRect(result, QSize(144, 144))))

    def test_clamps_to_the_work_area_when_overlapping_the_taskbar(self):
        primary = QRect(0, 0, 1280, 680)
        result = pet.visible_position(QPoint(200, 600), QSize(144, 144), [primary])
        self.assertEqual(result, QPoint(200, 536))


class AppExitTests(unittest.TestCase):
    def test_duplicate_launch_exits_without_constructing_a_window(self):
        script = """
import sys
from PySide6.QtCore import QLockFile
import desktop_pet

state = desktop_pet.default_state_path()
state.parent.mkdir(parents=True)
lock = QLockFile(str(state.with_suffix(".lock")))
assert lock.tryLock(0)
try:
    desktop_pet.PetWindow = lambda *args, **kwargs: sys.exit(7)
    sys.exit(desktop_pet.main())
finally:
    lock.unlock()
"""
        with tempfile.TemporaryDirectory() as folder:
            env = {**os.environ, "APPDATA": folder}
            result = subprocess.run([sys.executable, "-c", script], env=env, timeout=6, check=False)
        self.assertEqual(result.returncode, 0)

    def test_exit_action_quits_even_when_the_pet_is_hidden(self):
        script = """
from PySide6.QtCore import QSettings, QTimer
import desktop_pet

QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, __import__('sys').argv[1])
desktop_pet.foreground_is_fullscreen = lambda _: False

class ExitFromTray(desktop_pet.PetWindow):
    def show_pet(self):
        super().show_pet()
        self.hide()
        QTimer.singleShot(0, self.menu.actions()[-1].trigger)

desktop_pet.PetWindow = ExitFromTray
raise SystemExit(desktop_pet.main())
"""
        with tempfile.TemporaryDirectory() as folder:
            env = {**os.environ, "APPDATA": folder}
            result = subprocess.run([sys.executable, "-c", script, folder], env=env, timeout=6, check=False)
        self.assertEqual(result.returncode, 0)

class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings_path = str(Path(folder.name) / "settings.ini")
        settings = self.load_settings()
        self.window = self.show_window(settings)
        self.origin = self.window.screen().availableGeometry().center() - QPoint(90, 90)
        self.window.move(self.origin)
        self.app.processEvents()

    def show_window(self, settings):
        window = pet.PetWindow(settings, state_store=StateStore(Path(self.settings_path).with_name("state.json")))
        self.addCleanup(window.close)
        window.show_pet()
        self.app.processEvents()
        return window

    def load_settings(self):
        return QSettings(self.settings_path, QSettings.Format.IniFormat)

    def test_drag_moves_window_and_saves_position_for_reopen(self):
        spot = self.window.rect().center()
        delta = QPoint(58, -41)
        QTest.mousePress(self.window, Qt.MouseButton.LeftButton, pos=spot)
        global_point = self.window.mapToGlobal(spot) + delta
        event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(spot + delta),
            QPointF(global_point),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        self.app.sendEvent(self.window, event)
        QTest.mouseRelease(self.window, Qt.MouseButton.LeftButton, pos=spot)
        self.assertEqual(self.window.pos(), self.origin + delta)
        self.window.close()
        reopened = self.show_window(self.load_settings())
        self.assertEqual(reopened.pos(), self.origin + delta)

    def test_click_does_not_move_window(self):
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, pos=self.window.rect().center())
        self.assertEqual(self.window.pos(), self.origin)

    def test_menu_restores_a_hidden_pet_and_remembers_topmost(self):
        menu = self.window.menu
        topmost = menu.actions()[0]
        topmost.trigger()
        self.assertFalse(self.window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.assertTrue(self.window.isVisible())
        visibility = menu.actions()[1]
        self.assertFalse(self.window.isHidden())
        visibility.trigger()
        self.assertTrue(self.window.isHidden())
        self.assertEqual(visibility.text(), "显示桌宠")
        visibility.trigger()
        self.assertTrue(self.window.isVisible())
        self.window.close()
        reopened = self.show_window(self.load_settings())
        self.assertFalse(reopened.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)

    def test_fullscreen_hides_pet_and_defers_visible_reminders(self):
        with patch("desktop_pet.foreground_is_fullscreen", return_value=True) as fullscreen:
            self.window.poll_fullscreen()
            self.assertTrue(self.window.isHidden())
            self.window.reminder_message = "喝水"
            self.window.refresh_bubble()
            self.assertFalse(self.window.bubble.isVisible())
            fullscreen.return_value = False
            self.window.poll_fullscreen()
            self.assertTrue(self.window.isVisible())
            self.assertTrue(self.window.bubble.isVisible())

    def test_fullscreen_exit_preserves_manual_hide(self):
        with patch("desktop_pet.foreground_is_fullscreen", return_value=True) as fullscreen:
            self.window.poll_fullscreen()
            self.window.visibility_action.trigger()
            fullscreen.return_value = False
            self.window.poll_fullscreen()
            self.assertTrue(self.window.isHidden())

    def test_walk_stays_inside_available_work_area(self):
        area = self.window.screen().availableGeometry()
        origin = QPoint(area.left() + 4, area.top() + 4)
        self.window.move(origin)
        self.window.start_walking()
        animation = self.window.walk_animation
        self.assertEqual(animation.state(), QAbstractAnimation.State.Running)
        animation.setCurrentTime(animation.duration())
        self.assertGreater(self.window.x(), origin.x())
        self.assertTrue(area.contains(self.window.frameGeometry()))
        self.assertIsNone(self.window.settings.value("position"))

    def test_random_feeding_uses_existing_animation(self):
        with patch("desktop_pet.choice", side_effect=lambda candidates: candidates[0]):
            self.window.run_random_action()
        self.assertEqual(self.window.artwork.state, "eat")

    def test_random_actions_action_is_checkable(self):
        self.assertTrue(self.window.random_actions_action.isCheckable())
        self.window.random_actions_action.setChecked(False)
        self.window.random_actions_action.setChecked(True)
        self.assertTrue(self.window.random_action_timer.isActive())
        self.window.random_actions_action.setChecked(False)
        self.assertFalse(self.window.random_action_timer.isActive())

    @unittest.skipUnless(os.name == "nt", "Windows layered-window hit testing")
    def test_transparent_corner_passes_through_to_the_window_underneath(self):
        underlay = QWidget()
        self.addCleanup(underlay.close)
        underlay.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
        )
        underlay.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        underlay.setGeometry(QRect(self.origin, self.window.size()))
        underlay.show()
        underlay.raise_()
        self.window.raise_()
        QTest.qWait(100)

        user32 = ctypes.windll.user32
        user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        user32.ClientToScreen.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.POINT))
        user32.WindowFromPoint.argtypes = (wintypes.POINT,)
        user32.WindowFromPoint.restype = wintypes.HWND
        hwnd = int(self.window.winId())
        client_rect = wintypes.RECT()
        self.assertTrue(user32.GetClientRect(hwnd, ctypes.byref(client_rect)))

        corner = wintypes.POINT(3, 3)
        center = wintypes.POINT(client_rect.right // 2, client_rect.bottom // 2)
        self.assertTrue(user32.ClientToScreen(hwnd, ctypes.byref(corner)))
        self.assertTrue(user32.ClientToScreen(hwnd, ctypes.byref(center)))
        self.assertEqual(user32.WindowFromPoint(center), hwnd)
        self.assertEqual(user32.WindowFromPoint(corner), int(underlay.winId()))


if __name__ == "__main__":
    unittest.main()
