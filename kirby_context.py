"""Window & context awareness — detect active app, track coding time, no extra deps."""

import ctypes
import sys
import time
from ctypes import wintypes

# ── Windows API ────────────────────────────────────────────

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

WINDOW_CLASSIFY_RULES: list[tuple[str, list[str]]] = [
    ("coding", ["Visual Studio Code", "VS Code", "PyCharm", "IntelliJ",
                 "Cursor", "Windsurf", "Codex", "Terminal", "cmd",
                 "PowerShell", "Windows PowerShell", "Vim", "Neovim",
                 "Sublime", "Notepad++", "Claude"]),
    ("media", ["Spotify", "YouTube", "Netflix", "bilibili", "B站",
                "视频", "音乐", "NetEase", "QQ音乐", "PotPlayer",
                "VLC", "网易云"]),
    ("gaming", ["Steam", "游戏", "Game", "Minecraft", "原神",
                 "Genshin", "Honkai", "League of Legends"]),
    ("documents", ["Word", "Excel", "PowerPoint", "WPS", "PDF",
                    "Adobe Acrobat", "Notion", "Obsidian", "Typora"]),
    ("social", ["微信", "WeChat", "QQ", "Discord", "Telegram",
                 "Slack", "飞书", "Feishu", "Lark", "钉钉"]),
    ("browsing", ["Chrome", "Firefox", "Edge", "Chromium", "Brave",
                   "Arc", "Opera", "Safari"]),
    ("explorer", ["文件资源管理器", "File Explorer", "此电脑"]),
]


def classify_window(title: str, process: str = "") -> str:
    """Return category string for a window title/process combo."""
    text = f"{title} {process}".lower()

    for category, keywords in WINDOW_CLASSIFY_RULES:
        for kw in keywords:
            if kw.lower() in text:
                return category
    return "default"


class WindowMonitor:
    """Track the foreground window and detect context switches."""

    def __init__(self):
        self._current_category = "default"
        self._current_title = ""
        self._last_switch = 0.0
        self._coding_start: float | None = None
        self._rest_reminded = False

    @property
    def category(self) -> str:
        return self._current_category

    @property
    def coding_duration(self) -> float:
        if self._coding_start is None:
            return 0.0
        return time.monotonic() - self._coding_start

    def poll(self) -> str | None:
        """Check foreground window. Return new category if switched, else None."""
        if sys.platform != "win32":
            return None

        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None

        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()

        if not title or title == self._current_title:
            return None

        self._current_title = title
        old_category = self._current_category
        self._current_category = classify_window(title)
        self._last_switch = time.monotonic()

        # Track coding sessions
        if self._current_category == "coding":
            if self._coding_start is None:
                self._coding_start = time.monotonic()
                self._rest_reminded = False
        else:
            self._coding_start = None
            self._rest_reminded = False

        if self._current_category != old_category:
            return self._current_category
        return None

    def should_remind_rest(self) -> bool:
        """True if coding >1h and not yet reminded."""
        if self._rest_reminded:
            return False
        if self._current_category != "coding":
            return False
        if self.coding_duration > 3600:
            self._rest_reminded = True
            return True
        return False


# ── Weather Fetcher ────────────────────────────────────────

WEATHER_CONDITION_MAP: dict[str, str] = {
    "Sunny": "sunny",
    "Clear": "sunny",
    "Partly cloudy": "sunny",
    "Cloudy": "sunny",
    "Overcast": "sunny",
    "Mist": "rain",
    "Fog": "rain",
    "Light rain": "rain",
    "Moderate rain": "rain",
    "Heavy rain": "rain",
    "Patchy rain possible": "rain",
    "Light drizzle": "rain",
    "Thunderstorm": "rain",
    "Snow": "snow",
    "Light snow": "snow",
    "Moderate snow": "snow",
    "Heavy snow": "snow",
    "Blizzard": "snow",
    "Blowing snow": "snow",
    "Patchy snow possible": "snow",
    "Ice pellets": "snow",
}


def _classify_weather(condition: str, temp_c: float) -> str:
    """Map weather condition text + temperature to a phrase category."""
    cl = condition.lower()
    if temp_c > 35:
        return "hot"
    if temp_c > 30 and any(kw in cl for kw in ("rain", "drizzle", "thunder")):
        return "hot"
    if any(kw in cl for kw in ("snow", "blizzard", "ice")):
        return "snow"
    if any(kw in cl for kw in ("rain", "drizzle", "thunder", "mist", "fog")):
        return "rain"
    if any(kw in cl for kw in ("gale", "wind", "storm", "hurricane")):
        return "wind"
    return "sunny"


class WeatherFetcher:
    """Fetch weather from wttr.in (free, no key). Updates every 30 min."""

    def __init__(self, city: str = "Nanjing"):
        self._city = city
        self._last_fetch = 0.0
        self._condition = ""
        self._temp_c = 0.0
        self._category = ""

    @property
    def category(self) -> str:
        return self._category

    @property
    def condition(self) -> str:
        return self._condition

    def _on_reply(self, data: str):
        try:
            import json
            root = json.loads(data)
            current = root["current_condition"][0]
            self._condition = current["weatherDesc"][0]["value"]
            self._temp_c = float(current["temp_C"])
            self._category = _classify_weather(self._condition, self._temp_c)
        except (KeyError, IndexError, ValueError, json.JSONDecodeError):
            self._category = ""

    def fetch_url(self) -> str:
        return f"https://wttr.in/{self._city}?format=j1"

    def should_fetch(self) -> bool:
        return time.monotonic() - self._last_fetch > 1800  # 30 min

    def fetch_done(self, data: str | None):
        self._last_fetch = time.monotonic()
        if data:
            self._on_reply(data)
