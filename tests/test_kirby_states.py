import kirby_states as states


def test_resolve_state_uses_fallback_chain():
    available = {"idle", "happy"}

    assert states.resolve_state("glow", available) == "happy"
    assert states.resolve_state("alert", available) == "idle"


def test_resolve_state_defaults_to_idle_for_unknown_or_cycles():
    available = {"idle"}

    assert states.resolve_state("missing", available) == "idle"
    assert states.resolve_state("a", available, fallback={"a": "b", "b": "a"}) == "idle"


def test_idle_variants_are_known_states():
    known = set(states.ALL_STATES)

    assert "idle" in known
    assert set(states.IDLE_VARIANTS).issubset(known)


def test_timed_state_only_finishes_when_state_was_not_overridden():
    assert states.should_return_to_idle("click", "click") is True
    assert states.should_return_to_idle("drag", "click") is False
