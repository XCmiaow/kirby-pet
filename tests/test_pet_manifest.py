import json
from pathlib import Path

from pet_manifest import load_pet_manifest


def test_load_pet_manifest_resolves_fallback_chain(tmp_path: Path):
    manifest_path = tmp_path / "pet.json"
    manifest_path.write_text(
        json.dumps(
            {
                "name": "Test Pet",
                "size": 128,
                "states": ["idle", "happy", "glow"],
                "fallback": {"glow": "happy"},
                "idle_variants": ["idle"],
                "sleep_timeout_ms": 100,
                "variant_interval_ms": [10, 20],
                "variant_show_ms": [30, 40],
            }
        ),
        encoding="utf-8",
    )

    manifest = load_pet_manifest(manifest_path)

    assert manifest.resolve("glow", {"idle", "happy"}) == "happy"
    assert manifest.resolve("missing", {"idle"}) == "idle"


def test_default_kirby_manifest_uses_desktop_icon_size():
    manifest = load_pet_manifest(Path("assets/kirby.json"))

    assert manifest.size == 200


def test_load_pet_manifest_rejects_missing_idle(tmp_path: Path):
    manifest_path = tmp_path / "pet.json"
    manifest_path.write_text(
        json.dumps(
            {
                "name": "Bad Pet",
                "states": ["blink"],
                "fallback": {},
                "idle_variants": ["blink"],
            }
        ),
        encoding="utf-8",
    )

    try:
        load_pet_manifest(manifest_path)
    except ValueError as exc:
        assert "idle" in str(exc)
    else:
        raise AssertionError("manifest without idle should fail")
