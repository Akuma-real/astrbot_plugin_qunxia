from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

try:
    from ..core.config import PluginConfig
    from ..core.utils import is_command_message, normalize_text
except ImportError:
    from core.config import PluginConfig
    from core.utils import is_command_message, normalize_text


@dataclass(frozen=True, slots=True)
class LexiconEntry:
    keyword: str
    reply: str
    match_mode: str


@dataclass(frozen=True, slots=True)
class LexiconSettings:
    module_enabled: bool
    group_enabled: bool
    default_match_mode: str
    cooldown_seconds: int

    @property
    def enabled(self) -> bool:
        return self.module_enabled and self.group_enabled


@dataclass(frozen=True, slots=True)
class LexiconStatus:
    module_enabled: bool
    group_enabled: bool
    default_match_mode: str
    cooldown_seconds: int
    group_entry_count: int
    global_entry_count: int


@dataclass(frozen=True, slots=True)
class LexiconMatch:
    scope: str
    entry: LexiconEntry
    reply: str


class LexiconService:
    def __init__(self):
        self._cooldowns: dict[tuple[str, str], float] = {}

    def build_settings(
        self,
        config: PluginConfig,
        stored_settings: Mapping[str, object] | None,
    ) -> LexiconSettings:
        stored = dict(stored_settings or {})
        return LexiconSettings(
            module_enabled=config.enable_lexicon,
            group_enabled=bool(stored.get("enabled", True)),
            default_match_mode=config.lexicon_match_mode,
            cooldown_seconds=max(0, config.lexicon_cooldown_seconds),
        )

    def build_status(
        self,
        config: PluginConfig,
        stored_settings: Mapping[str, object] | None,
        *,
        group_entries: Sequence[Mapping[str, object]],
        global_entries: Sequence[Mapping[str, object]],
    ) -> LexiconStatus:
        settings = self.build_settings(config, stored_settings)
        return LexiconStatus(
            module_enabled=settings.module_enabled,
            group_enabled=settings.group_enabled,
            default_match_mode=settings.default_match_mode,
            cooldown_seconds=settings.cooldown_seconds,
            group_entry_count=len(self.normalize_entries(group_entries)),
            global_entry_count=len(self.normalize_entries(global_entries)),
        )

    def set_group_enabled(
        self,
        stored_settings: Mapping[str, object] | None,
        enabled: bool,
    ) -> dict[str, object]:
        payload = dict(stored_settings or {})
        payload["enabled"] = enabled
        return payload

    def normalize_entries(
        self,
        raw_entries: Sequence[Mapping[str, object]] | None,
    ) -> list[LexiconEntry]:
        entries: list[LexiconEntry] = []
        for item in raw_entries or []:
            keyword = normalize_text(str(item.get("keyword") or ""))
            reply = str(item.get("reply") or "").strip()
            match_mode = str(item.get("match_mode") or "exact").strip().lower()
            if match_mode not in {"exact", "contains"}:
                match_mode = "exact"
            if keyword and reply:
                entries.append(
                    LexiconEntry(
                        keyword=keyword,
                        reply=reply,
                        match_mode=match_mode,
                    )
                )
        return entries

    def upsert_entry(
        self,
        raw_entries: Sequence[Mapping[str, object]] | None,
        *,
        keyword: str,
        reply: str,
        match_mode: str,
    ) -> tuple[list[dict[str, str]], bool]:
        normalized_keyword = normalize_text(keyword)
        normalized_reply = reply.strip()
        normalized_mode = match_mode if match_mode in {"exact", "contains"} else "exact"
        entries = self.normalize_entries(raw_entries)
        created = True

        for index, entry in enumerate(entries):
            if entry.keyword.lower() == normalized_keyword.lower():
                entries[index] = LexiconEntry(
                    keyword=normalized_keyword,
                    reply=normalized_reply,
                    match_mode=normalized_mode,
                )
                created = False
                break
        else:
            entries.append(
                LexiconEntry(
                    keyword=normalized_keyword,
                    reply=normalized_reply,
                    match_mode=normalized_mode,
                )
            )

        return [self._entry_to_dict(item) for item in entries], created

    def delete_entry(
        self,
        raw_entries: Sequence[Mapping[str, object]] | None,
        keyword: str,
    ) -> tuple[list[dict[str, str]], bool]:
        normalized_keyword = normalize_text(keyword)
        entries = self.normalize_entries(raw_entries)
        next_entries = [
            entry for entry in entries if entry.keyword.lower() != normalized_keyword.lower()
        ]
        removed = len(next_entries) != len(entries)
        return [self._entry_to_dict(item) for item in next_entries], removed

    def get_entry(
        self,
        raw_entries: Sequence[Mapping[str, object]] | None,
        keyword: str,
    ) -> LexiconEntry | None:
        normalized_keyword = normalize_text(keyword)
        for entry in self.normalize_entries(raw_entries):
            if entry.keyword.lower() == normalized_keyword.lower():
                return entry
        return None

    def match_message(
        self,
        *,
        group_id: str,
        sender_id: str,
        text: str,
        settings: LexiconSettings,
        group_entries: Sequence[Mapping[str, object]] | None,
        global_entries: Sequence[Mapping[str, object]] | None,
        now: float | None = None,
    ) -> LexiconMatch | None:
        if not settings.enabled:
            return None

        normalized_text = normalize_text(text)
        if not normalized_text or is_command_message(normalized_text):
            return None

        current_time = now if now is not None else time.time()
        entries = [
            ("group", entry) for entry in self.normalize_entries(group_entries)
        ] + [("global", entry) for entry in self.normalize_entries(global_entries)]

        exact_entries = [item for item in entries if item[1].match_mode == "exact"]
        contains_entries = [item for item in entries if item[1].match_mode == "contains"]

        for scope, entry in [*exact_entries, *contains_entries]:
            if self._matched(normalized_text, entry):
                cooldown_key = self._cooldown_key(group_id, sender_id, scope, entry.keyword)
                if not self._acquire_cooldown(
                    cooldown_key,
                    current_time,
                    settings.cooldown_seconds,
                ):
                    return None

                return LexiconMatch(scope=scope, entry=entry, reply=entry.reply)
        return None

    def _matched(self, text: str, entry: LexiconEntry) -> bool:
        if entry.match_mode == "exact":
            return text.lower() == entry.keyword.lower()
        return entry.keyword.lower() in text.lower()

    def _cooldown_key(
        self,
        group_id: str,
        sender_id: str,
        scope: str,
        keyword: str,
    ) -> tuple[str, str]:
        return f"{group_id}:{sender_id}:{scope}", keyword.lower()

    def _acquire_cooldown(
        self,
        cooldown_key: tuple[str, str],
        current_time: float,
        cooldown_seconds: int,
    ) -> bool:
        if cooldown_seconds <= 0:
            return True

        last_trigger_at = self._cooldowns.get(cooldown_key)
        if last_trigger_at is not None and current_time - last_trigger_at < cooldown_seconds:
            return False

        self._cooldowns[cooldown_key] = current_time
        self._prune_cooldowns(current_time, cooldown_seconds)
        return True

    def _prune_cooldowns(self, current_time: float, cooldown_seconds: int) -> None:
        cutoff = current_time - max(cooldown_seconds, 1) * 10
        expired = [
            key for key, timestamp in self._cooldowns.items() if timestamp < cutoff
        ]
        for key in expired:
            self._cooldowns.pop(key, None)

    def _entry_to_dict(self, entry: LexiconEntry) -> dict[str, str]:
        return {
            "keyword": entry.keyword,
            "reply": entry.reply,
            "match_mode": entry.match_mode,
        }
