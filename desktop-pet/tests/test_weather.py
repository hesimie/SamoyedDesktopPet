import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import unittest
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

from weather import PRESET_CITIES, WeatherService
from desktop_pet import default_weather_fetch


class WeatherTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.payload = {
            "current": {"temperature_2m": 22.4, "weather_code": 1},
            "daily": {"temperature_2m_max": [27.0], "temperature_2m_min": [16.0]},
        }

        def fetch(url):
            self.requests.append(url)
            return self.payload

        self.service = WeatherService(fetch, lambda: datetime(2026, 12, 2, 10, tzinfo=timezone.utc))

    def test_city_builds_open_meteo_query_and_maps_response(self):
        result = self.service.fetch("杭州")
        query = parse_qs(urlparse(self.requests[0]).query)
        self.assertEqual(query["latitude"], ["30.2741"])
        self.assertEqual(query["longitude"], ["120.1551"])
        self.assertEqual(result.temperature_c, 22.4)
        self.assertEqual(result.high_c, 27.0)
        self.assertEqual(result.low_c, 16.0)
        self.assertEqual(result.weather_text, "晴间多云")
        self.assertFalse(result.from_cache)
        self.assertEqual(result.error, "")

    def test_unknown_city_is_rejected_without_a_network_call(self):
        with self.assertRaises(ValueError):
            self.service.fetch("火星")
        self.assertEqual(self.requests, [])

    def test_failed_fetch_returns_last_successful_cache(self):
        first = self.service.fetch("杭州")
        self.service.fetch_json = lambda url: (_ for _ in ()).throw(OSError("offline"))
        result = self.service.fetch("杭州")
        self.assertEqual(result.temperature_c, first.temperature_c)
        self.assertTrue(result.from_cache)
        self.assertIn("offline", result.error)

    def test_malformed_response_returns_error_without_cache(self):
        self.service.fetch_json = lambda url: {"current": {}}
        result = self.service.fetch("杭州")
        self.assertEqual(result.temperature_c, None)
        self.assertFalse(result.from_cache)
        self.assertIn("响应", result.error)

    def test_preset_cities_include_the_first_release_choices(self):
        self.assertEqual(set(PRESET_CITIES), {"杭州", "北京", "上海", "广州"})

    def test_http_fetch_rejects_error_status_and_invalid_json(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                status, body = {
                    "/ok": (200, b'{"current": {}}'),
                    "/unavailable": (503, b'{}'),
                    "/malformed": (200, b'not JSON'),
                }[self.path]
                self.send_response(status)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = Thread(target=server.serve_forever)
            worker.start()
            url = f"http://127.0.0.1:{server.server_port}"
            try:
                self.assertEqual(default_weather_fetch(url + "/ok"), {"current": {}})
                with self.assertRaises(OSError):
                    default_weather_fetch(url + "/unavailable")
                with self.assertRaises(json.JSONDecodeError):
                    default_weather_fetch(url + "/malformed")
            finally:
                server.shutdown()
                worker.join()
