from core.config import normalize_config
from services.lexicon_service import LexiconService


def test_lexicon_upsert_and_get_entry() -> None:
    service = LexiconService()
    payload, created = service.upsert_entry(
        [],
        keyword="你好",
        reply="你好呀",
        match_mode="exact",
    )

    assert created is True
    entry = service.get_entry(payload, "你好")
    assert entry is not None
    assert entry.reply == "你好呀"


def test_lexicon_matches_exact_before_contains() -> None:
    service = LexiconService()
    config = normalize_config({"lexicon_match_mode": "contains"})
    settings = service.build_settings(config, {})
    group_entries = [
        {"keyword": "你好", "reply": "精确命中", "match_mode": "exact"},
        {"keyword": "你", "reply": "包含命中", "match_mode": "contains"},
    ]

    result = service.match_message(
        group_id="g1",
        sender_id="u1",
        text="你好",
        settings=settings,
        group_entries=group_entries,
        global_entries=[],
        now=1.0,
    )

    assert result is not None
    assert result.reply == "精确命中"


def test_lexicon_respects_cooldown() -> None:
    service = LexiconService()
    config = normalize_config({"lexicon_cooldown_seconds": 5})
    settings = service.build_settings(config, {})
    entries = [{"keyword": "hello", "reply": "world", "match_mode": "exact"}]

    first = service.match_message(
        group_id="g1",
        sender_id="u1",
        text="hello",
        settings=settings,
        group_entries=entries,
        global_entries=[],
        now=1.0,
    )
    second = service.match_message(
        group_id="g1",
        sender_id="u1",
        text="hello",
        settings=settings,
        group_entries=entries,
        global_entries=[],
        now=3.0,
    )

    assert first is not None
    assert second is None
