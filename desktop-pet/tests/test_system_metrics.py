import unittest

from system_metrics import MetricsSnapshot, format_bytes, format_rate


class SystemMetricsTests(unittest.TestCase):
    def test_format_bytes_uses_human_readable_units(self):
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(1536), "1.5 KB")
        self.assertEqual(format_bytes(5 * 1024 * 1024), "5.0 MB")

    def test_format_rate_uses_per_second_suffix(self):
        self.assertEqual(format_rate(2048), "2.0 KB/s")

    def test_snapshot_has_explicit_unavailable_values(self):
        snapshot = MetricsSnapshot(23.4, 61.2, 12 * 1024, 4.5 * 1024, None, None)
        self.assertEqual(snapshot.cpu_text, "23%")
        self.assertEqual(snapshot.memory_text, "61%")
        self.assertEqual(snapshot.network_text, "↓ 12.0 KB/s  ↑ 4.5 KB/s")
        self.assertEqual(snapshot.battery_text, "不可用")
