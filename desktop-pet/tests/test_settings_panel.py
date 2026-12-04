import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app_state import StateStore
from reminders import ReminderScheduler
from settings_panel import SettingsPanel
from weather import WeatherResult


class FakeWeather:
    def __init__(self):
        self.cities = []

    def fetch(self, city):
        self.cities.append(city)
        return WeatherResult(
            city=city,
            temperature_c=23.5,
            high_c=28.0,
            low_c=17.0,
            weather_text="晴朗",
            observed_at=datetime(2026, 12, 2, 10, tzinfo=timezone.utc),
            from_cache=False,
            error="",
        )


class SettingsPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = StateStore(Path(self.folder.name) / "state.json")
        self.store.save({"city": "杭州", "reminders": []})
        self.scheduler = ReminderScheduler([])
        self.weather = FakeWeather()
        self.panel = SettingsPanel(self.store, self.weather, self.scheduler)
        self.addCleanup(self.panel.close)
        self.panel.show()
        self.app.processEvents()

    def test_weather_defaults_to_shanghai_without_a_saved_city(self):
        self.store.save({})
        panel = SettingsPanel(self.store, self.weather, self.scheduler)
        self.addCleanup(panel.close)
        self.assertEqual(panel.city_combo.currentText(), "上海")
        self.assertEqual(self.panel.city_combo.currentText(), "杭州")

    def test_refresh_weather_shows_result_and_persists_selected_city(self):
        self.panel.city_combo.setCurrentText("上海")
        self.panel.refresh_weather()
        for _ in range(50):
            if self.panel.refresh_button.isEnabled():
                break
            QTest.qWait(20)
        self.assertEqual(self.panel.weather_temperature.text(), "23.5°")
        self.assertEqual(self.weather.cities, ["上海"])
        self.assertEqual(self.store.load()["city"], "上海")

    def test_add_and_delete_reminder_updates_scheduler_and_state(self):
        self.panel.title_input.setText("站起来活动")
        self.panel.due_input.setDateTime(QDateTime(2026, 12, 2, 18, 0, 0))
        self.panel.add_reminder()
        self.assertEqual(len(self.scheduler.reminders), 1)
        self.assertEqual(self.scheduler.reminders[0].title, "站起来活动")
        self.assertEqual(len(self.store.load()["reminders"]), 1)

        self.panel.reminder_list.setCurrentRow(0)
        self.panel.delete_selected()
        self.assertEqual(self.scheduler.reminders, [])
        self.assertEqual(self.store.load()["reminders"], [])

    def test_invalid_empty_title_is_reported_without_adding(self):
        self.panel.due_input.setDateTime(QDateTime(2026, 12, 2, 18, 0, 0))
        self.panel.add_reminder()
        self.assertEqual(self.scheduler.reminders, [])
        self.assertIn("标题", self.panel.status_label.text())

    def test_edit_changes_existing_reminder_without_adding_another(self):
        self.panel.title_input.setText("喝水")
        self.panel.add_reminder()
        original_id = self.scheduler.reminders[0].id
        self.panel.reminder_list.setCurrentRow(0)
        self.panel.title_input.setText("带水杯")
        self.panel.repeat_check.setChecked(True)
        self.panel.edit_button.click()
        records = self.store.load()["reminders"]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], original_id)
        self.assertEqual(records[0]["title"], "带水杯")
        self.assertTrue(records[0]["repeat_daily"])

    def test_system_status_page_exposes_metrics(self):
        self.panel.navigation.setCurrentRow(3)
        self.assertTrue(self.panel.status_cpu.isVisible())
        self.assertEqual(self.panel.status_cpu.text(), "—")
        self.assertEqual(self.panel.status_network.text(), "—")
        self.assertTrue(self.panel.metrics_timer.isActive())
        QTest.qWait(self.panel.metrics_timer.interval() + 100)
        self.assertRegex(self.panel.status_cpu.text(), r"^\d{1,3}%$")
        self.assertRegex(self.panel.status_memory.text(), r"^\d{1,3}%$")
        self.assertIn("B/s", self.panel.status_network.text())
        self.assertNotEqual(self.panel.status_battery.text(), "—")
        self.panel.navigation.setCurrentRow(0)
        self.assertFalse(self.panel.metrics_timer.isActive())

    def test_appearance_choice_applies_and_survives_reopening(self):
        hints = self.app.styleHints()
        self.addCleanup(hints.setColorScheme, Qt.ColorScheme.Unknown)
        appearance = self.panel.navigation.findItems("外观", Qt.MatchFlag.MatchExactly)[0]
        self.panel.navigation.setCurrentItem(appearance)
        combo = self.panel.theme_combo
        self.assertTrue(combo.isVisible())
        combo.setCurrentIndex(combo.findData("dark"))
        self.assertEqual(hints.colorScheme(), Qt.ColorScheme.Dark)
        self.assertTrue(self.panel.dark)
        reopened = SettingsPanel(self.store, self.weather, self.scheduler)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.theme_combo.currentData(), "dark")
        reopened.theme_combo.setCurrentIndex(reopened.theme_combo.findData("light"))
        self.assertEqual(hints.colorScheme(), Qt.ColorScheme.Light)
        self.assertFalse(reopened.dark)
        reopened.theme_combo.setCurrentIndex(reopened.theme_combo.findData("system"))
        self.assertEqual(self.store.load()["theme"], "system")
