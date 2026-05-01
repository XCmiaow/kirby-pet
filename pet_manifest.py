from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from kirby_states import (
    ALL_STATES,
    EGG_VARIANTS,
    FALLBACK,
    IDLE_VARIANTS,
    SIZE,
    SLEEP_TIMEOUT_MS,
    VARIANT_INTERVAL_MS,
    VARIANT_SHOW_MS,
    resolve_state,
)


@dataclass(frozen=True)
class PetManifest:
    name: str
    size: int
    states: tuple[str, ...]
    fallback: dict[str, str]
    idle_variants: tuple[str, ...]
    egg_variants: tuple[str, ...]
    animated_states: dict[str, list[str]]
    sleep_timeout_ms: int
    variant_interval_ms: tuple[int, int]
    variant_show_ms: tuple[int, int]

    def resolve(self, state: str, available: set[str]) -> str:
        return resolve_state(state, available, self.fallback)


def load_pet_manifest(path: str | Path) -> PetManifest:
    data = json.loads(Path(path).read_text(encoding="utf-8"))

    states = tuple(data.get("states", ALL_STATES))
    if "idle" not in states:
        raise ValueError("pet manifest must define an idle state")

    idle_variants = tuple(data.get("idle_variants", IDLE_VARIANTS))
    missing_variants = [state for state in idle_variants if state not in states]
    if missing_variants:
        raise ValueError(f"idle variants are not states: {missing_variants}")

    egg_variants = tuple(data.get("egg_variants", EGG_VARIANTS))
    if "egg_variants" in data:
        missing_eggs = [state for state in egg_variants if state not in states]
        if missing_eggs:
            raise ValueError(f"egg variants are not states: {missing_eggs}")

    return PetManifest(
        name=data.get("name", "星之卡比"),
        size=int(data.get("size", SIZE)),
        states=states,
        fallback=dict(data.get("fallback", FALLBACK)),
        idle_variants=idle_variants,
        egg_variants=egg_variants,
        animated_states=dict(data.get("animated_states", {})),
        sleep_timeout_ms=int(data.get("sleep_timeout_ms", SLEEP_TIMEOUT_MS)),
        variant_interval_ms=_pair(data.get("variant_interval_ms", VARIANT_INTERVAL_MS)),
        variant_show_ms=_pair(data.get("variant_show_ms", VARIANT_SHOW_MS)),
    )


def _pair(value) -> tuple[int, int]:
    if len(value) != 2:
        raise ValueError("expected a two-value range")
    start, end = int(value[0]), int(value[1])
    if start > end:
        raise ValueError("range start cannot be greater than range end")
    return start, end
