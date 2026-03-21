import pytest

from core.config import normalize_config
from services.bili_service import BiliService


def test_bili_extracts_bvid_from_text() -> None:
    service = BiliService()

    assert service.extract_target("BV1xx411c7mD") == "BV1xx411c7mD"
    assert (
        service.extract_target("https://www.bilibili.com/video/BV1xx411c7mD?p=1")
        == "BV1xx411c7mD"
    )


def test_bili_extracts_opus_url_from_text() -> None:
    service = BiliService()

    assert (
        service.extract_target("看看这个 https://www.bilibili.com/opus/1177360998145720344")
        == "https://www.bilibili.com/opus/1177360998145720344"
    )


def test_bili_extracts_short_url_from_text() -> None:
    service = BiliService()

    assert (
        service.extract_target("看看这个 https://b23.tv/VyoUw0j")
        == "https://b23.tv/VyoUw0j"
    )


def test_bili_build_status_uses_config_defaults() -> None:
    service = BiliService()
    config = normalize_config(
        {
            "enable_bilibili_parser": True,
            "bili_auto_parse": False,
            "bili_parse_once": True,
        }
    )
    status = service.build_status(config, {})

    assert status.module_enabled is True
    assert status.auto_parse_enabled is False
    assert status.parse_once is True


def test_bili_extracts_bvid_from_redirected_text() -> None:
    service = BiliService()

    assert (
        service._extract_bvid_from_text("https://www.bilibili.com/video/BV1AB411Q7gV")
        == "BV1AB411Q7gV"
    )


@pytest.mark.anyio
async def test_bili_resolves_short_url_to_bvid(monkeypatch) -> None:
    service = BiliService()

    class DummyResponse:
        def __init__(self):
            self.url = "https://www.bilibili.com/video/BV1AB411Q7gV"
            self.text = ""

        def raise_for_status(self) -> None:
            return None

    class DummyClient:
        async def get(self, url: str, follow_redirects: bool = False):
            assert url == "https://b23.tv/VyoUw0j"
            assert follow_redirects is True
            return DummyResponse()

    async def fake_get_client():
        return DummyClient()

    monkeypatch.setattr(service, "_get_client", fake_get_client)

    bvid = await service.resolve_target_to_bvid("https://b23.tv/VyoUw0j")

    assert bvid == "BV1AB411Q7gV"


@pytest.mark.anyio
async def test_bili_resolves_short_url_to_opus(monkeypatch) -> None:
    service = BiliService()

    class DummyResponse:
        def __init__(self):
            self.url = "https://www.bilibili.com/opus/1177360998145720344"
            self.text = ""

        def raise_for_status(self) -> None:
            return None

    class DummyClient:
        async def get(self, url: str, follow_redirects: bool = False):
            assert url == "https://b23.tv/pZ39K4j"
            assert follow_redirects is True
            return DummyResponse()

    async def fake_get_client():
        return DummyClient()

    monkeypatch.setattr(service, "_get_client", fake_get_client)

    target = await service.resolve_target("https://b23.tv/pZ39K4j")

    assert target.content_type == "opus"
    assert target.value == "1177360998145720344"


@pytest.mark.anyio
async def test_bili_fetch_video_info_without_cover_returns_none(monkeypatch) -> None:
    service = BiliService()

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "code": 0,
                "data": {
                    "bvid": "BV1AB411Q7gV",
                    "title": "测试标题",
                    "desc": "测试简介",
                    "owner": {"name": "测试 UP"},
                    "stat": {"view": 42},
                },
            }

    class DummyClient:
        async def get(self, url: str, params: dict[str, str]):
            assert url == "https://api.bilibili.com/x/web-interface/view"
            assert params == {"bvid": "BV1AB411Q7gV"}
            return DummyResponse()

    async def fake_get_client():
        return DummyClient()

    async def fake_resolve_target_to_bvid(target: str) -> str:
        return target

    monkeypatch.setattr(service, "_get_client", fake_get_client)
    monkeypatch.setattr(service, "resolve_target_to_bvid", fake_resolve_target_to_bvid)

    video = await service.fetch_video_info("BV1AB411Q7gV")

    assert video.cover_url is None


@pytest.mark.anyio
async def test_bili_fetch_content_info_for_opus(monkeypatch) -> None:
    service = BiliService()
    html = """
<!doctype html>
<script>
window.__INITIAL_STATE__ = {"detail":{"basic":{"title":"测试作者的动态 - 哔哩哔哩"},"modules":[{"module_author":{"name":"测试作者"},"module_type":"MODULE_TYPE_AUTHOR"},{"module_content":{"paragraphs":[{"text":{"nodes":[{"word":{"words":"第一段"}},{"word":{"words":"第二段"}}]}}]},"module_type":"MODULE_TYPE_CONTENT"},{"module_top":{"display":{"album":{"pics":[{"url":"http://i0.hdslb.com/test.jpg"}]}}},"module_type":"MODULE_TYPE_TOP"},{"module_stat":{"like":{"count":12000},"forward":{"count":45},"comment":{"count":78}},"module_type":"MODULE_TYPE_STAT"}]}}; (function(){})();
</script>
"""

    class DummyResponse:
        def __init__(self):
            self.url = "https://www.bilibili.com/opus/1177360998145720344"
            self.text = html

        def raise_for_status(self) -> None:
            return None

    class DummyClient:
        async def get(self, url: str, follow_redirects: bool = False):
            assert url == "https://www.bilibili.com/opus/1177360998145720344"
            assert follow_redirects is True
            return DummyResponse()

    async def fake_get_client():
        return DummyClient()

    async def fake_resolve_target(target: str):
        return service._resolve_target_from_text(target)

    monkeypatch.setattr(service, "_get_client", fake_get_client)
    monkeypatch.setattr(service, "resolve_target", fake_resolve_target)

    content = await service.fetch_content_info(
        "https://www.bilibili.com/opus/1177360998145720344"
    )

    assert content.content_type == "opus"
    assert content.author == "测试作者"
    assert content.title == "第一段第二段"
    assert content.cover_url == "https://i0.hdslb.com/test.jpg"
    assert content.stat_label == "互动"
    assert content.stat_value == "1.2万 赞 / 45 转发 / 78 评论"
    assert content.summary == "第一段第二段"
