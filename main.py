from __future__ import annotations

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

try:
    from .core.config import PluginConfig, normalize_config
    from .core.permissions import ensure_manage_permission, is_group_allowed
    from .core.storage import PluginStorage
    from .core.utils import (
        extract_group_id,
        extract_message_id,
        extract_message_text,
        extract_sender_id,
        normalize_text,
        strip_command_prefix,
    )
    from .modules.bilibili_parser import BiliRenderResult, BilibiliParserModule
    from .modules.group_admin import GroupAdminModule
    from .modules.lexicon import LexiconModule
    from .modules.presentation import render_notice
    from .modules.qunxia import QunxiaModule
    from .services.bili_service import BiliService
    from .services.lexicon_service import LexiconService
    from .services.moderation_service import ModerationService
except ImportError:
    from core.config import PluginConfig, normalize_config
    from core.permissions import ensure_manage_permission, is_group_allowed
    from core.storage import PluginStorage
    from core.utils import (
        extract_group_id,
        extract_message_id,
        extract_message_text,
        extract_sender_id,
        normalize_text,
        strip_command_prefix,
    )
    from modules.bilibili_parser import BiliRenderResult, BilibiliParserModule
    from modules.group_admin import GroupAdminModule
    from modules.lexicon import LexiconModule
    from modules.presentation import render_notice
    from modules.qunxia import QunxiaModule
    from services.bili_service import BiliService
    from services.lexicon_service import LexiconService
    from services.moderation_service import ModerationService


PLUGIN_NAME = "astrbot_plugin_qunxia"
PLUGIN_VERSION = "0.2.2"
PLUGIN_REPO = "https://github.com/Akuma-real/astrbot_plugin_qunxia.git"


