from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any


@dataclass
class Reminder:
    id: str
    title: str
    due_at: datetime
    repeat_daily: bool
    next_due: datetime | None = None
    delivered_at: datetime | None = None

    def __post_init__(self):
        if not self.id or not self.title:
            raise ValueError("Reminder id and title are required.")
        if self.next_due is None and self.delivered_at is None:
            self.next_due = self.due_at

    @classmethod
    def from_dict(cls, record: dict[str, Any]) -> "Reminder":
        try:
            if not isinstance(record, dict):
                raise ValueError("Invalid reminder record.")
            if not isinstance(record.get("id"), str) or not isinstance(record.get("title"), str):
                raise ValueError("Invalid reminder text.")
            if type(record.get("repeat_daily", False)) is not bool:
                raise ValueError("Invalid repeat rule.")
            for field in ("due_at", "next_due", "delivered_at"):
                if record.get(field) and datetime.fromisoformat(record[field]).tzinfo is not None:
                    raise ValueError("Reminder times must be local.")
            return cls(
                id=str(record["id"]),
                title=str(record["title"]),
                due_at=datetime.fromisoformat(str(record["due_at"])),
                repeat_daily=bool(record.get("repeat_daily", False)),
                next_due=(
                    datetime.fromisoformat(str(record["next_due"]))
                    if record.get("next_due") else None
                ),
                delivered_at=(
                    datetime.fromisoformat(str(record["delivered_at"]))
                    if record.get("delivered_at") else None
                ),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid reminder record.") from error

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "due_at": self.due_at.isoformat(),
            "repeat_daily": self.repeat_daily,
            "next_due": self.next_due.isoformat() if self.next_due else None,
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None,
        }


class ReminderScheduler:
    def __init__(self, reminders: list[Reminder]):
        self.reminders = reminders

    def due(self, now: datetime) -> list[Reminder]:
        return [
            reminder for reminder in self.reminders
            if reminder.next_due is not None and reminder.next_due <= now
        ]

    def mark_delivered(self, reminder: Reminder, now: datetime) -> None:
        reminder.delivered_at = now
        if reminder.repeat_daily:
            due = reminder.next_due or reminder.due_at
            due = datetime.combine(now.date(), due.time())
            if due <= now:
                due += timedelta(days=1)
            reminder.next_due = due
        else:
            reminder.next_due = None
