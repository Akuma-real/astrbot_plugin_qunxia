from __future__ import annotations

try:
    from ..core.config import PluginConfig
    from ..core.storage import PluginStorage
    from ..core.utils import strip_command_prefix
    from .presentation import (
        render_detail,
        render_feedback,
        render_help,
        render_list,
        render_notice,
        render_status,
    )
    from ..services.lexicon_service import LexiconService
except ImportError:
    from core.config import PluginConfig
    from core.storage import PluginStorage
    from core.utils import strip_command_prefix
    from modules.presentation import (
        render_detail,
        render_feedback,
        render_help,
        render_list,
        render_notice,
        render_status,
    )
    from services.lexicon_service import LexiconService


class LexiconModule:
    def __init__(self, *, storage: PluginStorage, service: LexiconService):
        self._storage = storage
        self._service = service

    def help_text(self) -> str:
        return render_help(
            "词库命令",
            commands=[
                "`/qunxia 词库 帮助`",
                "`/qunxia 词库 添加 <关键词> => <回复内容>`",
                "`/qunxia 词库 删除 <关键词>`",
                "`/qunxia 词库 查看 <关键词>`",
                "`/qunxia 词库 列表`",
                "`/qunxia 词库 开启`",
                "`/qunxia 词库 关闭`",
                "`/qunxia 词库 状态`",
            ],
            tips=["随机回复、正则匹配、导入导出、多回复轮询将在后续版本扩展。"],
        )

    def add_help_text(self) -> str:
        return render_notice(
            "词库添加命令",
            "请使用 `/qunxia 词库 添加 <关键词> => <回复内容>`。",
        )

    def delete_help_text(self) -> str:
        return render_notice(
            "词库删除命令",
            "请使用 `/qunxia 词库 删除 <关键词>`。",
        )

    def view_help_text(self) -> str:
        return render_notice(
            "词库查看命令",
            "请使用 `/qunxia 词库 查看 <关键词>`。",
        )

    def parse_add_command(self, message_text: str) -> tuple[str, str] | None:
        rest = strip_command_prefix(message_text, "添加")
        if "=>" not in rest:
            return None

        keyword, reply = rest.split("=>", 1)
        keyword = keyword.strip()
        reply = reply.strip()
        if not keyword or not reply:
            return None
        return keyword, reply

    def parse_simple_keyword_command(self, message_text: str, *, command_name: str) -> str:
        return strip_command_prefix(message_text, command_name)

    async def set_enabled(
        self,
        group_id: str,
        config: PluginConfig,
        *,
        enabled: bool,
    ) -> str:
        del config
        stored = await self._storage.get_lexicon_settings(group_id)
        payload = self._service.set_group_enabled(stored, enabled)
        await self._storage.save_lexicon_settings(group_id, payload)
        switch_text = "开启" if enabled else "关闭"
        return render_feedback(
            "词库设置已更新",
            f"当前群词库已{switch_text}。",
            details=[("当前群开关", switch_text)],
        )

    async def get_status_text(self, group_id: str, config: PluginConfig) -> str:
        stored = await self._storage.get_lexicon_settings(group_id)
        group_entries = await self._storage.get_lexicon_entries(group_id=group_id)
        global_entries = await self._storage.get_lexicon_entries(scope="global")
        status = self._service.build_status(
            config,
            stored,
            group_entries=group_entries,
            global_entries=global_entries,
        )
        mode_label = "精确匹配" if status.default_match_mode == "exact" else "包含匹配"
        return render_status(
            "词库状态",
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
                    "词库配置",
                    [
                        ("默认匹配方式", mode_label),
                        ("词库冷却", f"{status.cooldown_seconds} 秒"),
                        ("当前群词条数", str(status.group_entry_count)),
                        ("全局词条数", str(status.global_entry_count)),
                    ],
                ),
            ],
        )

    async def add_entry(
        self,
        group_id: str,
        config: PluginConfig,
        keyword: str,
        reply: str,
    ) -> str:
        raw_entries = await self._storage.get_lexicon_entries(group_id=group_id)
        payload, created = self._service.upsert_entry(
            raw_entries,
            keyword=keyword,
            reply=reply,
            match_mode=config.lexicon_match_mode,
        )
        await self._storage.save_lexicon_entries(group_id=group_id, payload=payload)
        if created:
            return render_feedback(
                "词条已更新",
                "已添加当前群词条。",
                details=[("关键词", f"`{keyword}`"), ("回复内容", reply)],
            )
        return render_feedback(
            "词条已更新",
            "已更新当前群词条。",
            details=[("关键词", f"`{keyword}`"), ("回复内容", reply)],
        )

    async def remove_entry(self, group_id: str, keyword: str) -> str:
        raw_entries = await self._storage.get_lexicon_entries(group_id=group_id)
        payload, removed = self._service.delete_entry(raw_entries, keyword)
        await self._storage.save_lexicon_entries(group_id=group_id, payload=payload)
        if removed:
            return render_feedback(
                "词条已更新",
                "已删除当前群词条。",
                details=[("关键词", f"`{keyword}`")],
            )
        return render_notice(
            "未找到词条",
            "当前群中不存在该词条。",
            details=[("关键词", f"`{keyword}`")],
        )

    async def view_entry(self, group_id: str, config: PluginConfig, keyword: str) -> str:
        del config
        raw_entries = await self._storage.get_lexicon_entries(group_id=group_id)
        entry = self._service.get_entry(raw_entries, keyword)
        if not entry:
            return render_notice(
                "未找到词条",
                "没有找到对应的词条。",
                details=[("关键词", f"`{keyword}`")],
            )

        mode_label = "精确匹配" if entry.match_mode == "exact" else "包含匹配"
        return render_detail(
            "词条详情",
            fields=[
                ("关键词", entry.keyword),
                ("匹配方式", mode_label),
                ("回复内容", entry.reply),
            ],
        )

    async def list_entries(self, group_id: str, config: PluginConfig) -> str:
        del config
        raw_entries = await self._storage.get_lexicon_entries(group_id=group_id)
        entries = self._service.normalize_entries(raw_entries)
        items: list[str] = []
        for index, entry in enumerate(entries, start=1):
            mode_label = "精确匹配" if entry.match_mode == "exact" else "包含匹配"
            items.append(
                "\n".join(
                    [
                        f"{index}. `{entry.keyword}`",
                        f"匹配方式：{mode_label}",
                        f"回复内容：{entry.reply}",
                    ]
                )
            )
        return render_list(
            "当前群词条列表",
            items=items,
            empty_text="当前群词库为空。",
        )

    async def handle_message(
        self,
        group_id: str,
        sender_id: str,
        text: str,
        config: PluginConfig,
    ) -> str | None:
        stored = await self._storage.get_lexicon_settings(group_id)
        group_entries = await self._storage.get_lexicon_entries(group_id=group_id)
        global_entries = await self._storage.get_lexicon_entries(scope="global")
        settings = self._service.build_settings(config, stored)
        match = self._service.match_message(
            group_id=group_id,
            sender_id=sender_id,
            text=text,
            settings=settings,
            group_entries=group_entries,
            global_entries=global_entries,
        )
        if not match:
            return None
        return match.reply
