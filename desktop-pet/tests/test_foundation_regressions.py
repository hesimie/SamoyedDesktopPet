import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app_state import StateStore
from desktop_pet import PetWindow, load_reminders
from focus_timer import FocusTimer
from reminders import Reminder
from weather import WeatherService


class FoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = StateStore(Path(folder.name) / "state.json")
        self.settings = QSettings(str(Path(folder.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.mono = 100
        self.wall = 1000

    def open_pet(self, weather=None):
        timer = FocusTimer(lambda: self.mono, wall_clock=lambda: self.wall)
        window = PetWindow(self.settings, state_store=self.store, focus_timer=timer, weather_service=weather)
        self.addCleanup(window.close)
        window.show_pet()
        return window

    def test_focus_resumes_after_reopen_and_expired_state_is_consumed(self):
        window = self.open_pet()
        window.focus.start(2)
        window.close()
        self.wall += 90
        window = self.open_pet()
        self.assertEqual(window.focus.timer.remaining_seconds, 30)
        window.close()
        self.wall += 40
        window = self.open_pet()
        self.assertTrue(window.bubble.isVisible())
        self.assertIn("上次专注倒计时已结束", window.bubble.text())
        window.close()
        self.assertFalse(self.open_pet().bubble.isVisible())

    def test_paused_focus_and_default_duration_survive_reopening(self):
        window = self.open_pet()
        window.settings_panel.focus_minutes.setValue(3)
        window.focus.start_preset()
        self.mono += 20
        self.wall += 20
        window.focus.pause()
        window.close()
        self.wall += 1000
        window = self.open_pet()
        self.assertTrue(window.focus.timer.paused)
        self.assertEqual(window.focus.timer.remaining_seconds, 160)
        self.assertEqual(window.settings_panel.focus_minutes.value(), 3)

    def test_all_due_reminders_are_shown_and_never_reappear_on_reopen(self):
        self.store.save({"reminders": [
            Reminder(key, title, datetime(2000, 1, 1), False).to_dict()
            for key, title in (("a", "喝水"), ("b", "站起来"))
        ]})
        window = self.open_pet()
        self.assertIn("喝水", window.bubble.text())
        self.assertIn("站起来", window.bubble.text())
        self.assertIn("已错过", window.bubble.text())
        window.close()
        self.assertFalse(self.open_pet().bubble.isVisible())

    def test_bad_reminder_rows_cannot_break_startup(self):
        self.assertEqual(load_reminders({"reminders": None}), [])
        record = Reminder("a", "正常", datetime(2000, 1, 1), False).to_dict()
        raw = [None, {**record, "repeat_daily": "false"}, record]
        self.assertEqual(load_reminders({"reminders": raw}), [Reminder.from_dict(record)])

    def test_weather_cache_survives_restart_and_city_saves_without_refresh(self):
        def online(_):
            return {"current": {"temperature_2m": 21, "weather_code": 1},
                    "daily": {"temperature_2m_max": [24], "temperature_2m_min": [12]}}

        def offline(_):
            raise OSError("offline")

        window = self.open_pet(WeatherService(online, datetime.now))
        panel = window.settings_panel
        panel.city_combo.setCurrentText("上海")
        self.assertEqual(self.store.load()["city"], "上海")
        panel.refresh_weather()
        for _ in range(50):
            if panel.refresh_button.isEnabled():
                break
            QTest.qWait(20)
        self.assertEqual(panel.weather_temperature.text(), "21.0°")
        window.close()
        window = self.open_pet(WeatherService(offline, datetime.now))
        self.assertEqual(window.settings_panel.weather_temperature.text(), "21.0°")
        self.assertIn("缓存", window.settings_panel.weather_summary.text())
