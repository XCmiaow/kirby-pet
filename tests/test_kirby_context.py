"""Tests for kirby_context.py — window classification and monitor."""

import sys
import time

from kirby_context import WindowMonitor, WeatherFetcher, _classify_weather, classify_window


class TestClassifyWindow:
    def test_coding_apps(self):
        assert classify_window("app.py - Visual Studio Code") == "coding"
        assert classify_window("main.ts — PyCharm") == "coding"
        assert classify_window("Cursor", "Cursor.exe") == "coding"
        assert classify_window("Windows PowerShell") == "coding"
        assert classify_window("Terminal") == "coding"
        assert classify_window("cmd") == "coding"

    def test_browsing_apps(self):
        assert classify_window("GitHub - Google Chrome") == "browsing"
        assert classify_window("Wikipedia — Mozilla Firefox") == "browsing"
        assert classify_window("Microsoft Edge") == "browsing"

    def test_gaming_apps(self):
        assert classify_window("Steam") == "gaming"
        assert classify_window("原神", "GenshinImpact.exe") == "gaming"

    def test_document_apps(self):
        assert classify_window("论文.docx - Word") == "documents"
        assert classify_window("报告.xlsx - Excel") == "documents"
        assert classify_window("Obsidian") == "documents"

    def test_social_apps(self):
        assert classify_window("微信", "WeChat.exe") == "social"
        assert classify_window("Discord") == "social"
        assert classify_window("飞书", "Feishu.exe") == "social"

    def test_media_apps(self):
        assert classify_window("YouTube — Chrome") == "media"
        assert classify_window("bilibili", "bilibili.exe") == "media"
        assert classify_window("网易云音乐") == "media"

    def test_explorer(self):
        assert classify_window("文件资源管理器") == "explorer"
        assert classify_window("此电脑") == "explorer"

    def test_unknown_defaults(self):
        assert classify_window("SomeRandomApp") == "default"
        assert classify_window("") == "default"


class TestWindowMonitor:
    def test_initial_category_is_default(self):
        m = WindowMonitor()
        assert m.category == "default"

    def test_coding_duration_starts_zero(self):
        m = WindowMonitor()
        assert m.coding_duration == 0.0

    def test_should_not_remind_rest_initially(self):
        m = WindowMonitor()
        assert m.should_remind_rest() is False

    def test_poll_returns_none_on_non_win32(self, monkeypatch):
        monkeypatch.setattr(sys, "platform", "linux")
        m = WindowMonitor()
        assert m.poll() is None

    def test_poll_no_change_returns_none(self):
        m = WindowMonitor()
        m._current_title = "same"
        # poll would return None if title unchanged (can't test on win32 without real windows)
        # but on non-win32 it returns None
        if sys.platform != "win32":
            assert m.poll() is None


class TestWeatherClassification:
    def test_sunny(self):
        assert _classify_weather("Sunny", 25) == "sunny"
        assert _classify_weather("Clear", 20) == "sunny"
        assert _classify_weather("Partly cloudy", 22) == "sunny"

    def test_rain(self):
        assert _classify_weather("Light rain", 18) == "rain"
        assert _classify_weather("Moderate rain", 15) == "rain"
        assert _classify_weather("Thunderstorm", 20) == "rain"
        assert _classify_weather("Mist", 12) == "rain"
        assert _classify_weather("Fog", 10) == "rain"

    def test_snow(self):
        assert _classify_weather("Snow", -2) == "snow"
        assert _classify_weather("Blizzard", -10) == "snow"
        assert _classify_weather("Light snow", 0) == "snow"

    def test_hot(self):
        assert _classify_weather("Sunny", 36) == "hot"
        assert _classify_weather("Clear", 40) == "hot"

    def test_wind(self):
        assert _classify_weather("Gale", 15) == "wind"
        assert _classify_weather("Storm", 10) == "wind"


class TestWeatherFetcher:
    def test_initial_category_empty(self):
        w = WeatherFetcher("Tokyo")
        assert w.category == ""

    def test_fetch_url_contains_city(self):
        w = WeatherFetcher("Beijing")
        assert "Beijing" in w.fetch_url()

    def test_should_fetch_initially(self):
        w = WeatherFetcher()
        assert w.should_fetch() is True

    def test_fetch_done_sets_last_fetch(self):
        w = WeatherFetcher()
        w.fetch_done(None)
        assert w.should_fetch() is False  # just fetched

    def test_on_reply_parses_weather(self):
        w = WeatherFetcher("Test")
        data = '{"current_condition":[{"weatherDesc":[{"value":"Sunny"}],"temp_C":"22"}]}'
        w.fetch_done(data)
        assert w.category == "sunny"
        assert w.condition == "Sunny"
