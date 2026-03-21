from __future__ import annotations

from collections.abc import Iterable, Sequence

try:
    from ..core.utils import join_non_empty_lines
except ImportError:
    from core.utils import join_non_empty_lines


FieldItem = tuple[str, str]
TextSection = tuple[str, Sequence[str]]
FieldSection = tuple[str, Sequence[FieldItem]]


def render_help(
    title: str,
    *,
    commands: Sequence[str] | None = None,
    sections: Sequence[TextSection] | None = None,
    tips: Sequence[str] | None = None,
) -> str:
    lines = [title]
    if commands:
        _append_text_section(lines, "常用命令", commands)
    for section_title, items in sections or ():
        _append_text_section(lines, section_title, items)
    if tips:
        _append_text_section(lines, "提示", tips)
    return join_non_empty_lines(lines)


def render_status(
    title: str,
    *,
    overview: Sequence[FieldItem] | None = None,
    sections: Sequence[FieldSection] | None = None,
    tips: Sequence[str] | None = None,
) -> str:
    lines = [title]
    if overview:
        _append_field_section(lines, "概览", overview)
    for section_title, items in sections or ():
        _append_field_section(lines, section_title, items)
    if tips:
        _append_text_section(lines, "提示", tips)
    return join_non_empty_lines(lines)


def render_list(
    title: str,
    *,
    items: Sequence[str] | None = None,
    sections: Sequence[TextSection] | None = None,
    empty_text: str = "暂无内容。",
    tips: Sequence[str] | None = None,
) -> str:
    lines = [title]
    if sections is not None:
        for section_title, section_items in sections:
            _append_text_section(lines, section_title, section_items, empty_text=empty_text)
    else:
        _append_text_section(lines, "列表", items or (), empty_text=empty_text)
    if tips:
        _append_text_section(lines, "提示", tips)
    return join_non_empty_lines(lines)


def render_detail(
    title: str,
    *,
    fields: Sequence[FieldItem],
    tips: Sequence[str] | None = None,
) -> str:
    lines = [title]
    _append_field_section(lines, "详情", fields)
    if tips:
        _append_text_section(lines, "提示", tips)
    return join_non_empty_lines(lines)


def render_feedback(
    title: str,
    message: str,
    *,
    details: Sequence[FieldItem] | None = None,
    tips: Sequence[str] | None = None,
) -> str:
    lines = [title]
    _append_text_section(lines, "结果", [message])
    if details:
        _append_field_section(lines, "详情", details)
    if tips:
        _append_text_section(lines, "提示", tips)
    return join_non_empty_lines(lines)


def render_notice(
    title: str,
    message: str,
    *,
    details: Sequence[FieldItem] | None = None,
    tips: Sequence[str] | None = None,
) -> str:
    lines = [title]
    _append_text_section(lines, "说明", [message])
    if details:
        _append_field_section(lines, "详情", details)
    if tips:
        _append_text_section(lines, "提示", tips)
    return join_non_empty_lines(lines)


def _append_text_section(
    lines: list[str],
    title: str,
    items: Iterable[str],
    *,
    empty_text: str = "暂无内容。",
) -> None:
    _append_section_title(lines, title)

    normalized_items = [item for item in items if str(item).strip()]
    if not normalized_items:
        lines.append(f"- {empty_text}")
        return

    for item in normalized_items:
        _append_bulleted_item(lines, str(item))


def _append_field_section(
    lines: list[str],
    title: str,
    items: Sequence[FieldItem],
) -> None:
    _append_section_title(lines, title)

    if not items:
        lines.append("- 暂无内容。")
        return

    for label, value in items:
        _append_field(lines, label, value)


def _append_section_title(lines: list[str], title: str) -> None:
    if lines:
        lines.append("")
    lines.append(title)


def _append_bulleted_item(lines: list[str], item: str) -> None:
    rows = [row.rstrip() for row in str(item).splitlines() if row.strip()]
    if not rows:
        return

    lines.append(f"- {rows[0]}")
    for row in rows[1:]:
        lines.append(f"  {row}")


def _append_field(lines: list[str], label: str, value: str) -> None:
    rows = [row.rstrip() for row in str(value).splitlines() if row.strip()]
    if not rows:
        lines.append(f"- {label}：-")
        return

    if len(rows) == 1:
        lines.append(f"- {label}：{rows[0]}")
        return

    lines.append(f"- {label}：")
    for row in rows:
        lines.append(f"  {row}")
