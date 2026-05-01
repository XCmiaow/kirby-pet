"""Kirby sprite rendering — asset loading, placeholder drawing, speech bubbles."""

import math
import os

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform

BUBBLE_PAD = 90  # 气泡在卡比上方的预留空间


class KirbyRenderer:
    def __init__(self, manifest, asset_dir):
        self._manifest = manifest
        self._asset_dir = asset_dir
        self._pixmaps: dict[str, QPixmap] = {}
        self._load_assets()

        self.state = "idle"
        self.facing_left = False
        self.float_phase = 0.0
        self.anim_frame = 0
        self.speech_text: str | None = None

    # ── asset loading ──────────────────────────────────────

    @property
    def available_states(self) -> set[str]:
        return set(self._pixmaps)

    def _load_assets(self):
        for state in self._manifest.states:
            path = os.path.join(self._asset_dir, f"{state}.png")
            if os.path.exists(path):
                self._pixmaps[state] = QPixmap(path).scaled(
                    self._manifest.size,
                    self._manifest.size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
        if "idle" not in self._pixmaps:
            self._pixmaps["idle"] = self._draw_placeholder_pixmap("idle")

    def _resolve(self, state: str) -> str:
        return self._manifest.resolve(state, set(self._pixmaps))

    def get_pixmap(self, state: str | None = None) -> QPixmap:
        current = state or self.state
        frames = self._manifest.animated_states.get(current, [current])
        # cycle through animation frames
        idx = (self.anim_frame // 3) % len(frames) if len(frames) > 1 else 0
        key = self._resolve(frames[idx])
        if key in self._pixmaps:
            pixmap = self._pixmaps[key]
        else:
            pixmap = self._draw_placeholder_pixmap(key)
            self._pixmaps[key] = pixmap
        if self.facing_left:
            pixmap = pixmap.transformed(QTransform().scale(-1, 1))
        return pixmap

    def _draw_placeholder_pixmap(self, state: str = "idle") -> QPixmap:
        size = self._manifest.size
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        body = {
            "idle": QColor(255, 182, 193),
            "click": QColor(255, 130, 150),
            "sleep": QColor(210, 170, 190),
        }.get(state, QColor(255, 182, 193))

        # scale factor from original 200px base
        s = size / 200

        painter.setBrush(QBrush(body))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(int(10 * s), int(22 * s), int(178 * s), int(160 * s))

        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.drawEllipse(int(44 * s), int(58 * s), int(40 * s), int(48 * s))
        painter.drawEllipse(int(114 * s), int(58 * s), int(40 * s), int(48 * s))

        painter.setBrush(QBrush(QColor(20, 20, 60)))
        if state == "sleep":
            painter.drawEllipse(int(55 * s), int(76 * s), int(18 * s), int(10 * s))
            painter.drawEllipse(int(125 * s), int(76 * s), int(18 * s), int(10 * s))
        else:
            painter.drawEllipse(int(54 * s), int(66 * s), int(22 * s), int(30 * s))
            painter.drawEllipse(int(124 * s), int(66 * s), int(22 * s), int(30 * s))

        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.drawEllipse(int(58 * s), int(68 * s), int(9 * s), int(11 * s))
        painter.drawEllipse(int(128 * s), int(68 * s), int(9 * s), int(11 * s))

        painter.setBrush(QBrush(QColor(255, 130, 150, 140)))
        painter.drawEllipse(int(18 * s), int(98 * s), int(46 * s), int(28 * s))
        painter.drawEllipse(int(134 * s), int(98 * s), int(46 * s), int(28 * s))

        if state in ("click", "shout", "inhale", "alert"):
            painter.setBrush(QBrush(QColor(180, 60, 90)))
            painter.drawEllipse(int(72 * s), int(112 * s), int(54 * s), int(42 * s))
            painter.setBrush(QBrush(QColor(255, 180, 180)))
            painter.drawEllipse(int(80 * s), int(120 * s), int(38 * s), int(26 * s))
        elif state == "sleep":
            painter.setBrush(QBrush(QColor(200, 100, 120)))
            painter.drawEllipse(int(80 * s), int(116 * s), int(38 * s), int(20 * s))
        else:
            painter.setBrush(QBrush(QColor(200, 80, 100)))
            painter.drawEllipse(int(82 * s), int(114 * s), int(34 * s), int(20 * s))

        painter.end()
        return pixmap

    # ── float offset ───────────────────────────────────────

    def float_offset(self) -> int:
        fc = {
            "sleep": (0.03, 2, 0.3),
            "sleep_sit": (0.04, 2, 0.3),
            "float": (1.5, 8, 0.4),
            "follow": (1.2, 5, 0.3),
        }.get(self.state, (1.0, 6, 0.25))
        speed, amp, mix = fc
        return int(
            math.sin(self.float_phase * speed) * amp
            + math.sin(self.float_phase * speed * 2.7 + 1.3) * amp * mix
        )

    # ── paint ──────────────────────────────────────────────

    def paint(self, painter: QPainter, widget_width: int, widget_height: int):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_speech_bubble(painter, widget_width)

        pixmap = self.get_pixmap()
        x = (widget_width - pixmap.width()) // 2
        kirby_area_top = BUBBLE_PAD
        y = kirby_area_top + (self._manifest.size - pixmap.height()) // 2 + self.float_offset()
        painter.drawPixmap(x, y, pixmap)

    def _draw_speech_bubble(self, painter: QPainter, widget_width: int):
        if not self.speech_text:
            return
        text = self.speech_text
        font = QFont("微软雅黑", 10, QFont.Weight.Bold)
        painter.setFont(font)

        max_w = widget_width - 24
        fm = painter.fontMetrics()
        rect = fm.boundingRect(QRect(0, 0, max_w, 2000),
                                Qt.TextFlag.TextWrapAnywhere, text)

        bw = min(rect.width() + 24, max_w)
        bh = rect.height() + 24
        bx = (widget_width - bw) // 2
        by = max(4, (BUBBLE_PAD - bh - 10) // 2)

        tail_x = widget_width // 2
        tail_y = by + bh + 2

        path = QPainterPath()
        radius = 12
        path.addRoundedRect(QRectF(bx, by, bw, bh), radius, radius)

        triangle = QPolygonF([
            QPointF(tail_x - 8, tail_y),
            QPointF(tail_x + 8, tail_y),
            QPointF(tail_x, tail_y + 10),
        ])
        path.addPolygon(triangle)

        painter.setBrush(QBrush(QColor(255, 240, 245)))
        painter.setPen(QPen(QColor(255, 150, 180), 2))
        painter.drawPath(path)

        painter.setPen(QPen(QColor(80, 40, 60)))
        text_rect = QRect(bx + 8, by + 8, bw - 16, bh - 14)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWrapAnywhere, text)
