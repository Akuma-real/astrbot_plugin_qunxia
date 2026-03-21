from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any


SPACE_RE = re.compile(r"\s+")


def join_non_empty_lines(lines: Iterable[str]) -> str:
    return "\n".join(line for line in lines if line)


def normalize_text(text: str) -> str:
    return SPACE_RE.sub(" ", text).strip()


def truncate_text(text: str, max_length: int) -> str:
    clean = normalize_text(text)
    if len(clean) <= max_length:
        return clean
    return f"{clean[: max_length - 1].rstrip()}…"


def unique_texts(values: Iterable[str]) -> list[str]:
    items: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = value.strip()
        if not text:
            continue
        lowered = text.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        items.append(text)
    return items


def strip_command_prefix(message_text: str, command_text: str) -> str:
    normalized_message = normalize_text(message_text)
    normalized_command = normalize_text(command_text).lstrip("/")
    candidates = (
        normalized_command,
        f"/{normalized_command}",
    )
    for candidate in candidates:
        if normalized_message.startswith(candidate):
            return normalized_message[len(candidate) :].strip()
    return normalized_message


def is_command_message(message_text: str) -> bool:
    return normalize_text(message_text).startswith("/")


def extract_message_text(event) -> str:
    message_text = getattr(event, "message_str", "")
    if isinstance(message_text, str) and message_text.strip():
        return message_text.strip()

    message_obj = _pick_value(event, "message_obj", "raw_message")
    text = _pick_value(message_obj, "message_str", "text", "plain_text")
    return str(text).strip() if text else ""


def extract_group_id(event) -> str:
    getter = getattr(event, "get_group_id", None)
    if callable(getter):
        try:
            value = getter()
            if value:
                return str(value).strip()
        except Exception:
            pass

    message_obj = _pick_value(event, "message_obj", "raw_message")
    value = _pick_value(event, "group_id") or _pick_value(message_obj, "group_id", "groupId")
    return str(value).strip() if value else ""


def extract_sender_id(event) -> str:
    getter = getattr(event, "get_sender_id", None)
    if callable(getter):
        try:
            value = getter()
            if value:
                return str(value).strip()
        except Exception:
            pass

    message_obj = _pick_value(event, "message_obj", "raw_message")
    sender = _pick_value(message_obj, "sender", "author", "member")
    value = _pick_value(
        event,
        "sender_id",
        "user_id",
    ) or _pick_value(sender, "user_id", "userId", "id", "qq")
    return str(value).strip() if value else ""


def extract_sender_role(event) -> str:
    message_obj = _pick_value(event, "message_obj", "raw_message")
    sender = _pick_value(message_obj, "sender", "author", "member")
    role = _pick_value(sender, "role", "group_role", "permission")
    if role:
        return str(role).strip()

    if _pick_value(sender, "is_owner"):
        return "owner"
    if _pick_value(sender, "is_admin"):
        return "admin"
    return ""


def extract_message_id(event) -> str:
    getter = getattr(event, "get_message_id", None)
    if callable(getter):
        try:
            value = getter()
            if value:
                return str(value).strip()
        except Exception:
            pass

    message_obj = _pick_value(event, "message_obj", "raw_message")
    value = _pick_value(event, "message_id", "id") or _pick_value(
        message_obj,
        "message_id",
        "msg_id",
        "id",
    )
    return str(value).strip() if value else ""


def _pick_value(source: Any, *names: str) -> Any:
    if source is None:
        return None

    for name in names:
        if isinstance(source, Mapping) and name in source:
            value = source[name]
            if value is not None:
                return value
        if hasattr(source, name):
            value = getattr(source, name)
            if value is not None:
                return value
    return None
