import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSettings, QSize, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app_state import StateStore
from desktop_pet import PetWindow
from focus_timer import FocusTimer


class PetDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.art = self.root / "art"
        for name, colors in {
            "idle": ["#114433"],
            "click": ["#aa3344", "#aa3344", "#aa3344", "#aa3344"],
            "eat": ["#9b641f", "#a87526"],
            "drag": ["#443311"],
            "focus": ["#2233cc"],
            "alert": ["#cc5522"],
            "rain": ["#217aa0"],
            "walk": ["#429a5a", "#327f47"],
        }.items():
            directory = self.art / name
            directory.mkdir(parents=True)
            for index, color in enumerate(colors):
                frame = QImage(144, 144, QImage.Format.Format_ARGB32)
                frame.fill(Qt.GlobalColor.transparent)
                for y in range(64, 80):
                    for x in range(64, 80):
                        frame.setPixelColor(x, y, QColor(color))
                self.assertTrue(frame.save(str(directory / f"{index:03}.png")))
        settings = QSettings(str(self.root / "window.ini"), QSettings.Format.IniFormat)
        self.now = 10.0
        self.pet = PetWindow(settings, state_store=StateStore(self.root / "state.json"),
                             focus_timer=FocusTimer(lambda: self.now), artwork_dir=self.art)
        self.addCleanup(self.pet.close)
        self.pet.show_pet()

    def displayed_color(self):
        image = self.pet.grab().toImage()
        artwork = self.pet.artwork
        target = self.pet.frame_target(artwork.pixmap.size(), artwork.state)
        return image.pixelColor(target.center().toPoint()).name()

    def test_scaled_frames_fit_the_window_and_keep_their_foot_anchor(self):
        sizes = QSize(432, 576)
        idle = self.pet.frame_target(sizes, "idle")
        for state, multiplier, foot in (("click", 1.1, 0.955), ("drag", 1.2, 0.875),
                                       ("focus", 1.5, 0.955)):
            with self.subTest(state=state):
                target = self.pet.frame_target(sizes, state)
                self.assertAlmostEqual(target.width(), idle.width() * multiplier)
                self.assertAlmostEqual(target.height(), idle.height() * multiplier)
                self.assertAlmostEqual(target.top() + target.height() * foot,
                                       idle.top() + idle.height() * foot)
                self.assertTrue(self.pet.rect().contains(target.toAlignedRect()))
        self.assertEqual(self.pet.frame_target(sizes, "rain"), idle)

    def test_click_returns_to_idle_without_changing_position(self):
        original_position = self.pet.pos()
        self.assertEqual(self.displayed_color(), "#114433")
        QTest.mouseClick(self.pet, Qt.MouseButton.LeftButton, pos=self.pet.rect().center())
        self.assertEqual(self.displayed_color(), "#aa3344")
        for _ in range(20):
            if self.displayed_color() == "#114433":
                break
            QTest.qWait(50)
        self.assertEqual(self.displayed_color(), "#114433")
        self.assertEqual(self.pet.pos(), original_position)

    def test_settings_menu_restores_a_minimized_settings_window(self):
        panel = self.pet.settings_panel
        panel.showMinimized()
        self.assertTrue(panel.isMinimized())
        menu = self.pet.menu
        menu.popup(self.pet.mapToGlobal(self.pet.rect().center()))
        self.app.processEvents()
        action_rect = menu.actionGeometry(self.pet.settings_action)
        self.assertTrue(action_rect.isValid())
        QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=action_rect.center())
        self.assertTrue(panel.isVisible())
        self.assertFalse(panel.isMinimized())

    def test_random_walk_animates_frames_during_movement_and_restores_idle(self):
        original_position = self.pet.pos()
        self.pet.random_actions_action.setChecked(True)
        with patch("desktop_pet.choice", side_effect=lambda options: options[-1]):
            self.pet.run_random_action()
        self.assertEqual(self.displayed_color(), "#429a5a")
        self.pet.artwork.advance()
        self.assertEqual(self.displayed_color(), "#327f47")
        animation = self.pet.walk_animation
        animation.setCurrentTime(animation.duration())
        self.assertNotEqual(self.pet.pos(), original_position)
        self.assertEqual(self.displayed_color(), "#114433")

    def test_reminder_interrupts_walk_and_stops_movement(self):
        self.pet.start_walking()
        self.assertEqual(self.displayed_color(), "#429a5a")
        self.pet.reminder_message = "站起来"
        self.pet.update_artwork()
        stopped_at = self.pet.pos()
        QTest.qWait(80)
        self.assertEqual(self.pet.pos(), stopped_at)
        self.assertEqual(self.displayed_color(), "#cc5522")

    def test_focus_controls_in_settings_drive_animation_and_countdown(self):
        self.pet.open_settings()
        panel = self.pet.settings_panel
        panel.navigation.setCurrentRow(1)
        self.assertTrue(panel.focus_start.isVisible())
        panel.focus_start.click()
        self.assertEqual(self.displayed_color(), "#2233cc")
        self.assertEqual(panel.focus_clock.text(), "25:00")
        panel.focus_pause.click()
        self.assertTrue(self.pet.focus.timer.paused)
        self.now += 1800
        panel.focus_pause.click()
        self.now += 1500
        self.pet.focus.update()
        self.assertEqual(self.displayed_color(), "#cc5522")
        self.pet.bubble.accept()
        self.assertEqual(self.displayed_color(), "#114433")

    def test_eat_menu_plays_once_and_returns_to_focus(self):
        self.pet.settings_panel.focus_start.click()
        self.assertEqual(self.displayed_color(), "#2233cc")
        menu = self.pet.tray.contextMenu()
        actions = [action for action in menu.actions() if action.text() == "吃饭"]
        self.assertEqual(len(actions), 1)
        action = actions[0]
        action.trigger()
        self.assertEqual(self.displayed_color(), "#9b641f")
        self.assertFalse(action.isEnabled())
        QTest.mouseClick(self.pet, Qt.MouseButton.LeftButton, pos=self.pet.rect().center())
        self.assertEqual(self.displayed_color(), "#9b641f")
        self.pet.artwork.advance()
        self.assertEqual(self.displayed_color(), "#a87526")
        self.pet.artwork.advance()
        self.assertEqual(self.displayed_color(), "#2233cc")
        self.assertTrue(action.isEnabled())

    def test_eat_menu_shows_hidden_pet_and_reminder_takes_priority(self):
        actions = [action for action in self.pet.menu.actions() if action.text() == "吃饭"]
        self.assertEqual(len(actions), 1)
        action = actions[0]
        self.pet.hide()
        action.trigger()
        self.assertTrue(self.pet.isVisible())
        self.assertEqual(self.displayed_color(), "#9b641f")
        self.pet.reminder_message = "站起来"
        self.pet.update_artwork()
        self.assertEqual(self.displayed_color(), "#cc5522")
        self.assertFalse(action.isEnabled())
        self.pet.bubble.accept()
        self.assertEqual(self.displayed_color(), "#114433")
        self.assertTrue(action.isEnabled())

    def test_drag_uses_its_own_frame_and_does_not_trigger_click(self):
        center = self.pet.rect().center()
        offset = QPoint(24, 12)
        QTest.mousePress(self.pet, Qt.MouseButton.LeftButton, pos=center)
        event = QMouseEvent(
            QEvent.Type.MouseMove, QPointF(center + offset),
            QPointF(self.pet.mapToGlobal(center) + offset),
            Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        self.app.sendEvent(self.pet, event)
        self.assertEqual(self.displayed_color(), "#443311")
        QTest.mouseRelease(self.pet, Qt.MouseButton.LeftButton, pos=center)
        self.assertEqual(self.displayed_color(), "#114433")

    def test_frame_without_transparent_pixels_cannot_replace_idle(self):
        opaque = QImage(144, 144, QImage.Format.Format_ARGB32)
        opaque.fill(QColor("#111111"))
        opaque.setPixelColor(0, 0, QColor(17, 17, 17, 250))
        self.assertTrue(opaque.save(str(self.art / "idle" / "000.png")))
        settings = QSettings(str(self.root / "window.ini"), QSettings.Format.IniFormat)
        window = PetWindow(settings, state_store=StateStore(self.root / "other.json"),
                           artwork_dir=self.art)
        self.addCleanup(window.close)
        self.assertIsNone(window.artwork.pixmap)

    def test_quick_duration_change_updates_idle_clock(self):
        self.pet.settings_panel.focus_minutes.setValue(12)
        self.assertEqual(self.pet.settings_panel.focus_clock.text(), "12:00")

    def test_cached_rain_uses_weather_artwork_with_focus_taking_priority(self):
        from datetime import datetime
        from weather import WeatherResult

        weather = WeatherResult("杭州", 16, 19, 14, "中雨", datetime.now(), False, "", 63)
        panel = self.pet.settings_panel
        panel.city_combo.setCurrentText("杭州")
        panel.weather_finished("杭州", weather)
        self.assertEqual(self.displayed_color(), "#217aa0")
        self.pet.focus.start_preset()
        self.assertEqual(self.displayed_color(), "#2233cc")
        self.pet.focus.cancel()
        self.assertEqual(self.displayed_color(), "#217aa0")
        panel.city_combo.setCurrentText("上海")
        self.assertEqual(self.displayed_color(), "#114433")
        panel.city_combo.setCurrentText("杭州")
        self.assertEqual(self.displayed_color(), "#217aa0")

    def test_settings_can_fit_a_short_scaled_desktop(self):
        panel = self.pet.settings_panel
        area = QRect(-900, 0, 960, 500)
        panel.navigation.setCurrentRow(2)
        panel.show()
        self.app.processEvents()
        panel.fit_to_screen(area)
        self.app.processEvents()
        self.assertTrue(area.contains(panel.frameGeometry()))
        self.assertTrue(panel.add_button.isVisible())
