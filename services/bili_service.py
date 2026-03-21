from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import httpx

try:
    from ..core.config import PluginConfig
    from ..core.utils import truncate_text
except ImportError:
    from core.config import PluginConfig
    from core.utils import truncate_text


BVID_RE = re.compile(r"(BV[0-9A-Za-z]{10})", re.IGNORECASE)
VIDEO_URL_RE = re.compile(
    r"https?://(?:www\.)?bilibili\.com/video/(BV[0-9A-Za-z]{10})(?:[/?#].*)?",
    re.IGNORECASE,
)
OPUS_URL_RE = re.compile(
    r"https?://(?:www\.)?bilibili\.com/opus/(\d+)(?:[/?#].*)?",
    re.IGNORECASE,
)
DYNAMIC_URL_RE = re.compile(
    r"https?://t\.bilibili\.com/(\d+)(?:[/?#].*)?",
    re.IGNORECASE,
)
SHORT_URL_RE = re.compile(
    r"https?://(?:b23\.tv|bili2233\.cn)/[0-9A-Za-z]+(?:[/?#].*)?",
    re.IGNORECASE,
)
INITIAL_STATE_RE = re.compile(
    r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*;\s*\(function",
    re.DOTALL,
)


class BiliServiceError(Exception):
    """Bilibili 解析异常。"""


@dataclass(frozen=True, slots=True)
class BiliTarget:
    content_type: str
    value: str
    url: str


@dataclass(frozen=True, slots=True)
class BiliContentInfo:
    content_type: str
    title: str
    author: str
    url: str
    cover_url: str | None
    stat_label: str
    stat_value: str
    summary: str


@dataclass(frozen=True, slots=True)
class BiliSettings:
    module_enabled: bool
    auto_parse_enabled: bool
    parse_once: bool


@dataclass(frozen=True, slots=True)
class BiliStatus:
    module_enabled: bool
    auto_parse_enabled: bool
    parse_once: bool


class BiliService:
    def __init__(self):
        self._client: httpx.AsyncClient | None = None
        self._seen_messages: dict[str, float] = {}

    def build_settings(
        self,
        config: PluginConfig,
        stored_settings: Mapping[str, object] | None,
    ) -> BiliSettings:
        stored = dict(stored_settings or {})
        return BiliSettings(
            module_enabled=config.enable_bilibili_parser,
            auto_parse_enabled=bool(stored.get("auto_parse_enabled", config.bili_auto_parse)),
            parse_once=config.bili_parse_once,
        )

    def build_status(
        self,
        config: PluginConfig,
        stored_settings: Mapping[str, object] | None,
    ) -> BiliStatus:
        settings = self.build_settings(config, stored_settings)
        return BiliStatus(
            module_enabled=settings.module_enabled,
            auto_parse_enabled=settings.auto_parse_enabled,
            parse_once=settings.parse_once,
        )

    def set_auto_parse(
        self,
        stored_settings: Mapping[str, object] | None,
        *,
        enabled: bool,
    ) -> dict[str, object]:
        payload = dict(stored_settings or {})
        payload["auto_parse_enabled"] = enabled
        return payload

    def extract_target(self, text: str) -> str:
        url_match = VIDEO_URL_RE.search(text)
        if url_match:
            return url_match.group(1)

        opus_match = OPUS_URL_RE.search(text)
        if opus_match:
            return opus_match.group(0)

        dynamic_match = DYNAMIC_URL_RE.search(text)
        if dynamic_match:
            return dynamic_match.group(0)

        short_match = SHORT_URL_RE.search(text)
        if short_match:
            return short_match.group(0)

        bvid_match = BVID_RE.search(text)
        if bvid_match:
            return self._normalize_bvid(bvid_match.group(1))

        return ""

    def should_parse_message(self, message_id: str, *, parse_once: bool) -> bool:
        if not parse_once or not message_id:
            return True

        current_time = time.time()
        self._prune_seen_messages(current_time)
        if message_id in self._seen_messages:
            return False
        self._seen_messages[message_id] = current_time
        return True

    async def fetch_content_info(self, target: str) -> BiliContentInfo:
        try:
            resolved = await self.resolve_target(target)
        except BiliServiceError:
            raise
        except Exception as exc:
            raise BiliServiceError("未识别到有效的 B 站视频、动态链接或短链。") from exc

        if resolved.content_type == "video":
            return await self._fetch_video_info(resolved)
        if resolved.content_type == "opus":
            return await self._fetch_opus_info(resolved)
        raise BiliServiceError("暂不支持解析该 B 站内容类型。")

    async def fetch_video_info(self, target: str) -> BiliContentInfo:
        return await self.fetch_content_info(target)

    async def _fetch_video_info(self, target: BiliTarget) -> BiliContentInfo:
        bvid = target.value

        client = await self._get_client()
        try:
            response = await client.get(
                "https://api.bilibili.com/x/web-interface/view",
                params={"bvid": bvid},
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise BiliServiceError("请求超时，请稍后重试。") from exc
        except httpx.HTTPError as exc:
            raise BiliServiceError("请求 B 站接口失败，请稍后再试。") from exc

        payload = response.json()
        if payload.get("code") != 0:
            raise BiliServiceError(payload.get("message") or "接口返回异常。")

        data = payload.get("data") or {}
        owner = data.get("owner") or {}
        stat = data.get("stat") or {}
        resolved_bvid = str(data.get("bvid") or bvid).strip()
        if not resolved_bvid:
            raise BiliServiceError("接口返回数据不完整，缺少 BV 号。")

        title = str(data.get("title") or "").strip()
        author = str(owner.get("name") or "未知 UP").strip()
        cover_url = str(data.get("pic") or "").strip()
        description = str(data.get("desc") or "").strip()
        play_count = self._to_int(stat.get("view"))
        if not title:
            raise BiliServiceError("接口返回数据不完整，缺少标题。")

        return BiliContentInfo(
            content_type="video",
            title=title,
            author=author or "未知 UP",
            url=f"https://www.bilibili.com/video/{resolved_bvid}",
            cover_url=cover_url or None,
            stat_label="播放量",
            stat_value=self.format_count(play_count),
            summary=truncate_text(description or "暂无简介。", 120),
        )

    async def resolve_target(self, target: str) -> BiliTarget:
        normalized = target.strip()
        if not normalized:
            raise BiliServiceError("未提供可解析的内容。")

        direct_target = self._resolve_target_from_text(normalized)
        if direct_target is not None:
            return direct_target

        short_match = SHORT_URL_RE.search(normalized)
        if short_match:
            return await self._resolve_short_url(short_match.group(0))

        extracted = self.extract_target(normalized)
        if extracted and SHORT_URL_RE.fullmatch(extracted):
            return await self._resolve_short_url(extracted)

        extracted_target = self._resolve_target_from_text(extracted)
        if extracted_target is not None:
            return extracted_target

        raise BiliServiceError("未识别到有效的 B 站视频、动态链接或短链。")

    async def resolve_target_to_bvid(self, target: str) -> str:
        resolved = await self.resolve_target(target)
        if resolved.content_type != "video":
            raise BiliServiceError("当前链接解析结果不是视频，无法提取 BV 号。")
        return resolved.value

    def format_count(self, value: int) -> str:
        if value < 10000:
            return str(value)
        if value < 100000000:
            return f"{value / 10000:.1f}万"
        return f"{value / 100000000:.2f}亿"

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _resolve_short_url(self, short_url: str) -> BiliTarget:
        client = await self._get_client()
        try:
            response = await client.get(short_url, follow_redirects=True)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise BiliServiceError("短链跳转超时，请稍后重试。") from exc
        except httpx.HTTPError as exc:
            raise BiliServiceError("短链跳转失败，请稍后再试。") from exc

        final_url = str(response.url)
        resolved = self._resolve_target_from_text(final_url)
        if resolved is not None:
            return resolved

        resolved = self._resolve_target_from_text(response.text)
        if resolved is not None:
            return resolved

        raise BiliServiceError("短链跳转后未识别到支持的 B 站内容。")

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(8.0, connect=5.0),
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/131.0.0.0 Safari/537.36"
                    )
                },
            )
        return self._client

    def _prune_seen_messages(self, current_time: float) -> None:
        cutoff = current_time - 600
        expired_keys = [
            message_id
            for message_id, created_at in self._seen_messages.items()
            if created_at < cutoff
        ]
        for message_id in expired_keys:
            self._seen_messages.pop(message_id, None)

    def _to_int(self, value: Any) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    async def _fetch_opus_info(self, target: BiliTarget) -> BiliContentInfo:
        client = await self._get_client()
        try:
            response = await client.get(target.url, follow_redirects=True)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise BiliServiceError("请求动态页面超时，请稍后重试。") from exc
        except httpx.HTTPError as exc:
            raise BiliServiceError("请求动态页面失败，请稍后再试。") from exc

        detail = self._extract_opus_detail(response.text)
        modules = detail.get("modules") or []
        author = self._extract_opus_author(modules) or "未知 UP"
        summary = self._extract_opus_summary(modules)
        title = self._extract_opus_title(detail, author, summary)
        cover_url = self._extract_opus_cover_url(modules)
        stat_value = self._extract_opus_stat_text(modules)

        return BiliContentInfo(
            content_type="opus",
            title=title,
            author=author,
            url=str(response.url),
            cover_url=cover_url,
            stat_label="互动",
            stat_value=stat_value,
            summary=truncate_text(summary or "暂无正文。", 120),
        )

    def _resolve_target_from_text(self, text: str) -> BiliTarget | None:
        if not text:
            return None

        url_match = VIDEO_URL_RE.search(text)
        if url_match:
            bvid = self._normalize_bvid(url_match.group(1))
            return BiliTarget(
                content_type="video",
                value=bvid,
                url=f"https://www.bilibili.com/video/{bvid}",
            )

        opus_match = OPUS_URL_RE.search(text)
        if opus_match:
            opus_id = opus_match.group(1).strip()
            return BiliTarget(
                content_type="opus",
                value=opus_id,
                url=f"https://www.bilibili.com/opus/{opus_id}",
            )

        dynamic_match = DYNAMIC_URL_RE.search(text)
        if dynamic_match:
            dynamic_id = dynamic_match.group(1).strip()
            return BiliTarget(
                content_type="opus",
                value=dynamic_id,
                url=f"https://t.bilibili.com/{dynamic_id}",
            )

        bvid_match = BVID_RE.search(text)
        if bvid_match:
            bvid = self._normalize_bvid(bvid_match.group(1))
            return BiliTarget(
                content_type="video",
                value=bvid,
                url=f"https://www.bilibili.com/video/{bvid}",
            )

        return None

    def _extract_opus_detail(self, html: str) -> dict[str, Any]:
        match = INITIAL_STATE_RE.search(html)
        if not match:
            raise BiliServiceError("动态页面数据解析失败。")

        try:
            payload = json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            raise BiliServiceError("动态页面数据格式异常。") from exc

        detail = payload.get("detail")
        if not isinstance(detail, dict):
            raise BiliServiceError("动态页面缺少详情数据。")
        return detail

    def _extract_opus_author(self, modules: list[dict[str, Any]]) -> str:
        for module in modules:
            author = module.get("module_author")
            if isinstance(author, dict):
                name = str(author.get("name") or "").strip()
                if name:
                    return name
        return ""

    def _extract_opus_summary(self, modules: list[dict[str, Any]]) -> str:
        fragments: list[str] = []
        for module in modules:
            content = module.get("module_content")
            if not isinstance(content, dict):
                continue
            for paragraph in content.get("paragraphs") or []:
                text = paragraph.get("text") or {}
                for node in text.get("nodes") or []:
                    word = node.get("word")
                    if isinstance(word, dict):
                        value = str(word.get("words") or "").strip()
                        if value:
                            fragments.append(value)
        return "".join(fragments).strip()

    def _extract_opus_title(
        self,
        detail: dict[str, Any],
        author: str,
        summary: str,
    ) -> str:
        basic = detail.get("basic")
        if isinstance(basic, dict):
            raw_title = str(basic.get("title") or "").strip()
            cleaned_title = raw_title.removesuffix(" - 哔哩哔哩").strip()
            if cleaned_title and cleaned_title != "动态":
                if author and cleaned_title == f"{author}的动态":
                    return truncate_text(summary, 40) or cleaned_title
                return cleaned_title
        return truncate_text(summary, 40) or f"{author}的动态"

    def _extract_opus_cover_url(self, modules: list[dict[str, Any]]) -> str | None:
        for module in modules:
            top = module.get("module_top")
            if not isinstance(top, dict):
                continue
            display = top.get("display") or {}
            album = display.get("album") or {}
            for pic in album.get("pics") or []:
                url = str(pic.get("url") or "").strip()
                if url:
                    return self._normalize_asset_url(url)
        return None

    def _extract_opus_stat_text(self, modules: list[dict[str, Any]]) -> str:
        for module in modules:
            stat = module.get("module_stat")
            if not isinstance(stat, dict):
                continue
            like_count = self._to_int((stat.get("like") or {}).get("count"))
            forward_count = self._to_int((stat.get("forward") or {}).get("count"))
            comment_count = self._to_int((stat.get("comment") or {}).get("count"))
            return (
                f"{self.format_count(like_count)} 赞 / "
                f"{self.format_count(forward_count)} 转发 / "
                f"{self.format_count(comment_count)} 评论"
            )
        return "暂无互动数据"

    def _extract_bvid_from_text(self, text: str) -> str:
        match = BVID_RE.search(text)
        if not match:
            return ""
        return self._normalize_bvid(match.group(1))

    def _normalize_asset_url(self, url: str) -> str:
        cleaned = url.strip()
        if cleaned.startswith("//"):
            return f"https:{cleaned}"
        if cleaned.startswith("http://"):
            return f"https://{cleaned[7:]}"
        return cleaned

    def _normalize_bvid(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            return cleaned
        return f"BV{cleaned[2:]}"
