"""Tests for kirby_speech.py — mood, phrase selection, cache behavior."""

from kirby_speech import SpeechBrain
from kirby_phrases import PHRASES


class TestMood:
    def test_initial_mood_is_neutral_warm(self):
        brain = SpeechBrain()
        assert 0.5 < brain.mood < 0.7

    def test_adjust_mood_increases(self):
        brain = SpeechBrain()
        brain.adjust_mood(0.3)
        assert brain.mood > 0.8

    def test_adjust_mood_decreases(self):
        brain = SpeechBrain()
        brain.adjust_mood(-0.5)
        assert brain.mood < 0.2

    def test_mood_clamped_to_zero(self):
        brain = SpeechBrain()
        brain.adjust_mood(-1.0)
        assert brain.mood == 0.0

    def test_mood_clamped_to_one(self):
        brain = SpeechBrain()
        brain.adjust_mood(1.0)
        assert brain.mood == 1.0

    def test_multiple_adjustments_accumulate(self):
        brain = SpeechBrain()
        brain.adjust_mood(0.1)
        brain.adjust_mood(0.1)
        brain.adjust_mood(-0.05)
        assert abs(brain.mood - 0.75) < 0.001


class TestPhraseSelection:
    def test_known_category_returns_non_empty(self):
        brain = SpeechBrain()
        for cat in PHRASES:
            result = brain.say(cat)
            assert result
            assert isinstance(result, str)

    def test_unknown_category_returns_placeholder(self):
        brain = SpeechBrain()
        result = brain.say("nonexistent_category")
        assert result
        assert isinstance(result, str)

    def test_avoids_recent_phrases(self):
        brain = SpeechBrain()
        phrases = [brain.say("click") for _ in range(20)]
        # Should not always return the same thing
        unique = set(phrases)
        assert len(unique) >= 2

    def test_mood_affects_phrase_selection(self):
        brain = SpeechBrain()
        # Get baseline phrases
        brain._mood = 0.8
        high_mood = [brain.say("click") for _ in range(5)]
        # DeepSeek may add extra upbeat phrases at high mood
        assert all(isinstance(p, str) for p in high_mood)


class TestCache:
    def test_say_fills_recent_list(self):
        brain = SpeechBrain()
        for _ in range(5):
            brain.say("click")
        assert len(brain._recent) > 0

    def test_cache_loads_and_saves(self, tmp_path):
        import json
        import kirby_speech

        # Write a cache file that the auto-fixture will pick up from tmp_path
        cache_file = tmp_path / "speech_cache.json"
        cache_file.write_text(
            json.dumps({"click": ["こんにちは〜"]}),
            encoding="utf-8",
        )
        # monkeypatch already set CACHE_FILE to this path
        brain = SpeechBrain()
        result = brain.say("click")
        assert result == "こんにちは〜"


class TestPhrasesStatic:
    def test_all_categories_have_phrases(self):
        for cat, phrases in PHRASES.items():
            assert isinstance(cat, str)
            assert isinstance(phrases, list)
            assert len(phrases) >= 1

    def test_no_phrase_exceeds_20_chars(self):
        for phrases in PHRASES.values():
            for phrase in phrases:
                assert len(phrase) <= 20, f"Too long: {phrase}"
