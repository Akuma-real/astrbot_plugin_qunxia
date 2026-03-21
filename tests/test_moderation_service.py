from core.config import normalize_config
from services.moderation_service import ModerationService


def test_moderation_blocks_configured_sensitive_word() -> None:
    service = ModerationService()
    config = normalize_config({"blocked_words": ["违禁词"]})
    settings = service.build_settings(config, {})

    result = service.check_message(
        "group-1",
        "user-1",
        "这里有违禁词内容",
        settings,
        now=1.0,
    )

    assert result.blocked is True
    assert result.reason == "blocked_word"


def test_moderation_detects_repeated_spam() -> None:
    service = ModerationService()
    config = normalize_config({"spam_limit_count": 3, "spam_limit_seconds": 10})
    settings = service.build_settings(config, {})

    assert service.check_message("g1", "u1", "刷屏", settings, now=1.0).blocked is False
    assert service.check_message("g1", "u1", "刷屏", settings, now=2.0).blocked is False

    result = service.check_message("g1", "u1", "刷屏", settings, now=3.0)

    assert result.blocked is True
    assert result.reason == "repeat_spam"


def test_moderation_detects_rate_limit() -> None:
    service = ModerationService()
    config = normalize_config({"spam_limit_count": 2, "spam_limit_seconds": 10})
    settings = service.build_settings(config, {})

    assert service.check_message("g2", "u2", "消息1", settings, now=1.0).blocked is False
    assert service.check_message("g2", "u2", "消息2", settings, now=2.0).blocked is False

    result = service.check_message("g2", "u2", "消息3", settings, now=3.0)

    assert result.blocked is True
    assert result.reason == "rate_limit"


def test_moderation_does_not_share_windows_when_sender_id_missing() -> None:
    service = ModerationService()
    config = normalize_config({"spam_limit_count": 2, "spam_limit_seconds": 10})
    settings = service.build_settings(config, {})

    first = service.check_message("g3", "", "重复内容", settings, now=1.0)
    second = service.check_message("g3", "", "重复内容", settings, now=2.0)
    third = service.check_message("g3", "   ", "消息3", settings, now=3.0)

    assert first.blocked is False
    assert second.blocked is False
    assert third.blocked is False
