"""Shared pytest fixtures for kirby-pet tests."""

import os
import pytest


@pytest.fixture(scope="session")
def qapp():
    """Session-scoped QApplication for headless testing."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    return app


@pytest.fixture(autouse=True)
def _isolate_speech_cache(tmp_path, monkeypatch):
    """Ensure each test uses an isolated speech cache file."""
    import kirby_speech
    cache_file = tmp_path / "speech_cache.json"
    monkeypatch.setattr(kirby_speech, "CACHE_FILE", str(cache_file))
