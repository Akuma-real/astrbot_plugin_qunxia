from __future__ import annotations

from typing import Literal

try:
    from ..core.config import PluginConfig
    from ..core.storage import PluginStorage
    from ..core.utils import normalize_text, strip_command_prefix
    from .presentation import (
        render_feedback,
        render_help,
        render_list,
        render_notice,
        render_status,
    )
    from ..services.moderation_service import ModerationDecision, ModerationService
except ImportError:
    from core.config import PluginConfig
    from core.storage import PluginStorage
    from core.utils import normalize_text, strip_command_prefix
    from modules.presentation import (
        render_feedback,
        render_help,
        render_list,
        render_notice,
        render_status,
    )
    from services.moderation_service import ModerationDecision, ModerationService


SensitiveAction = Literal["add", "delete", "list", "unknown"]


class GroupAdminModule:
    def __init__(self, *, storage: PluginStorage, service: ModerationService):
        self._storage = storage
        self._service = service

    def help_text(self) -> str:
        return render_help(
            "群管命令",
            commands=[
                "`/qunxia 群管 帮助`",
                "`/qunxia 群管 开启`",
                "`/qunxia 群管 关闭`",
                "`/qunxia 群管 状态`",
            ],
            sections=[
                (
                    "敏感词",
                    [
                        "`/qunxia 群管 敏感词 添加 <词>`",
                        "`/qunxia 群管 敏感词 删除 <词>`",
                        "`/qunxia 群管 敏感词 列表`",
                    ],
                ),
                ("限频", ["`/qunxia 群管 限频 设置 <次数> <秒数>`"]),
            ],
            tips=["禁言、撤回、踢人等平台能力将在后续版本扩展。"],
        )

    def sensitive_word_help_text(self) -> str:
        return render_help(
            "敏感词命令",
            commands=[
                "`/qunxia 群管 敏感词 添加 <词>`",
                "`/qunxia 群管 敏感词 删除 <词>`",
                "`/qunxia 群管 敏感词 列表`",
            ],
        )

    def rate_limit_help_text(self) -> str:
        return render_notice(
            "限频命令说明",
            "请使用 `/qunxia 群管 限频 设置 <次数> <秒数>`。",
            tips=["例如 `/qunxia 群管 限频 设置 5 10`。"],
        )

    def parse_sensitive_word_command(self, message_text: str) -> tuple[SensitiveAction, str]:
        rest = strip_command_prefix(message_text, "敏感词")
        normalized = normalize_text(rest)
        if normalized == "列表":
            return "list", ""
        if normalized.startswith("添加 "):
            return "add", normalized[3:].strip()
        if normalized.startswith("删除 "):
            return "delete", normalized[3:].strip()
        return "unknown", ""

    def parse_rate_limit_command(self, message_text: str) -> tuple[int, int] | None:
        rest = strip_command_prefix(message_text, "限频")
        normalized = normalize_text(rest)
        if not normalized.startswith("设置 "):
            return None

        parts = normalized[3:].split(" ")
        if len(parts) != 2:
            return None

        try:
            count = int(parts[0])
            seconds = int(parts[1])
        except ValueError:
            return None

        if count <= 0 or seconds <= 0:
            return None
        return count, seconds

    async def get_status_text(self, group_id: str, config: PluginConfig) -> str:
        stored = await self._storage.get_group_admin_settings(group_id)
        status = self._service.build_status(config, stored)
        return render_status(
            "群管状态",
            overview=[("作用范围", "当前群")],
            sections=[
                (
                    "开关状态",
                    [
                        ("模块总开关", "开启" if status.module_enabled else "关闭"),
                        ("当前群开关", "开启" if status.group_enabled else "关闭"),
                    ],
                ),
                (
                    "敏感词",
                    [
                        ("全局敏感词", f"{status.global_blocked_word_count} 个"),
                        ("当前群敏感词", f"{status.group_blocked_word_count} 个"),
                        ("当前生效敏感词", f"{status.effective_blocked_word_count} 个"),
                    ],
                ),
                (
                    "限频",
                    [
                        (
                            "限频配置",
                            f"{status.rate_limit_count} 次 / {status.rate_limit_seconds} 秒",
                        )
                    ],
                ),
            ],
            tips=["刷屏检测与限频共用同一组阈值。"],
        )

    async def set_enabled(
        self,
        group_id: str,
        config: PluginConfig,
        *,
        enabled: bool,
    ) -> str:
        del config
        stored = await self._storage.get_group_admin_settings(group_id)
        payload = self._service.set_group_enabled(stored, enabled)
        await self._storage.save_group_admin_settings(group_id, payload)
        switch_text = "开启" if enabled else "关闭"
        return render_feedback(
            "群管设置已更新",
            f"当前群群管已{switch_text}。",
            details=[("当前群开关", switch_text)],
        )

    async def add_blocked_word(
        self,
        group_id: str,
        config: PluginConfig,
        word: str,
    ) -> str:
        del config
        cleaned = normalize_text(word)
        if not cleaned:
            return render_notice("参数错误", "要添加的敏感词不能为空。")

        stored = await self._storage.get_group_admin_settings(group_id)
        payload, created = self._service.add_blocked_word(stored, cleaned)
        await self._storage.save_group_admin_settings(group_id, payload)
        if created:
            return render_feedback(
                "敏感词已更新",
                "已为当前群添加敏感词。",
                details=[("敏感词", f"`{cleaned}`")],
            )
        return render_notice(
            "敏感词未变更",
            "该敏感词已存在，无需重复添加。",
            details=[("敏感词", f"`{cleaned}`")],
        )

    async def remove_blocked_word(
        self,
        group_id: str,
        config: PluginConfig,
        word: str,
    ) -> str:
        del config
        cleaned = normalize_text(word)
        if not cleaned:
            return render_notice("参数错误", "要删除的敏感词不能为空。")

        stored = await self._storage.get_group_admin_settings(group_id)
        payload, removed = self._service.remove_blocked_word(stored, cleaned)
        await self._storage.save_group_admin_settings(group_id, payload)
        if removed:
            return render_feedback(
                "敏感词已更新",
                "已删除当前群敏感词。",
                details=[("敏感词", f"`{cleaned}`")],
            )
        return render_notice(
            "未找到敏感词",
            "当前群中不存在该敏感词。",
            details=[("敏感词", f"`{cleaned}`")],
        )

    async def list_blocked_words_text(self, group_id: str, config: PluginConfig) -> str:
        stored = await self._storage.get_group_admin_settings(group_id)
        status = self._service.build_status(config, stored)
        return render_list(
            "敏感词列表",
            sections=[
                ("全局敏感词", [f"`{word}`" for word in status.global_blocked_words]),
                ("当前群敏感词", [f"`{word}`" for word in status.group_blocked_words]),
            ],
            empty_text="无",
            tips=["当前群敏感词会与全局敏感词共同生效。"],
        )

    async def set_rate_limit(
        self,
        group_id: str,
        config: PluginConfig,
        *,
        count: int,
        seconds: int,
    ) -> str:
        del config
        stored = await self._storage.get_group_admin_settings(group_id)
        payload = self._service.set_rate_limit(stored, count=count, seconds=seconds)
        await self._storage.save_group_admin_settings(group_id, payload)
        return render_feedback(
            "限频设置已更新",
            "当前群限频配置已保存。",
            details=[("限频配置", f"{count} 次 / {seconds} 秒")],
        )

    async def inspect_message(
        self,
        group_id: str,
        sender_id: str,
        text: str,
        config: PluginConfig,
    ) -> ModerationDecision:
        stored = await self._storage.get_group_admin_settings(group_id)
        settings = self._service.build_settings(config, stored)
        decision = self._service.check_message(group_id, sender_id, text, settings)
        if not decision.blocked:
            return decision

        if decision.reason == "blocked_word":
            reply = render_notice(
                "消息已拦截",
                "检测到违禁内容，消息未继续发送。",
                tips=["如需查看当前配置，请使用 `/qunxia 群管 敏感词 列表`。"],
            )
        elif decision.reason == "repeat_spam":
            reply = render_notice(
                "消息已拦截",
                "检测到重复刷屏，消息未继续发送。",
                tips=["如需调整阈值，请使用 `/qunxia 群管 限频 设置 <次数> <秒数>`。"],
            )
        elif decision.reason == "rate_limit":
            reply = render_notice(
                "消息已拦截",
                decision.reply,
                tips=["如需调整阈值，请使用 `/qunxia 群管 限频 设置 <次数> <秒数>`。"],
            )
        else:
            reply = render_notice("消息已拦截", decision.reply or "消息未继续发送。")

        return ModerationDecision(
            blocked=True,
            reply=reply,
            reason=decision.reason,
        )
