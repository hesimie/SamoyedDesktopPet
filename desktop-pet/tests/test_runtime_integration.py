import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app_state import StateStore
from desktop_pet import PetWindow
from reminders import Reminder, ReminderScheduler
from weather import WeatherResult


class FakeWeather:
    def fetch(self, city):
        return WeatherResult(city, 19, 23, 11, "多云", datetime.now(), False, "", 2)


class RuntimeIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.state_path = Path(self.folder.name) / "state.json"
        due = datetime.now().replace(microsecond=0)
        reminder = Reminder("now", "站起来", due, False)
        self.store = StateStore(self.state_path)
        self.store.save({
            "city": "杭州",
            "reminders": [reminder.to_dict()],
        })
        self.scheduler = ReminderScheduler([reminder])
        self.settings = QSettings(
            str(Path(self.folder.name) / "window.ini"), QSettings.Format.IniFormat
        )
        self.window = PetWindow(
            self.settings,
            state_store=self.store,
            reminder_scheduler=self.scheduler,
            weather_service=FakeWeather(),
        )
        self.addCleanup(self.window.close)
        self.window.show_pet()
        self.app.processEvents()

    def test_settings_action_opens_panel(self):
        self.window.settings_action.trigger()
        self.app.processEvents()
        self.assertTrue(self.window.settings_panel.isVisible())

    def test_weather_menu_shows_results_in_bubble_for_the_city_set_in_settings(self):
        self.window.bubble.accept()
        self.window.settings_panel.city_combo.setCurrentText("上海")
        action = next((item for item in self.window.menu.actions() if item.text() == "查天气"), None)
        self.assertIsNotNone(action)
        action.trigger()
        self.assertIn("查询", self.window.bubble.text())
        for _ in range(30):
            if "19" in self.window.bubble.text():
                break
            QTest.qWait(20)
        self.assertTrue(self.window.bubble.isVisible())
        self.assertIn("上海", self.window.bubble.text())
        self.assertIn("19.0", self.window.bubble.text())
        self.assertFalse(self.window.settings_panel.isVisible())

    def test_reminder_bubble_takes_priority_then_reveals_countdown(self):
        self.window.focus.start(2)
        self.assertIn("站起来", self.window.bubble.text())
        self.window.bubble.accept()
        self.assertTrue(self.window.bubble.isVisible())
        self.assertIn("02:00", self.window.bubble.text())
        self.window.focus.pause()
        self.assertIn("已暂停", self.window.bubble.text())
        self.window.focus.cancel()
        self.assertFalse(self.window.bubble.isVisible())

    def test_due_reminder_is_shown_once_by_runtime_timer(self):
        self.window.reminder_timer.start(1)
        QTest.qWait(50)
        self.assertTrue(self.window.bubble.isVisible())
        self.assertIn("站起来", self.window.bubble.text())
        self.window.bubble.accept()
        QTest.qWait(50)
        self.assertFalse(self.window.bubble.isVisible())
        self.assertEqual(self.scheduler.reminders[0].next_due, None)
