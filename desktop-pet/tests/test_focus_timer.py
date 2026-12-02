import unittest

from focus_timer import FocusTimer


class FocusTimerTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.timer = FocusTimer(lambda: self.now)

    def test_expiration_after_event_loop_gap_is_reported_once(self):
        self.timer.start(60)
        self.now += 120
        self.assertTrue(self.timer.poll())
        self.assertFalse(self.timer.poll())
        self.assertFalse(self.timer.active)
        self.assertEqual(self.timer.remaining_seconds, 0)

    def test_pause_excludes_elapsed_time_and_resume_uses_remaining_duration(self):
        self.timer.start(60)
        self.now += 12.25
        self.timer.pause()
        self.now += 100
        self.assertTrue(self.timer.paused)
        self.assertEqual(self.timer.remaining_seconds, 48)
        self.assertFalse(self.timer.poll())
        self.timer.resume()
        self.now += 47.5
        self.assertFalse(self.timer.poll())
        self.now += 0.25
        self.assertTrue(self.timer.poll())

    def test_pause_at_deadline_leaves_the_completion_available(self):
        self.timer.start(60)
        self.now += 60
        self.timer.pause()
        self.assertFalse(self.timer.paused)
        self.assertTrue(self.timer.poll())

    def test_cancel_while_paused_clears_the_countdown(self):
        self.timer.start(60)
        self.timer.pause()
        self.timer.cancel()
        self.timer.resume()
        self.now += 100
        self.assertFalse(self.timer.active)
        self.assertEqual(self.timer.remaining_seconds, 0)
        self.assertFalse(self.timer.poll())
