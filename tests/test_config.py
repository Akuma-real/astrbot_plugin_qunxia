from core.config import (
    DEFAULT_LEXICON_MATCH_MODE,
    DEFAULT_SPAM_LIMIT_COUNT,
    DEFAULT_SPAM_LIMIT_SECONDS,
    normalize_config,
)


def test_normalize_config_uses_defaults_when_missing() -> None:
    config = normalize_config(None)

    assert config.enable_group_admin is True
    assert config.enable_bilibili_parser is True
    assert config.enable_lexicon is True
    assert config.admin_users == ()
    assert config.admin_groups == ()
    assert config.blocked_words == ()
    assert config.spam_limit_count == DEFAULT_SPAM_LIMIT_COUNT
    assert config.spam_limit_seconds == DEFAULT_SPAM_LIMIT_SECONDS
    assert config.lexicon_match_mode == DEFAULT_LEXICON_MATCH_MODE


def test_normalize_config_merges_lists_and_aliases() -> None:
    config = normalize_config(
        {
            "admin_users": ["10001", "10001", "10002"],
            "admin_groups": "20001,20002",
            "blocked_words": ["广告", "广告", "引流"],
            "lexicon_match_mode": "包含匹配",
        }
    )

    assert config.admin_users == ("10001", "10002")
    assert config.admin_groups == ("20001", "20002")
    assert config.blocked_words == ("广告", "引流")
    assert config.lexicon_match_mode == "contains"


def test_normalize_config_coerces_numeric_and_bool_values() -> None:
    config = normalize_config(
        {
            "enable_group_admin": "0",
            "enable_bilibili_parser": "1",
            "enable_lexicon": False,
            "spam_limit_count": "9",
            "spam_limit_seconds": "15",
            "lexicon_cooldown_seconds": "7",
        }
    )

    assert config.enable_group_admin is False
    assert config.enable_bilibili_parser is True
    assert config.enable_lexicon is False
    assert config.spam_limit_count == 9
    assert config.spam_limit_seconds == 15
    assert config.lexicon_cooldown_seconds == 7
