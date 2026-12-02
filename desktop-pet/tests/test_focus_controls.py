import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog

from app_state import StateStore
from desktop_pet import PetWindow
from focus_timer import FocusTimer


class FocusControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        settings = QSettings(str(Path(folder.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.now = 500.0
        self.window = PetWindow(
            settings, focus_timer=FocusTimer(lambda: self.now),
            state_store=StateStore(Path(folder.name) / "state.json"),
        )
        self.addCleanup(self.window.close)
        self.window.show_pet()
        self.menu = next(action.menu() for action in self.window.menu.actions() if action.menu())

    def action(self, text):
        return next(action for action in self.menu.actions() if action.text() == text)

    def test_preset_and_pause_resume_cancel_are_available_from_menu(self):
        self.assertIs(self.window.tray.contextMenu(), self.window.menu)
        self.action("开始 25 分钟").trigger()
        self.assertIn("25:00", self.menu.title())
        self.action("暂停").trigger()
        self.now += 1800
        self.assertIn("已暂停 25:00", self.menu.title())
        self.action("继续").trigger()
        self.action("取消").trigger()
        self.assertEqual(self.menu.title(), "专注倒计时")
        self.assertTrue(self.action("开始 25 分钟").isEnabled())

    def test_custom_duration_uses_the_dialog_value(self):
        self.action("自定义时长…").trigger()
        self.app.processEvents()
        dialog = self.window.findChild(QInputDialog)
        self.assertTrue(dialog.isVisible())
        dialog.setIntValue(3)
        dialog.accept()
        self.assertIn("03:00", self.menu.title())

    def test_completion_appears_with_pet_hidden_and_does_not_repeat(self):
        self.action("开始 25 分钟").trigger()
        self.window.visibility_action.trigger()
        self.assertTrue(self.window.isHidden())
        self.now += 1800
        alert = self.window.bubble
        for _ in range(20):
            if alert.isVisible():
                break
            QTest.qWait(50)
        self.assertTrue(alert.isVisible())
        self.assertIn("专注时间到", alert.text())
        self.assertTrue(self.window.isHidden())
        alert.accept()
        QTest.qWait(250)
        self.assertFalse(alert.isVisible())
        self.assertTrue(self.action("开始 25 分钟").isEnabled())
