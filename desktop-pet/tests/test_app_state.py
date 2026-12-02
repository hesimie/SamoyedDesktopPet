import tempfile
import unittest
from pathlib import Path

from app_state import StateStore


class StateStoreTests(unittest.TestCase):
    def test_save_uses_json_and_round_trips_state(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            store = StateStore(path)
            state = {"city": "杭州", "reminders": [{"id": "one"}]}
            store.save(state)
            self.assertEqual(store.load(), state)
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_missing_or_malformed_state_returns_empty_state(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(StateStore(path).load(), {})
