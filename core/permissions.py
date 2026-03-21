from __future__ import annotations

from dataclasses import dataclass

from .config import PluginConfig
from .utils import extract_group_id, extract_sender_id, extract_sender_role


ADMIN_ROLES = {"admin", "administrator", "owner", "group_admin", "super_admin"}


@dataclass(frozen=True, slots=True)
class PermissionResult:
    allowed: bool
    reason: str | None = None


def is_group_allowed(config: PluginConfig, group_id: str) -> bool:
    if not config.admin_groups:
        return True
    return group_id in config.admin_groups


def is_manage_user(config: PluginConfig, event) -> bool:
    sender_id = extract_sender_id(event)
    if sender_id and sender_id in config.admin_users:
        return True

    sender_role = extract_sender_role(event).lower()
    if sender_role in ADMIN_ROLES:
        return True

    is_admin = getattr(event, "is_admin", None)
    if callable(is_admin):
        try:
            return bool(is_admin())
        except Exception:
            return False

    return False


def ensure_manage_permission(config: PluginConfig, event) -> PermissionResult:
    group_id = extract_group_id(event)
    if not group_id:
        return PermissionResult(False, "该命令仅支持群聊使用。")

    if not is_group_allowed(config, group_id):
        return PermissionResult(
            False,
            "当前群未包含在可管理群列表中，请先检查 `admin_groups` 配置。",
        )

    if is_manage_user(config, event):
        return PermissionResult(True)

    return PermissionResult(
        False,
        "仅群管理员、群主或 `admin_users` 中配置的用户可以执行该操作。",
    )
