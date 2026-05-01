"""Tests for kirby_renderer.py — placeholder drawing, asset loading, float offset."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QPixmap

from kirby_renderer import KirbyRenderer
from kirby_states import ALL_STATES
from pet_manifest import PetManifest


def _dummy_manifest(size=200):
    return PetManifest(
        name="test",
        size=size,
        states=ALL_STATES,
        fallback={"blink": "idle", "walk": "idle"},
        idle_variants=("idle", "blink"),
        egg_variants=(),
        animated_states={},
        sleep_timeout_ms=600000,
        variant_interval_ms=(20000, 40000),
        variant_show_ms=(1500, 3000),
    )


class TestPlaceholderDrawing:
    def test_placeholder_for_all_core_states_does_not_crash(self, qapp):
        renderer = KirbyRenderer(_dummy_manifest(), "/nonexistent")
        for state in ALL_STATES:
            pixmap = renderer._draw_placeholder_pixmap(state)
            assert isinstance(pixmap, QPixmap)
            assert not pixmap.isNull()
            assert pixmap.width() == 200
            assert pixmap.height() == 200

    def test_placeholder_corners_are_transparent(self, qapp):
        renderer = KirbyRenderer(_dummy_manifest(), "/nonexistent")
        pixmap = renderer._draw_placeholder_pixmap("idle")
        img = pixmap.toImage()
        assert img.pixelColor(0, 0).alpha() == 0
        assert img.pixelColor(199, 0).alpha() == 0
        assert img.pixelColor(0, 199).alpha() == 0
        assert img.pixelColor(199, 199).alpha() == 0

    def test_placeholder_scales_with_manifest_size(self, qapp):
        for size in (80, 128, 200):
            renderer = KirbyRenderer(_dummy_manifest(size), "/nonexistent")
            pixmap = renderer._draw_placeholder_pixmap("idle")
            assert pixmap.width() == size
            assert pixmap.height() == size


class TestAssetLoading:
    def test_fallback_when_no_assets_exist(self, qapp, tmp_path):
        manifest = _dummy_manifest()
        renderer = KirbyRenderer(manifest, str(tmp_path))
        pixmap = renderer.get_pixmap("idle")
        assert not pixmap.isNull()

    def test_state_resolution_uses_fallback_chain(self, qapp, tmp_path):
        manifest = _dummy_manifest()
        renderer = KirbyRenderer(manifest, str(tmp_path))
        pixmap = renderer.get_pixmap("blink")
        assert not pixmap.isNull()

    def test_facing_left_flips_pixmap(self, qapp, tmp_path):
        renderer = KirbyRenderer(_dummy_manifest(), str(tmp_path))
        normal = renderer.get_pixmap("idle")
        renderer.facing_left = True
        flipped = renderer.get_pixmap("idle")
        assert not normal.isNull()
        assert not flipped.isNull()


class TestFloatOffset:
    def test_returns_int(self):
        renderer = KirbyRenderer(_dummy_manifest(), "/nonexistent")
        renderer.state = "idle"
        renderer.float_phase = 0.5
        offset = renderer.float_offset()
        assert isinstance(offset, int)

    def test_sleep_float_is_smaller_than_idle(self):
        renderer = KirbyRenderer(_dummy_manifest(), "/nonexistent")
        renderer.float_phase = 1.0
        renderer.state = "idle"
        idle_offset = abs(renderer.float_offset())
        renderer.state = "sleep"
        sleep_offset = abs(renderer.float_offset())
        assert sleep_offset < idle_offset

    def test_float_state_has_larger_offset(self):
        renderer = KirbyRenderer(_dummy_manifest(), "/nonexistent")
        renderer.float_phase = 1.0
        renderer.state = "idle"
        idle_offset = abs(renderer.float_offset())
        renderer.state = "float"
        float_offset = abs(renderer.float_offset())
        assert float_offset > idle_offset


class TestSpeechBubble:
    def test_no_bubble_when_text_is_none(self, qapp, tmp_path):
        renderer = KirbyRenderer(_dummy_manifest(), str(tmp_path))
        renderer.speech_text = None
        renderer.state = "idle"
        pixmap = QPixmap(300, 300)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.paint(painter, 300, 300)
        painter.end()
        img = pixmap.toImage()
        assert img.pixelColor(150, 10).alpha() == 0
