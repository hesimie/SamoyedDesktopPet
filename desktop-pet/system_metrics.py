from dataclasses import dataclass
from time import monotonic

import psutil


def format_bytes(value: float) -> str:
    if value < 1024:
        return f"{value:.0f} B"
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}"


def format_rate(value: float) -> str:
    return f"{format_bytes(value)}/s"


@dataclass(frozen=True)
class MetricsSnapshot:
    cpu: float | None
    memory: float | None
    download: float | None
    upload: float | None
    battery: float | None
    plugged_in: bool | None
    no_battery: bool = False

    @property
    def cpu_text(self) -> str:
        return "—" if self.cpu is None else f"{self.cpu:.0f}%"

    @property
    def memory_text(self) -> str:
        return "—" if self.memory is None else f"{self.memory:.0f}%"

    @property
    def network_text(self) -> str:
        if self.download is None or self.upload is None:
            return "—"
        return f"↓ {format_rate(self.download)}  ↑ {format_rate(self.upload)}"

    @property
    def battery_text(self) -> str:
        if self.no_battery:
            return "无电池"
        if self.battery is None:
            return "不可用"
        if self.plugged_in is None:
            return f"{self.battery:.0f}%"
        power = "已接电源" if self.plugged_in else "电池供电"
        return f"{self.battery:.0f}% · {power}"


class SystemMetrics:
    def __init__(self):
        self.reset()

    def reset(self):
        self.previous_network = None
        self.cpu_sampled = False

    def sample(self) -> MetricsSnapshot:
        cpu = self.read(psutil.cpu_percent)
        cpu_ready = self.cpu_sampled
        self.cpu_sampled = cpu is not None
        memory = self.read(psutil.virtual_memory)
        download, upload = self.network_rates()
        battery_available = True
        try:
            battery = psutil.sensors_battery()
        except (OSError, psutil.Error, NotImplementedError):
            battery, battery_available = None, False
        return MetricsSnapshot(
            cpu if cpu_ready else None,
            memory.percent if memory else None,
            download, upload,
            battery.percent if battery else None,
            battery.power_plugged if battery else None,
            no_battery=battery_available and battery is None,
        )

    @staticmethod
    def read(query):
        try:
            return query()
        except (OSError, psutil.Error, NotImplementedError):
            return None

    def network_rates(self) -> tuple[float | None, float | None]:
        counters = self.read(psutil.net_io_counters)
        previous = self.previous_network
        if counters is None:
            self.previous_network = None
            return None, None
        now = monotonic()
        self.previous_network = now, counters
        if previous is None or now <= previous[0]:
            return None, None
        last, old_counters = previous
        elapsed = now - last
        return (
            max(0, counters.bytes_recv - old_counters.bytes_recv) / elapsed,
            max(0, counters.bytes_sent - old_counters.bytes_sent) / elapsed,
        )
