import math
import os
import random
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCursor, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

from kirby_context import WindowMonitor, WeatherFetcher
from kirby_renderer import BUBBLE_PAD, KirbyRenderer
from kirby_speech import SpeechBrain
from kirby_states import EGG_DURATIONS, EGG_MOOD, EGG_SPEECH, should_return_to_idle
from pet_manifest import load_pet_manifest

ASSET_DIR = os.path.join(os.path.dirname(__file__), "assets")
MANIFEST_PATH = os.path.join(ASSET_DIR, "kirby.json")


class KirbyWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._manifest = load_pet_manifest(MANIFEST_PATH)
        self.setFixedSize(self._manifest.size, self._manifest.size + BUBBLE_PAD)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._renderer = KirbyRenderer(self._manifest, ASSET_DIR)
        self._state = "idle"
        self._dragging = False
        self._drag_global_start = None
        self._win_pos_start = None
        self._last_mouse_x = 0
        self._current_skin: str | None = None

        self._wander_active = False
        self._wander_dir = 0
        self._wander_remain = 0
        self._wander_skip = 0
        self._wander_pause = 0
        self._wander_at_edge = False

        self._last_edge_time = 0.0

        self._follow_active = False
        self._follow_skip = 0
        self._follow_start_time = 0.0
        self._follow_far_since: float | None = None
        self._last_dir_time = 0.0

        self._wander_first_move = False

        self._renderer.speech_text: str | None = None
        self._speech_timer = QTimer()
        self._speech_timer.timeout.connect(self._clear_speech)
        self._speech_timer.setSingleShot(True)

        self._brain = SpeechBrain(self)
        self._click_times: list[float] = []

        self._egg_cooldowns: dict[str, float] = {}
        self._last_egg_time = 0.0

        self._window_monitor = WindowMonitor()
        self._window_poll_skip = 0

        weather_city = self._manifest.name if not hasattr(self._manifest, 'city') else ""
        # city is embedded in manifest data; for WeatherFetcher we read the json directly
        import json
        try:
            with open(MANIFEST_PATH, encoding="utf-8") as f:
                city = json.load(f).get("city", "Nanjing")
        except Exception:
            city = "Nanjing"
        self._weather = WeatherFetcher(city)
        self._weather_timer = QTimer()
        self._weather_timer.timeout.connect(self._fetch_weather)
        self._weather_timer.start(60000)  # first fetch 1 min after start
        self._weather_first_done = False

        self._anim_timer = QTimer()
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start(40)

        self._variant_timer = QTimer()
        self._variant_timer.timeout.connect(self._do_idle_variant)
        self._schedule_variant()

        self._sleep_timer = QTimer()
        self._sleep_timer.setSingleShot(True)
        self._sleep_timer.timeout.connect(self._start_drowsy)
        self._sleep_timer.start(self._manifest.sleep_timeout_ms)

        self._wander_timer = QTimer()
        self._wander_timer.timeout.connect(self._maybe_wander)
        self._wander_timer.start(random.randint(45000, 90000))

        self._follow_timer = QTimer()
        self._follow_timer.timeout.connect(self._check_mouse)
        self._follow_timer.start(500)

    @property
    def state(self) -> str:
        return self._state

    def available_states(self) -> tuple[str, ...]:
        return tuple(self._renderer.available_states)

    @property
    def pet_size(self) -> int:
        return self._manifest.size

    def set_state(self, state: str, duration_ms: int = 0):
        self._state = state
        self.update()
        if duration_ms > 0:
            QTimer.singleShot(duration_ms, lambda expected=state: self._return_idle(expected))

    def wake(self):
        self._return_idle()

    def _return_idle(self, expected_state: str | None = None):
        if expected_state is not None and not should_return_to_idle(self._state, expected_state):
            return
        was_sleeping = self._state in ("sleep", "sleep_sit")
        self._state = self._current_skin if self._current_skin else "idle"
        self._renderer.facing_left = False
        self.update()
        self._reset_sleep_timer()
        self._schedule_variant()
        if was_sleeping and random.random() < 0.5:
            self._brain.adjust_mood(0.06)
            self._say("wake", 2500)

    def _reset_sleep_timer(self):
        self._sleep_timer.stop()
        self._sleep_timer.start(self._manifest.sleep_timeout_ms)

    def _schedule_variant(self):
        self._variant_timer.stop()
        self._variant_timer.setSingleShot(True)
        self._variant_timer.start(random.randint(*self._manifest.variant_interval_ms))

    def _do_idle_variant(self):
        if self._state != "idle":
            self._schedule_variant()
            return
        if self._current_skin:
            self._schedule_variant()
            return
        now = time.monotonic()
        if random.random() < 0.08 and self._manifest.egg_variants:
            # 选一个不在冷却的蛋，优先选冷却时间最久的
            available = [s for s in self._manifest.egg_variants
                         if now - self._egg_cooldowns.get(s, 0) > 60]
            if not available:
                available = self._manifest.egg_variants
            chosen = random.choice(available)
            self._egg_cooldowns[chosen] = now
            self._last_egg_time = now
            self._state = chosen
            duration = EGG_DURATIONS.get(chosen, 3000)
            self.update()
            mood_adj = EGG_MOOD.get(chosen, 0)
            if mood_adj:
                self._brain.adjust_mood(mood_adj)
            cat = EGG_SPEECH.get(chosen)
            if cat:
                self._say(cat, 2500)
            if chosen == "wand":
                QTimer.singleShot(1800, self._maybe_chain_star_fx)
            else:
                QTimer.singleShot(duration, self._end_variant)
        else:
            candidates = [s for s in self._manifest.idle_variants if s != "idle"]
            if not candidates:
                self._schedule_variant()
                return
            self._state = random.choice(candidates)
            duration = random.randint(*self._manifest.variant_show_ms)
            self.update()
            if random.random() < 0.05:
                self._say("mumble", 3000)
            QTimer.singleShot(duration, self._end_variant)

    def _maybe_chain_star_fx(self):
        if self._state == "wand" and random.random() < 0.5:
            self._state = "star_fx"
            self.update()
            QTimer.singleShot(2500, self._end_variant)

    def _end_variant(self):
        if self._state in self._manifest.idle_variants or self._state in self._manifest.egg_variants:
            self._state = self._current_skin if self._current_skin else "idle"
            self.update()
        self._schedule_variant()

    def apply_skin(self, name: str | None):
        self._current_skin = name
        if name:
            self._state = name
        else:
            self._return_idle()
        self.update()

    def _maybe_wander(self):
        if self._state != "idle" or self._current_skin:
            self._wander_timer.start(random.randint(30000, 60000))
            return
        self._wander_timer.stop()
        self._wander_active = True
        self._wander_dir = -1 if random.random() < 0.5 else 1
        self._renderer.facing_left = self._wander_dir < 0
        self._wander_remain = random.randint(15, 60)
        self._wander_pause = 0
        self._wander_skip = 0
        self._wander_at_edge = False
        self._wander_first_move = True
        self._state = "walk"
        self.update()
        self._brain.adjust_mood(0.02)

    def _do_wander_move(self):
        # 第一句闲逛台词
        if self._wander_first_move:
            self._wander_first_move = False
            self._brain.adjust_mood(0.01)
            if random.random() < 0.3:
                self._say("wander", 2500)

        # 中途停顿：停下来看看、坐一坐
        if self._wander_pause > 0:
            self._wander_pause -= 1
            return
        if self._state in ("walk", "run") and random.random() < 0.06:
            self._state = random.choice(["look_up", "sit", "idle"])
            self._wander_pause = random.randint(15, 35)
            self.update()
            if random.random() < 0.10:
                self._say("wander_pause", 2000)
            return
        # 闲逛中偶尔瞟鼠标方向
        if random.random() < 0.008:
            try:
                cpos = QCursor.pos()
                cx = self.window().geometry().center().x()
                if abs(cpos.x() - cx) < 400:
                    self._renderer.facing_left = cpos.x() < cx
                    self.update()
            except Exception:
                pass
        # 如果是暂停状态回来的，恢复走
        if self._state not in ("walk", "obstacle"):
            self._state = "walk"
            self.update()
        # 偶尔换方向
        if random.random() < 0.003:
            self._wander_dir *= -1
            self._renderer.facing_left = self._wander_dir < 0

        win = self.window()
        speed = 1
        x = win.x() + self._wander_dir * speed
        screen = QApplication.primaryScreen().availableGeometry()
        pw = win.width()

        if x < screen.left() or x + pw > screen.right():
            if not self._wander_at_edge:
                self._wander_at_edge = True
                self._state = "obstacle"
                self.update()
                QTimer.singleShot(400, self._reverse_wander)
                return
            self._wander_dir *= -1
            self._renderer.facing_left = self._wander_dir < 0
            x = win.x() + self._wander_dir * speed

        win.move(x, win.y())
        self._wander_remain -= 1
        if self._wander_remain <= 0:
            self._end_wander()

    def _check_mouse(self):
        cursor = QCursor.pos()
        win_geo = self.window().geometry()
        cx, cy = win_geo.center().x(), win_geo.center().y()
        dist = math.hypot(cursor.x() - cx, cursor.y() - cy)

        # 闲逛中：很近才打断，远距离只转头
        if self._wander_active:
            if dist < 80 and not self._dragging:
                self._wander_active = False
                self._wander_timer.stop()
                self._return_idle()
                self._follow_active = True
                self._follow_start_time = time.monotonic()
                self._follow_far_since = None
                self._state = "focus"
                self._follow_skip = 0
                self.update()
                QTimer.singleShot(400, self._start_follow)
            elif dist < 350:
                old = self._renderer.facing_left
                self._renderer.facing_left = cursor.x() < cx
                if old != self._renderer.facing_left:
                    self.update()
            return

        if self._dragging or self._state == "sleep":
            self._follow_active = False
            return

        now = time.monotonic()

        # 鼠标贴近 → 开始跟随
        if dist < 100:
            if not self._follow_active:
                self._follow_active = True
                self._follow_start_time = now
                self._follow_far_since = None
                self._state = "focus"
                self._follow_skip = 0
                self.update()
                QTimer.singleShot(400, self._start_follow)
            self._renderer.facing_left = cursor.x() < cx
            self._follow_far_since = None
        else:
            # 鼠标远离 → 等 3 秒再取消跟随
            if self._follow_active:
                if self._follow_far_since is None:
                    self._follow_far_since = now
                elif now - self._follow_far_since > 3.0:
                    self._follow_active = False
                    self._return_idle()
            elif self._state == "idle" and self._renderer.facing_left:
                # 没人关注时自然面朝右（带防抖）
                if now - self._last_dir_time > 3.0:
                    self._last_dir_time = now
                    self._renderer.facing_left = False
                    self.update()

        # ── 窗口感知 ───────────────────────────────────────
        self._window_poll_skip += 1
        if self._window_poll_skip >= 10:  # 每 5 秒检测一次
            self._window_poll_skip = 0
            category = self._window_monitor.poll()
            if category and self._state in ("idle",) and not self._current_skin:
                if random.random() < 0.3:
                    self._brain.adjust_mood(0.02)
                    self._say(f"window_{category}", 3000)
                    if category == "gaming":
                        self.set_state("happy", 2000)
                    elif category == "documents":
                        self.set_state("focus", 2000)
            if self._window_monitor.should_remind_rest():
                self._brain.adjust_mood(-0.01)
                self._say("rest_reminder", 4000)

    def _fetch_weather(self):
        if not self._weather.should_fetch() and self._weather_first_done:
            return
        try:
            import urllib.request
            url = self._weather.fetch_url()
            req = urllib.request.Request(url, headers={"User-Agent": "kirby-pet/1.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = resp.read().decode()
            self._weather.fetch_done(data)
            if not self._weather_first_done and self._weather.category:
                self._weather_first_done = True
                cat = self._weather.category
                mood_map = {"sunny": 0.05, "rain": -0.03, "snow": 0.1, "hot": -0.05, "wind": -0.02}
                self._brain.adjust_mood(mood_map.get(cat, 0))
                self._say(f"weather_{cat}", 3500)
        except Exception:
            self._weather.fetch_done(None)
        self._weather_timer.start(1800000)  # 30 min interval

    def _start_follow(self):
        if not self._follow_active or self._dragging:
            return
        self._state = "float"
        self._follow_skip = 0
        self.update()
        self._brain.adjust_mood(0.02)
        if random.random() < 0.4:
            self._say("follow", 2500)

    def _do_follow_move(self):
        cursor = QCursor.pos()
        win = self.window()
        geo = win.geometry()
        cx, cy = geo.center().x(), geo.center().y()
        dx = cursor.x() - cx
        dy = cursor.y() - cy
        d = math.hypot(dx, dy)
        if d < 10:
            return
        # 距离越远走得越快，但不超过 3px
        speed = min(2, max(1, int(d / 50)))
        nx = win.x() + int(dx / d * speed)
        ny = win.y() + int(dy / d * speed)
        screen = QApplication.primaryScreen().availableGeometry()
        nx = max(screen.left(), min(nx, screen.right() - geo.width()))
        ny = max(screen.top(), min(ny, screen.bottom() - geo.height()))
        win.move(nx, ny)

    def _reverse_wander(self):
        self._wander_dir *= -1
        self._renderer.facing_left = self._wander_dir < 0
        if self._wander_active:
            self._state = "walk"
            self.update()
            self._brain.adjust_mood(-0.03)
            if random.random() < 0.4:
                self._say("edge", 2000)

    def _end_wander(self):
        self._wander_active = False
        self._wander_timer.start(random.randint(60000, 120000))
        self._return_idle()

    def _resume_from_edge(self):
        if self._dragging:
            self._state = "run"
            self.update()
        else:
            self._return_idle()

    def _say(self, category: str, duration_ms: int = 3000):
        phrase = self._brain.say(category)
        self._renderer.speech_text = phrase or "……"
        self._speech_timer.stop()
        self._speech_timer.start(duration_ms)
        self.update()

    def _clear_speech(self):
        self._renderer.speech_text = None
        self.update()

    def _tick(self):
        self._renderer.float_phase += 0.07
        self._renderer.anim_frame += 1
        if self._wander_active:
            self._wander_skip += 1
            if self._wander_skip >= 3:
                self._wander_skip = 0
                self._do_wander_move()
        if self._follow_active:
            self._follow_skip += 1
            if self._follow_skip >= 8:
                self._follow_skip = 0
                self._do_follow_move()
        self.update()

    def _start_drowsy(self):
        if self._state != "idle":
            self.set_state("sleep")
            return
        self._state = "yawn"
        self.update()
        self._brain.adjust_mood(-0.02)
        if random.random() < 0.25:
            self._say("sleep", 2500)
        QTimer.singleShot(1500, self._drowsy_stage2)

    def _drowsy_stage2(self):
        if self._state != "yawn":
            return
        self._state = "look_up"
        self.update()
        QTimer.singleShot(1000, self._drowsy_stage3)

    def _drowsy_stage3(self):
        if self._state != "look_up":
            return
        self._state = "sleep_sit"
        self.update()
        QTimer.singleShot(1200, self._drowsy_stage4)

    def _drowsy_stage4(self):
        if self._state != "sleep_sit":
            return
        self.set_state("sleep")

    def paintEvent(self, event):
        self._renderer.state = self._state
        painter = QPainter(self)
        self._renderer.paint(painter, self.width(), self.height())
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            # Rapid-click combo tracking
            now = time.monotonic()
            self._click_times = [t for t in self._click_times if now - t < 5.0]
            self._click_times.append(now)

            self._wander_active = False
            self._wander_timer.stop()
            self._dragging = True
            self._drag_global_start = event.globalPosition().toPoint()
            self._win_pos_start = self.window().pos()
            self._last_mouse_x = self._drag_global_start.x()
            self._last_edge_time = time.monotonic()
            self._reset_sleep_timer()
            if self._state not in ("run", "click"):
                self.set_state("click", 600)
            self._brain.adjust_mood(-0.03)
            if len(self._click_times) >= 3:
                self._say("click_combo", 2500)
            elif random.random() < 0.5:
                self._say("click", 2500)

    def mouseMoveEvent(self, event):
        if self._dragging and event.buttons() == Qt.MouseButton.LeftButton:
            delta = event.globalPosition().toPoint() - self._drag_global_start
            self.window().move(self._win_pos_start + delta)

            mx = event.globalPosition().toPoint().x()
            dx = mx - self._last_mouse_x
            self._last_mouse_x = mx

            screen = QApplication.primaryScreen().availableGeometry()
            win = self.window().geometry()
            near_edge = (win.left() <= screen.left() + 5 or
                         win.right() >= screen.right() - 5 or
                         win.top() <= screen.top() + 5 or
                         win.bottom() >= screen.bottom() - 5)
            now = time.monotonic()
            if near_edge and now - self._last_edge_time > 1.5:
                self._last_edge_time = now
                self._state = "obstacle"
                self.update()
                QTimer.singleShot(500, self._resume_from_edge)
            elif dx != 0 and self._state != "obstacle":
                self._renderer.facing_left = dx < 0
                if self._state != "run":
                    self._state = "run"
                    self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self._wander_timer.start(random.randint(45000, 90000))
            self.set_state("glow", 600)
            self._reset_sleep_timer()
            self._brain.adjust_mood(-0.02)
            if random.random() < 0.3:
                self._say("release", 2000)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.set_state("wand", 1000)
            self._reset_sleep_timer()
            self._brain.adjust_mood(0.08)
            self._say("double_click", 3000)
