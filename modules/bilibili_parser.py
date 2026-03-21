from __future__ import annotations

from dataclasses import dataclass

try:
    from ..core.config import PluginConfig
    from ..core.storage import PluginStorage
    from ..core.utils import is_command_message, strip_command_prefix
    from .presentation import (
        render_detail,
        render_feedback,
        render_help,
        render_notice,
        render_status,
    )
    from ..services.bili_service import BiliService, BiliServiceError
except ImportError:
    from core.config import PluginConfig
    from core.storage import PluginStorage
    from core.utils import is_command_message, strip_command_prefix
    from modules.presentation import (
        render_detail,
        render_feedback,
        render_help,
        render_notice,
        render_status,
    )
    from services.bili_service import BiliService, BiliServiceError


@dataclass(slots=True)
class BiliRenderResult:
    text: str
    cover_url: str | None = None


class BilibiliParserModule:
    def __init__(self, *, storage: PluginStorage, service: BiliService):
        self._storage = storage
        self._service = service

    def help_text(self) -> str:
        return render_help(
            "Bilibili 命令",
            commands=[
                "`/qunxia bili 帮助`",
                "`/qunxia bili 状态`",
                "`/qunxia bili 自动解析 开启`",
                "`/qunxia bili 自动解析 关闭`",
            ],
            tips=["自动解析仅在群聊内生效。"],
        )

    def auto_parse_help_text(self) -> str:
        return render_help(
            "自动解析命令",
            commands=[
                "`/qunxia bili 自动解析 开启`",
                "`/qunxia bili 自动解析 关闭`",
            ],
        )

    def parse_auto_parse_command(self, message_text: str) -> bool | None:
        rest = strip_command_prefix(message_text, "自动解析")
        if rest == "开启":
            return True
        if rest == "关闭":
            return False
        return None

    async def set_auto_parse(
        self,
        group_id: str,
        config: PluginConfig,
        *,
        enabled: bool,
    ) -> str:
        del config
        stored = await self._storage.get_bili_settings(group_id)
        payload = self._service.set_auto_parse(stored, enabled=enabled)
        await self._storage.save_bili_settings(group_id, payload)
        switch_text = "开启" if enabled else "关闭"
        return render_feedback(
            "Bilibili 设置已更新",
            f"当前群 B 站自动解析已{switch_text}。",
            details=[("自动解析", switch_text)],
        )

    async def get_status_text(self, group_id: str | None, config: PluginConfig) -> str:
        stored = await self._storage.get_bili_settings(group_id) if group_id else {}
        status = self._service.build_status(config, stored)
        scope = "当前群" if group_id else "当前会话"
        return render_status(
            "Bilibili 解析状态",
            overview=[("作用范围", scope)],
            sections=[
                (
                    "开关状态",
                    [
                        ("模块总开关", "开启" if status.module_enabled else "关闭"),
                        (f"{scope}自动解析", "开启" if status.auto_parse_enabled else "关闭"),
                        ("同消息仅解析一次", "开启" if status.parse_once else "关闭"),
                    ],
                )
            ],
        )

    async def handle_message(
        self,
        group_id: str,
        message_id: str,
        text: str,
        config: PluginConfig,
    ) -> BiliRenderResult | None:
        if is_command_message(text):
            return None

        stored = await self._storage.get_bili_settings(group_id)
        settings = self._service.build_settings(config, stored)
        if not settings.module_enabled or not settings.auto_parse_enabled:
            return None

        target = self._service.extract_target(text)
        if not target:
            return None

        if not self._service.should_parse_message(message_id, parse_once=settings.parse_once):
            return None

        try:
            video = await self._service.fetch_content_info(target)
        except BiliServiceError as exc:
            return BiliRenderResult(render_notice("Bilibili 解析失败", str(exc)))

        return self._render_video_info(video)

    def _render_video_info(self, video) -> BiliRenderResult:
        header = "Bilibili 视频信息" if video.content_type == "video" else "Bilibili 动态信息"
        return BiliRenderResult(
            text=render_detail(
                header,
                fields=[
                    ("标题", video.title),
                    ("UP 主", video.author),
                    ("视频链接" if video.content_type == "video" else "动态链接", video.url),
                    (video.stat_label, video.stat_value),
                    (
                        "简介摘要" if video.content_type == "video" else "内容摘要",
                        video.summary,
                    ),
                ],
            ),
            cover_url=video.cover_url or None,
        )
