from __future__ import annotations

try:
    from ..core.config import PluginConfig
    from ..core.storage import PluginStorage
    from .presentation import render_help, render_status
    from ..services.bili_service import BiliService
    from ..services.lexicon_service import LexiconService
    from ..services.moderation_service import ModerationService
except ImportError:
    from core.config import PluginConfig
    from core.storage import PluginStorage
    from modules.presentation import render_help, render_status
    from services.bili_service import BiliService
    from services.lexicon_service import LexiconService
    from services.moderation_service import ModerationService


class QunxiaModule:
    def __init__(
        self,
        *,
        storage: PluginStorage,
        moderation_service: ModerationService,
        bili_service: BiliService,
        lexicon_service: LexiconService,
    ):
        self._storage = storage
        self._moderation_service = moderation_service
        self._bili_service = bili_service
        self._lexicon_service = lexicon_service

    def help_text(self) -> str:
        return render_help(
            "群匣综合命令",
            commands=[
                "`/qunxia`",
                "`/qunxia 帮助`",
                "`/qunxia 状态`",
            ],
            sections=[
                (
                    "模块入口",
                    [
                        "`/qunxia 群管 ...` 群管、敏感词、限频",
                        "`/qunxia bili ...` B 站解析与自动解析开关",
                        "`/qunxia 词库 ...` 词条管理与状态查询",
                    ],
                )
            ],
            tips=["建议先使用 `/qunxia 状态` 查看当前会话或当前群的整体配置。"],
        )

    async def get_status_text(self, group_id: str | None, config: PluginConfig) -> str:
        current_group_id = (group_id or "").strip()
        moderation_stored = (
            await self._storage.get_group_admin_settings(current_group_id)
            if current_group_id
            else {}
        )
        bili_stored = (
            await self._storage.get_bili_settings(current_group_id)
            if current_group_id
            else {}
        )
        lexicon_stored = (
            await self._storage.get_lexicon_settings(current_group_id)
            if current_group_id
            else {}
        )
        group_entries = (
            await self._storage.get_lexicon_entries(group_id=current_group_id)
            if current_group_id
            else []
        )
        global_entries = await self._storage.get_lexicon_entries(scope="global")

        moderation_status = self._moderation_service.build_status(
            config,
            moderation_stored,
        )
        bili_status = self._bili_service.build_status(config, bili_stored)
        lexicon_status = self._lexicon_service.build_status(
            config,
            lexicon_stored,
            group_entries=group_entries,
            global_entries=global_entries,
        )
        scope_text = "当前群" if current_group_id else "当前会话"

        return render_status(
            "群匣状态总览",
            overview=[("作用范围", scope_text)],
            sections=[
                (
                    "群管",
                    [
                        ("模块总开关", "开启" if moderation_status.module_enabled else "关闭"),
                        ("当前群开关", "开启" if moderation_status.group_enabled else "关闭"),
                        ("当前生效敏感词", f"{moderation_status.effective_blocked_word_count} 个"),
                        (
                            "限频配置",
                            f"{moderation_status.rate_limit_count} 次 / "
                            f"{moderation_status.rate_limit_seconds} 秒",
                        ),
                    ],
                ),
                (
                    "B 站",
                    [
                        ("模块总开关", "开启" if bili_status.module_enabled else "关闭"),
                        ("自动解析", "开启" if bili_status.auto_parse_enabled else "关闭"),
                        ("同消息仅解析一次", "开启" if bili_status.parse_once else "关闭"),
                    ],
                ),
                (
                    "词库",
                    [
                        ("模块总开关", "开启" if lexicon_status.module_enabled else "关闭"),
                        ("当前群开关", "开启" if lexicon_status.group_enabled else "关闭"),
                        ("当前群词条数", str(lexicon_status.group_entry_count)),
                        ("全局词条数", str(lexicon_status.global_entry_count)),
                        ("词库冷却", f"{lexicon_status.cooldown_seconds} 秒"),
                    ],
                ),
            ],
            tips=["详细操作请使用 `/qunxia 群管`、`/qunxia bili`、`/qunxia 词库`。"],
        )
