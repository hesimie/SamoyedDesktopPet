from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime
from math import isfinite
from typing import Any, Callable
from urllib.parse import urlencode


PRESET_CITIES = {
    "杭州": (30.2741, 120.1551),
    "北京": (39.9042, 116.4074),
    "上海": (31.2304, 121.4737),
    "广州": (23.1291, 113.2644),
}
WEATHER_TEXT = {
    0: "晴朗",
    1: "晴间多云",
    2: "多云",
    3: "阴天",
    45: "雾",
    48: "雾",
    51: "小雨",
    53: "小雨",
    55: "中雨",
    56: "冻毛毛雨",
    57: "冻毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    66: "冻雨",
    67: "强冻雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    77: "雪粒",
    80: "阵雨",
    81: "阵雨",
    82: "强阵雨",
    85: "阵雪",
    86: "强阵雪",
    95: "雷雨",
    96: "雷雨冰雹",
    99: "雷雨冰雹",
}
RAIN_CODES = frozenset({51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99})
LEGACY_RAIN_LABELS = frozenset(WEATHER_TEXT[code] for code in RAIN_CODES)


@dataclass(frozen=True)
class WeatherResult:
    city: str
    temperature_c: float | None
    high_c: float | None
    low_c: float | None
    weather_text: str
    observed_at: datetime | None
    from_cache: bool
    error: str
    weather_code: int | None = None

    @property
    def is_rainy(self) -> bool:
        if self.weather_code is None:
            return self.weather_text in LEGACY_RAIN_LABELS
        return self.weather_code in RAIN_CODES

    def to_record(self) -> dict:
        record = asdict(self)
        record["observed_at"] = self.observed_at.isoformat()
        return record

    @classmethod
    def from_record(cls, city: str, record: object) -> WeatherResult:
        if not isinstance(record, dict) or record.get("city") != city:
            raise ValueError("Invalid cached city.")
        temperatures = [record[key] for key in ("temperature_c", "high_c", "low_c")]
        if any(type(value) not in (int, float) or not isfinite(value) for value in temperatures):
            raise ValueError("Invalid cached temperature.")
        label = record["weather_text"]
        if not isinstance(label, str):
            raise ValueError("Invalid cached weather description.")
        code = record.get("weather_code")
        if type(code) is not int or code not in WEATHER_TEXT:
            code = None
        return cls(city, *temperatures, label, datetime.fromisoformat(record["observed_at"]), True, "", code)


class WeatherService:
    def __init__(
        self,
        fetch_json: Callable[[str], dict[str, Any]],
        clock: Callable[[], datetime],
    ):
        self.fetch_json = fetch_json
        self.clock = clock
        self._cache: dict[str, WeatherResult] = {}

    def fetch(self, city: str) -> WeatherResult:
        if city not in PRESET_CITIES:
            raise ValueError(f"Unknown city: {city}")
        latitude, longitude = PRESET_CITIES[city]
        query = urlencode({
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min",
            "timezone": "auto",
            "forecast_days": 1,
        })
        url = f"https://api.open-meteo.com/v1/forecast?{query}"
        try:
            result = self._parse(city, self.fetch_json(url))
        except (KeyError, IndexError, TypeError, ValueError, OverflowError) as error:
            return self._fallback(city, f"天气响应无效：{error}")
        except (OSError, TimeoutError) as error:
            return self._fallback(city, str(error))
        self._cache[city] = result
        return result

    def _parse(self, city: str, payload: dict[str, Any]) -> WeatherResult:
        current = payload["current"]
        daily = payload["daily"]
        temperature = float(current["temperature_2m"])
        code = current["weather_code"]
        high = float(daily["temperature_2m_max"][0])
        low = float(daily["temperature_2m_min"][0])
        if type(code) is not int or code not in WEATHER_TEXT:
            raise ValueError("未知天气代码")
        if not all(map(isfinite, (temperature, high, low))) or high < low:
            raise ValueError("温度数据无效")
        return WeatherResult(
            city=city,
            temperature_c=temperature,
            high_c=high,
            low_c=low,
            weather_text=WEATHER_TEXT[code],
            observed_at=self.clock(),
            from_cache=False,
            error="",
            weather_code=code,
        )

    def _fallback(self, city: str, error: str) -> WeatherResult:
        cached = self._cache.get(city)
        if cached:
            return replace(cached, from_cache=True, error=error)
        return WeatherResult(city, None, None, None, "暂无天气", None, False, error)
