from types import SimpleNamespace

import pytest

from core.config import normalize_config
from modules.bilibili_parser import BiliRenderResult, BilibiliParserModule


class DummyStorage:
    def __init__(self, payload=None):
        self.payload = payload or {}

    async def get_bili_settings(self, group_id: str):
        assert group_id == "group-1"
        return self.payload


class DummyService:
    def __init__(self, *, auto_parse_enabled: bool = True):
        self.auto_parse_enabled = auto_parse_enabled

    def build_settings(self, config, stored):
        del config, stored
        return SimpleNamespace(
            module_enabled=True,
            auto_parse_enabled=self.auto_parse_enabled,
            parse_once=True,
        )

    def extract_target(self, text: str) -> str | None:
        return "BV1xx411c7mD" if "BV1xx411c7mD" in text else None

    def should_parse_message(self, message_id: str, *, parse_once: bool) -> bool:
        assert message_id == "msg-1"
        assert parse_once is True
        return True

    async def fetch_content_info(self, target: str):
        assert target == "BV1xx411c7mD"
        return SimpleNamespace(
            content_type="video",
            title="测试标题",
            author="测试 UP",
            url="https://www.bilibili.com/video/BV1xx411c7mD",
            cover_url="https://i0.hdslb.com/test.jpg",
            stat_label="播放量",
            stat_value="12345",
            summary="测试简介",
        )

@pytest.mark.anyio
async def test_handle_message_returns_auto_parse_result() -> None:
    module = BilibiliParserModule(
        storage=DummyStorage(),
        service=DummyService(auto_parse_enabled=True),
    )
    config = normalize_config(
        {
            "enable_bilibili_parser": True,
            "bili_auto_parse": True,
            "bili_parse_once": True,
        }
    )

    result = await module.handle_message(
        "group-1",
        "msg-1",
        "看看这个 BV1xx411c7mD",
        config,
    )

    assert isinstance(result, BiliRenderResult)
    assert result.cover_url == "https://i0.hdslb.com/test.jpg"
    assert "Bilibili 视频信息" in result.text
    assert "详情" in result.text
    assert "- 标题：测试标题" in result.text
    assert "- 播放量：12345" in result.text


@pytest.mark.anyio
async def test_handle_message_returns_none_when_auto_parse_disabled() -> None:
    module = BilibiliParserModule(
        storage=DummyStorage(),
        service=DummyService(auto_parse_enabled=False),
    )
    config = normalize_config(
        {
            "enable_bilibili_parser": True,
            "bili_auto_parse": False,
            "bili_parse_once": True,
        }
    )

    result = await module.handle_message(
        "group-1",
        "msg-1",
        "看看这个 BV1xx411c7mD",
        config,
    )

    assert result is None


@pytest.mark.anyio
async def test_handle_message_renders_opus_result() -> None:
    class DummyOpusService(DummyService):
        def extract_target(self, text: str) -> str | None:
            return (
                "https://www.bilibili.com/opus/1177360998145720344"
                if "opus" in text
                else None
            )

        async def fetch_content_info(self, target: str):
            assert target == "https://www.bilibili.com/opus/1177360998145720344"
            return SimpleNamespace(
                content_type="opus",
                title="测试动态标题",
                author="测试作者",
                url="https://www.bilibili.com/opus/1177360998145720344",
                cover_url=None,
                stat_label="互动",
                stat_value="10 赞 / 2 转发 / 3 评论",
                summary="测试动态内容",
            )

    module = BilibiliParserModule(
        storage=DummyStorage(),
        service=DummyOpusService(auto_parse_enabled=True),
    )
    config = normalize_config(
        {
            "enable_bilibili_parser": True,
            "bili_auto_parse": True,
            "bili_parse_once": True,
        }
    )

    result = await module.handle_message(
        "group-1",
        "msg-1",
        "看看这个 https://www.bilibili.com/opus/1177360998145720344",
        config,
    )

    assert isinstance(result, BiliRenderResult)
    assert result.cover_url is None
    assert "Bilibili 动态信息" in result.text
    assert "- 动态链接：https://www.bilibili.com/opus/1177360998145720344" in result.text
    assert "- 互动：10 赞 / 2 转发 / 3 评论" in result.text
