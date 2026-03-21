from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Mapping
from dataclasses import dataclass

try:
    from ..core.config import PluginConfig
    from ..core.utils import is_command_message, normalize_text, unique_texts
except ImportError:
    from core.config import PluginConfig
    from core.utils import is_command_message, normalize_text, unique_texts


BLOCKED_WORD_REPLY = "消息包含违禁内容，已被群匣拦截。"
SPAM_REPLY = "检测到重复刷屏，消息已被群匣拦截。"


@dataclass(frozen=True, slots=True)
class ModerationSettings:
    module_enabled: bool
    group_enabled: bool
    global_blocked_words: tuple[str, ...]
    group_blocked_words: tuple[str, ...]
    effective_blocked_words: tuple[str, ...]
    rate_limit_count: int
    rate_limit_seconds: int

    @property
    def enabled(self) -> bool:
        return self.module_enabled and self.group_enabled


@dataclass(frozen=True, slots=True)
class ModerationStatus:
    module_enabled: bool
    group_enabled: bool
    global_blocked_words: tuple[str, ...]
    group_blocked_words: tuple[str, ...]
    effective_blocked_word_count: int
    global_blocked_word_count: int
    group_blocked_word_count: int
    rate_limit_count: int
    rate_limit_seconds: int


@dataclass(frozen=True, slots=True)
class ModerationDecision:
    blocked: bool
    reply: str = ""
    reason: str = ""


class ModerationService:
    def __init__(self):
        self._message_windows: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._repeat_windows: dict[tuple[str, str], deque[tuple[str, float]]] = defaultdict(
            deque
        )

    def build_settings(
        self,
        config: PluginConfig,
        stored_settings: Mapping[str, object] | None,
    ) -> ModerationSettings:
        stored = dict(stored_settings or {})
        group_enabled = bool(stored.get("enabled", True))
        group_words = unique_texts(str(item) for item in stored.get("blocked_words", []))
        effective_words = unique_texts([*config.blocked_words, *group_words])
        rate_limit_count = self._coerce_positive_int(
            stored.get("rate_limit_count"),
            config.spam_limit_count,
        )
        rate_limit_seconds = self._coerce_positive_int(
            stored.get("rate_limit_seconds"),
            config.spam_limit_seconds,
        )
        return ModerationSettings(
            module_enabled=config.enable_group_admin,
            group_enabled=group_enabled,
            global_blocked_words=tuple(config.blocked_words),
            group_blocked_words=tuple(group_words),
            effective_blocked_words=tuple(effective_words),
            rate_limit_count=rate_limit_count,
            rate_limit_seconds=rate_limit_seconds,
        )

    def build_status(
        self,
        config: PluginConfig,
        stored_settings: Mapping[str, object] | None,
    ) -> ModerationStatus:
        settings = self.build_settings(config, stored_settings)
        return ModerationStatus(
            module_enabled=settings.module_enabled,
            group_enabled=settings.group_enabled,
            global_blocked_words=settings.global_blocked_words,
            group_blocked_words=settings.group_blocked_words,
            effective_blocked_word_count=len(settings.effective_blocked_words),
            global_blocked_word_count=len(settings.global_blocked_words),
            group_blocked_word_count=len(settings.group_blocked_words),
            rate_limit_count=settings.rate_limit_count,
            rate_limit_seconds=settings.rate_limit_seconds,
        )

    def set_group_enabled(
        self,
        stored_settings: Mapping[str, object] | None,
        enabled: bool,
    ) -> dict[str, object]:
        payload = dict(stored_settings or {})
        payload["enabled"] = enabled
        return payload

    def add_blocked_word(
        self,
        stored_settings: Mapping[str, object] | None,
        word: str,
    ) -> tuple[dict[str, object], bool]:
        payload = dict(stored_settings or {})
        blocked_words = unique_texts(str(item) for item in payload.get("blocked_words", []))
        lowered = {item.lower() for item in blocked_words}
        created = word.lower() not in lowered
        if created:
            blocked_words.append(word)
        payload["blocked_words"] = blocked_words
        return payload, created

    def remove_blocked_word(
        self,
        stored_settings: Mapping[str, object] | None,
        word: str,
    ) -> tuple[dict[str, object], bool]:
        payload = dict(stored_settings or {})
        blocked_words = unique_texts(str(item) for item in payload.get("blocked_words", []))
        next_words = [item for item in blocked_words if item.lower() != word.lower()]
        removed = len(next_words) != len(blocked_words)
        payload["blocked_words"] = next_words
        return payload, removed

    def set_rate_limit(
        self,
        stored_settings: Mapping[str, object] | None,
        *,
        count: int,
        seconds: int,
    ) -> dict[str, object]:
        payload = dict(stored_settings or {})
        payload["rate_limit_count"] = max(1, count)
        payload["rate_limit_seconds"] = max(1, seconds)
        return payload

    def check_message(
        self,
        group_id: str,
        sender_id: str,
        text: str,
        settings: ModerationSettings,
        *,
        now: float | None = None,
    ) -> ModerationDecision:
        if not settings.enabled:
            return ModerationDecision(False)

        normalized = normalize_text(text)
        if not normalized or is_command_message(normalized):
            return ModerationDecision(False)

        lowered = normalized.lower()
        for word in settings.effective_blocked_words:
            if word.lower() in lowered:
                return ModerationDecision(True, BLOCKED_WORD_REPLY, "blocked_word")

        current_time = now if now is not None else time.time()
        normalized_sender_id = sender_id.strip()
        if not normalized_sender_id:
            return ModerationDecision(False)

        sender_key = (group_id, normalized_sender_id)
        if self._is_repeated_spam(sender_key, lowered, settings, current_time):
            return ModerationDecision(True, SPAM_REPLY, "repeat_spam")

        if self._is_rate_limited(sender_key, settings, current_time):
            return ModerationDecision(
                True,
                f"检测到发送过快，{settings.rate_limit_seconds} 秒内最多允许发送 {settings.rate_limit_count} 条消息。",
                "rate_limit",
            )

        return ModerationDecision(False)

    def _is_repeated_spam(
        self,
        sender_key: tuple[str, str],
        text: str,
        settings: ModerationSettings,
        current_time: float,
    ) -> bool:
        window = self._repeat_windows[sender_key]
        self._prune_repeat_window(window, settings.rate_limit_seconds, current_time)
        window.append((text, current_time))
        same_text_count = sum(1 for item, _ in window if item == text)
        return same_text_count >= settings.rate_limit_count

    def _is_rate_limited(
        self,
        sender_key: tuple[str, str],
        settings: ModerationSettings,
        current_time: float,
    ) -> bool:
        window = self._message_windows[sender_key]
        self._prune_timestamp_window(window, settings.rate_limit_seconds, current_time)
        window.append(current_time)
        return len(window) > settings.rate_limit_count

    def _prune_repeat_window(
        self,
        window: deque[tuple[str, float]],
        seconds: int,
        current_time: float,
    ) -> None:
        cutoff = current_time - seconds
        while window and window[0][1] < cutoff:
            window.popleft()

    def _prune_timestamp_window(
        self,
        window: deque[float],
        seconds: int,
        current_time: float,
    ) -> None:
        cutoff = current_time - seconds
        while window and window[0] < cutoff:
            window.popleft()

    def _coerce_positive_int(self, value: object, default: int) -> int:
        try:
            return max(1, int(str(value)))
        except (TypeError, ValueError):
            return default
