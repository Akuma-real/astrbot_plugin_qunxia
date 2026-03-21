from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping


DEFAULT_SPAM_LIMIT_COUNT = 5
DEFAULT_SPAM_LIMIT_SECONDS = 10
DEFAULT_LEXICON_MATCH_MODE = "exact"
VALID_LEXICON_MATCH_MODES = ("exact", "contains")


@dataclass(frozen=True, slots=True)
class PluginConfig:
    enable_group_admin: bool = True
    enable_bilibili_parser: bool = True
    enable_lexicon: bool = True
    admin_users: tuple[str, ...] = ()
    admin_groups: tuple[str, ...] = ()
    blocked_words: tuple[str, ...] = ()
    spam_limit_count: int = DEFAULT_SPAM_LIMIT_COUNT
    spam_limit_seconds: int = DEFAULT_SPAM_LIMIT_SECONDS
    bili_auto_parse: bool = True
    bili_parse_once: bool = True
    lexicon_match_mode: str = DEFAULT_LEXICON_MATCH_MODE
    lexicon_cooldown_seconds: int = 3

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["admin_users"] = list(self.admin_users)
        data["admin_groups"] = list(self.admin_groups)
        data["blocked_words"] = list(self.blocked_words)
        return data


def normalize_config(raw_config: Mapping[str, Any] | None) -> PluginConfig:
    config = raw_config or {}
    return PluginConfig(
        enable_group_admin=_coerce_bool(config.get("enable_group_admin"), True),
        enable_bilibili_parser=_coerce_bool(
            config.get("enable_bilibili_parser"),
            True,
        ),
        enable_lexicon=_coerce_bool(config.get("enable_lexicon"), True),
        admin_users=_coerce_text_list(config.get("admin_users")),
        admin_groups=_coerce_text_list(config.get("admin_groups")),
        blocked_words=_coerce_text_list(config.get("blocked_words")),
        spam_limit_count=_coerce_int(
            config.get("spam_limit_count"),
            DEFAULT_SPAM_LIMIT_COUNT,
            minimum=1,
        ),
        spam_limit_seconds=_coerce_int(
            config.get("spam_limit_seconds"),
            DEFAULT_SPAM_LIMIT_SECONDS,
            minimum=1,
        ),
        bili_auto_parse=_coerce_bool(config.get("bili_auto_parse"), True),
        bili_parse_once=_coerce_bool(config.get("bili_parse_once"), True),
        lexicon_match_mode=_coerce_match_mode(
            config.get("lexicon_match_mode"),
            DEFAULT_LEXICON_MATCH_MODE,
        ),
        lexicon_cooldown_seconds=_coerce_int(
            config.get("lexicon_cooldown_seconds"),
            3,
            minimum=0,
        ),
    )


def _coerce_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default

    if isinstance(value, bool):
        return value

    if isinstance(value, (int, float)):
        return bool(value)

    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False

    return default


def _coerce_int(value: Any, default: int, *, minimum: int = 0) -> int:
    if value is None:
        return default

    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError):
        return default

    return max(minimum, parsed)


def _coerce_match_mode(value: Any, default: str) -> str:
    if value is None:
        return default

    normalized = str(value).strip().lower()
    aliases = {
        "精确": "exact",
        "精确匹配": "exact",
        "exact": "exact",
        "包含": "contains",
        "包含匹配": "contains",
        "contains": "contains",
    }
    normalized = aliases.get(normalized, normalized)
    if normalized in VALID_LEXICON_MATCH_MODES:
        return normalized
    return default


def _coerce_text_list(value: Any) -> tuple[str, ...]:
    items: list[str] = []
    if value is None:
        return ()

    if isinstance(value, str):
        raw_items = value.replace("\n", ",").split(",")
    elif isinstance(value, (list, tuple, set)):
        raw_items = list(value)
    else:
        raw_items = [value]

    seen: set[str] = set()
    for item in raw_items:
        text = str(item).strip()
        if not text:
            continue
        lowered = text.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        items.append(text)

    return tuple(items)
