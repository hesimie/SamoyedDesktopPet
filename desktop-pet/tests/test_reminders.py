import unittest
from datetime import datetime, timedelta

from reminders import Reminder, ReminderScheduler


class ReminderTests(unittest.TestCase):
    def test_one_shot_is_due_then_is_not_due_after_delivery(self):
        due = datetime(2026, 12, 2, 9, 30)
        reminder = Reminder("one", "完成计划", due, False)
        scheduler = ReminderScheduler([reminder])
        self.assertEqual(scheduler.due(due + timedelta(minutes=1)), [reminder])
        scheduler.mark_delivered(reminder, due + timedelta(minutes=1))
        self.assertEqual(scheduler.due(due + timedelta(minutes=2)), [])

    def test_daily_reminder_rolls_to_next_day_after_delivery(self):
        due = datetime(2026, 12, 2, 9, 30)
        reminder = Reminder("daily", "喝水", due, True)
        scheduler = ReminderScheduler([reminder])
        scheduler.mark_delivered(reminder, due + timedelta(minutes=1))
        self.assertEqual(reminder.next_due, datetime(2026, 12, 3, 9, 30))
        self.assertEqual(scheduler.due(datetime(2026, 12, 3, 9, 29)), [])
        self.assertEqual(scheduler.due(datetime(2026, 12, 3, 9, 30)), [reminder])

    def test_invalid_record_is_rejected(self):
        with self.assertRaises(ValueError):
            Reminder.from_dict({"id": "bad", "title": "", "due_at": "broken"})
