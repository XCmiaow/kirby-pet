"""Kirby speech system — mood, context, and DeepSeek API integration."""

import json
import os
import random
import time

from PyQt6.QtCore import QObject, QByteArray, QUrl
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
# QNetworkRequest is imported above, used in _request_api and _on_api_reply

from kirby_phrases import PHRASES

CONFIG_PATHS = [
    os.path.expanduser("~/.kirby/config.json"),
    os.path.join(os.path.dirname(__file__), "config.json"),
]

CACHE_FILE = os.path.join(os.path.dirname(__file__), "speech_cache.json")


def _load_api_key() -> str:
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    if key:
        return key
    for path in CONFIG_PATHS:
        try:
            with open(path, encoding="utf-8") as f:
                cfg = json.load(f)
                key = cfg.get("deepseek_api_key", "")
                if key:
                    return key
        except (FileNotFoundError, json.JSONDecodeError):
            pass
    return ""


class SpeechBrain(QObject):
    """Mood-aware speech engine with DeepSeek API fallback."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._api_key = _load_api_key()

        # Mood: 0.0 = upset → 1.0 = delighted (start neutral-warm)
        self._mood = 0.6
        self._recent: list[str] = []
        self._interaction_count = 0
        self._session_start = time.monotonic()
        self._last_api_call = 0.0

        # API failure backoff
        self._api_failures = 0
        self._api_disabled_until = 0.0

        # API-generated phrase cache: category → list[str]
        self._cache: dict[str, list[str]] = {}
        self._load_cache()

        # Restore mood from cache
        if "_mood" in self._cache:
            try:
                self._mood = float(self._cache.pop("_mood"))
            except (TypeError, ValueError):
                pass

        if self._api_key:
            self._nam = QNetworkAccessManager(self)
            self._nam.finished.connect(self._on_api_reply)

    # ── Public API ─────────────────────────────────────────

    def adjust_mood(self, delta: float):
        self._mood = max(0.0, min(1.0, self._mood + delta))

    @property
    def mood(self) -> float:
        return self._mood

    def say(self, category: str) -> str:
        self._interaction_count += 1

        # 1) Try cached API-generated phrase
        if category in self._cache and self._cache[category]:
            phrase = self._cache[category].pop(0)
            self._save_cache()
            self._add_recent(phrase)
            self._request_api(category)  # refill in background
            return phrase

        # 2) Fallback to static with mood/context weighting
        phrase = self._select_static(category)
        self._add_recent(phrase)

        # 3) Trigger async API call to prefill cache next time
        self._request_api(category)

        return phrase

    # ── Internal ───────────────────────────────────────────

    def _add_recent(self, text: str):
        self._recent.append(text)
        if len(self._recent) > 10:
            self._recent.pop(0)

    def _select_static(self, category: str) -> str:
        phrases = PHRASES.get(category, ["……"])
        if not phrases:
            return "……"

        # Avoid repeating the last 3
        candidates = [p for p in phrases if p not in self._recent[-3:]]
        if not candidates:
            candidates = phrases

        # Mood-influenced extras
        if category in ("click", "edge", "release") and self._mood < 0.35:
            candidates = candidates + ["哼！", "不高兴……", "别碰我！", "讨厌……"]
        elif category in ("double_click", "wake", "follow") and self._mood > 0.7:
            candidates = candidates + ["最喜欢主人了~", "超幸福！", "今天好开心呀！"]

        # Time-aware extras
        hour = time.localtime().tm_hour
        if category == "wake" and hour < 8:
            candidates.append("再睡五分钟……")
        elif category == "mumble" and hour >= 22:
            candidates.append("有点晚了……")

        return random.choice(candidates)

    # ── DeepSeek API ───────────────────────────────────────

    def _request_api(self, category: str):
        if not self._api_key:
            return
        now = time.monotonic()
        if now < self._api_disabled_until:
            return
        if now - self._last_api_call < 12.0:
            return
        self._last_api_call = now

        try:
            url = QUrl("https://api.deepseek.com/chat/completions")
            req = QNetworkRequest(url)
            req.setHeader(QNetworkRequest.ContentTypeHeader, "application/json")
            req.setRawHeader(b"Authorization", f"Bearer {self._api_key}".encode())

            hour = time.localtime().tm_hour
            time_desc = (
                "清晨" if hour < 8 else
                "上午" if hour < 12 else
                "下午" if hour < 18 else
                "晚上"
            )

            body = json.dumps({
                "model": "deepseek-chat",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "你是星之卡比（Kirby），粉色的圆形可爱生物，桌面宠物。\n"
                            "说话规则：\n"
                            "- 中文回答，不超过15字\n"
                            "- 语气可爱、温暖、活泼\n"
                            "- 偶尔使用日语拟声词（ぴかぴか〜、もぐもぐ〜等）\n"
                            "- 根据情境和心情调整语气\n"
                            "- 不要重复句式结构\n"
                            "- 只输出对话内容，不要加引号和解释"
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"时间：{time_desc}。情境：{category}。"
                            f"心情：{'不开心' if self._mood < 0.3 else '一般' if self._mood < 0.6 else '不错' if self._mood < 0.8 else '超开心'}。"
                            f"最近说过的：{'，'.join(self._recent[-3:]) or '还没说过话'}。"
                            "请用卡比的语气说一句此时最应景的话："
                        ),
                    },
                ],
                "max_tokens": 50,
                "temperature": 1.0,
                "stream": False,
            })

            reply = self._nam.post(req, QByteArray(body.encode()))
            reply._category = category
        except Exception:
            pass

    def _on_api_reply(self, reply: QNetworkReply):
        err = reply.error()
        if err != QNetworkReply.NetworkError.NoError:
            self._api_failures += 1
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if status == 401:
                print(f"[Kirby] DeepSeek API key 无效，已禁用 API 调用")
                self._api_disabled_until = float("inf")
            elif self._api_failures >= 3:
                self._api_disabled_until = time.monotonic() + 300
                print(f"[Kirby] API 连续失败 {self._api_failures} 次，暂停 5 分钟")
            return
        self._api_failures = 0
        try:
            data = json.loads(reply.readAll().data().decode())
            phrase = (
                data["choices"][0]["message"]["content"]
                .strip().strip('"').strip("'").strip('"')
            )
            if not phrase or len(phrase) > 20:
                return
            category = getattr(reply, "_category", "mumble")
            self._cache.setdefault(category, []).append(phrase)
            self._save_cache()
        except (KeyError, IndexError, json.JSONDecodeError, UnicodeDecodeError):
            pass

    # ── Cache persistence ───────────────────────────────────

    def _save_cache(self):
        try:
            data = dict(self._cache)
            data["_mood"] = self._mood
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except OSError:
            pass

    def _load_cache(self):
        try:
            with open(CACHE_FILE, encoding="utf-8") as f:
                self._cache = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self._cache = {}