@register(
    PLUGIN_NAME,
    "Akuma",
    "群匣：群管、Bilibili 解析与词库综合插件",
    PLUGIN_VERSION,
    PLUGIN_REPO,
)
class QunxiaPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig | None = None):
        super().__init__(context)
        self.raw_config = config
        self.plugin_config = normalize_config(config)
        self.storage = PluginStorage(self, plugin_name=PLUGIN_NAME)
        self.moderation_service = ModerationService()
        self.bili_service = BiliService()
        self.lexicon_service = LexiconService()
        self.group_admin_module = GroupAdminModule(
            storage=self.storage,
            service=self.moderation_service,
        )
        self.bili_module = BilibiliParserModule(
            storage=self.storage,
            service=self.bili_service,
        )
        self.lexicon_module = LexiconModule(
            storage=self.storage,
            service=self.lexicon_service,
        )
        self.qunxia_module = QunxiaModule(
            storage=self.storage,
            moderation_service=self.moderation_service,
            bili_service=self.bili_service,
            lexicon_service=self.lexicon_service,
        )

    async def initialize(self) -> None:
        config = self._reload_config()
        logger.info(
            "%s 已初始化，群管=%s，B站解析=%s，词库=%s",
            PLUGIN_NAME,
            config.enable_group_admin,
            config.enable_bilibili_parser,
            config.enable_lexicon,
        )

    async def terminate(self) -> None:
        await self.bili_service.aclose()
        logger.info("%s 已卸载", PLUGIN_NAME)

    @filter.command_group("qunxia")
    async def qunxia(self, event: AstrMessageEvent | None = None):
        """群匣综合命令组。"""
        if event is None:
            return
        yield event.plain_result(self.qunxia_module.help_text())

    @qunxia.command("帮助")
    async def qunxia_help(self, event: AstrMessageEvent):
        """查看群匣综合帮助。"""
        yield event.plain_result(self.qunxia_module.help_text())

    @qunxia.command("状态")
    async def qunxia_status(self, event: AstrMessageEvent):
        """查看群匣综合状态。"""
        config = self._reload_config()
        group_id = extract_group_id(event)
        yield event.plain_result(
            await self.qunxia_module.get_status_text(group_id, config)
        )

    @qunxia.command("群管")
    async def qunxia_group_admin(self, event: AstrMessageEvent):
        """通过群匣入口处理群管命令。"""
        config = self._reload_config()
        group_id = extract_group_id(event)
        command_text = self._extract_qunxia_subcommand(event.message_str, "群管")
        if not command_text or command_text == "帮助":
            yield event.plain_result(self.group_admin_module.help_text())
            return

        if not group_id:
            yield event.plain_result(
                render_notice(
                    "使用范围限制",
                    "`/qunxia 群管` 相关命令仅支持群聊使用。",
                )
            )
            return

        if command_text == "状态":
            yield event.plain_result(
                await self.group_admin_module.get_status_text(group_id, config)
            )
            return

        if command_text == "开启":
            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return
            yield event.plain_result(
                await self.group_admin_module.set_enabled(group_id, config, enabled=True)
            )
            return

        if command_text == "关闭":
            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return
            yield event.plain_result(
                await self.group_admin_module.set_enabled(group_id, config, enabled=False)
            )
            return

        if command_text.startswith("敏感词"):
            action, word = self.group_admin_module.parse_sensitive_word_command(
                command_text
            )
            if action == "list":
                yield event.plain_result(
                    await self.group_admin_module.list_blocked_words_text(
                        group_id,
                        config,
                    )
                )
                return

            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return

            if action == "add" and word:
                yield event.plain_result(
                    await self.group_admin_module.add_blocked_word(
                        group_id,
                        config,
                        word,
                    )
                )
                return

            if action == "delete" and word:
                yield event.plain_result(
                    await self.group_admin_module.remove_blocked_word(
                        group_id,
                        config,
                        word,
                    )
                )
                return

            yield event.plain_result(self.group_admin_module.sensitive_word_help_text())
            return

        if command_text.startswith("限频"):
            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return

            parsed = self.group_admin_module.parse_rate_limit_command(command_text)
            if not parsed:
                yield event.plain_result(self.group_admin_module.rate_limit_help_text())
                return

            count, seconds = parsed
            yield event.plain_result(
                await self.group_admin_module.set_rate_limit(
                    group_id,
                    config,
                    count=count,
                    seconds=seconds,
                )
            )
            return

        yield event.plain_result(self.group_admin_module.help_text())

    @qunxia.command("bili")
    async def qunxia_bilibili(self, event: AstrMessageEvent):
        """通过群匣入口处理 Bilibili 命令。"""
        config = self._reload_config()
        group_id = extract_group_id(event)
        command_text = self._extract_qunxia_subcommand(event.message_str, "bili")
        if not command_text or command_text == "帮助":
            yield event.plain_result(self.bili_module.help_text())
            return

        if command_text == "状态":
            yield event.plain_result(
                await self.bili_module.get_status_text(group_id, config)
            )
            return

        if command_text.startswith("自动解析"):
            if not group_id:
                yield event.plain_result(
                    render_notice(
                        "使用范围限制",
                        "`/qunxia bili 自动解析 ...` 仅支持群聊使用。",
                    )
                )
                return

            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return

            enabled = self.bili_module.parse_auto_parse_command(command_text)
            if enabled is None:
                yield event.plain_result(self.bili_module.auto_parse_help_text())
                return

            yield event.plain_result(
                await self.bili_module.set_auto_parse(
                    group_id,
                    config,
                    enabled=enabled,
                )
            )
            return

        yield event.plain_result(self.bili_module.help_text())

    @qunxia.command("词库")
    async def qunxia_lexicon(self, event: AstrMessageEvent):
        """通过群匣入口处理词库命令。"""
        config = self._reload_config()
        group_id = extract_group_id(event)
        command_text = self._extract_qunxia_subcommand(event.message_str, "词库")
        if not command_text or command_text == "帮助":
            yield event.plain_result(self.lexicon_module.help_text())
            return

        if not group_id:
            yield event.plain_result(
                render_notice(
                    "使用范围限制",
                    "`/qunxia 词库` 相关命令仅支持群聊使用。",
                )
            )
            return

        if command_text == "状态":
            yield event.plain_result(
                await self.lexicon_module.get_status_text(group_id, config)
            )
            return

        if command_text == "列表":
            yield event.plain_result(
                await self.lexicon_module.list_entries(group_id, config)
            )
            return

        if command_text == "开启":
            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return
            yield event.plain_result(
                await self.lexicon_module.set_enabled(group_id, config, enabled=True)
            )
            return

        if command_text == "关闭":
            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return
            yield event.plain_result(
                await self.lexicon_module.set_enabled(group_id, config, enabled=False)
            )
            return

        if command_text.startswith("添加"):
            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return

            parsed = self.lexicon_module.parse_add_command(command_text)
            if not parsed:
                yield event.plain_result(self.lexicon_module.add_help_text())
                return

            keyword, reply = parsed
            yield event.plain_result(
                await self.lexicon_module.add_entry(group_id, config, keyword, reply)
            )
            return

        if command_text.startswith("删除"):
            permission = ensure_manage_permission(config, event)
            if not permission.allowed:
                yield event.plain_result(
                    render_notice("权限不足", permission.reason or "你没有权限执行该操作。")
                )
                return

            keyword = self.lexicon_module.parse_simple_keyword_command(
                command_text,
                command_name="删除",
            )
            if not keyword:
                yield event.plain_result(self.lexicon_module.delete_help_text())
                return

            yield event.plain_result(
                await self.lexicon_module.remove_entry(group_id, keyword)
            )
            return

        if command_text.startswith("查看"):
            keyword = self.lexicon_module.parse_simple_keyword_command(
                command_text,
                command_name="查看",
            )
            if not keyword:
                yield event.plain_result(self.lexicon_module.view_help_text())
                return

            yield event.plain_result(
                await self.lexicon_module.view_entry(group_id, config, keyword)
            )
            return

        yield event.plain_result(self.lexicon_module.help_text())

    @filter.event_message_type(filter.EventMessageType.GROUP_MESSAGE)
    async def on_group_message(self, event: AstrMessageEvent):
        """处理群聊消息监听。"""
        config = self._reload_config()
        group_id = extract_group_id(event)
        if not group_id or not is_group_allowed(config, group_id):
            return

        text = extract_message_text(event)
        sender_id = extract_sender_id(event)
        message_id = extract_message_id(event)
        if not text:
            return

        moderation_result = await self.group_admin_module.inspect_message(
            group_id,
            sender_id,
            text,
            config,
        )
        if moderation_result.blocked:
            yield event.plain_result(moderation_result.reply)
            event.stop_event()
            return

        bili_reply = await self.bili_module.handle_message(
            group_id,
            message_id,
            text,
            config,
        )
        if bili_reply:
            yield await self._build_bili_result(event, bili_reply)
            return

        lexicon_reply = await self.lexicon_module.handle_message(
            group_id,
            sender_id,
            text,
            config,
        )
        if lexicon_reply:
            yield event.plain_result(lexicon_reply)

    def _reload_config(self) -> PluginConfig:
        self.plugin_config = normalize_config(self.raw_config)
        return self.plugin_config

    def _extract_qunxia_subcommand(
        self,
        message_text: str,
        namespace: str | None = None,
    ) -> str:
        command_text = "/qunxia" if not namespace else f"/qunxia {namespace}"
        return normalize_text(strip_command_prefix(message_text, command_text))

    async def _build_bili_result(
        self,
        event: AstrMessageEvent,
        reply: BiliRenderResult,
    ):
        result = event.make_result()
        result.message(reply.text)
        if reply.cover_url:
            result.url_image(reply.cover_url)
        return result
