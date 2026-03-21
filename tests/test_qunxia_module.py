import pytest

from core.config import normalize_config
from modules.qunxia import QunxiaModule
from services.bili_service import BiliService
from services.lexicon_service import LexiconService
from services.moderation_service import ModerationService


class DummyStorage:
    async def get_group_admin_settings(self, group_id: str):
        assert group_id == "group-1"
        return {"enabled": True, "blocked_words": ["群规则"]}

    async def get_bili_settings(self, group_id: str):
        assert group_id == "group-1"
        return {"auto_parse_enabled": False}

    async def get_lexicon_settings(self, group_id: str):
        assert group_id == "group-1"
        return {"enabled": False}

    async def get_lexicon_entries(
        self,
        *,
        scope: str = "group",
        group_id: str | None = None,
    ):
        if scope == "global":
            return [{"keyword": "全局词", "reply": "全局回复", "match_mode": "exact"}]
        assert group_id == "group-1"
        return [{"keyword": "群词", "reply": "群回复", "match_mode": "contains"}]


def test_qunxia_help_text_exposes_root_entry() -> None:
    module = QunxiaModule(
        storage=DummyStorage(),
        moderation_service=ModerationService(),
        bili_service=BiliService(),
        lexicon_service=LexiconService(),
    )

    text = module.help_text()

    assert "群匣综合命令" in text
    assert "常用命令" in text
    assert "模块入口" in text
    assert "提示" in text
    assert "/qunxia 帮助" in text
    assert "/qunxia 状态" in text
    assert "/qunxia 群管 ..." in text
    assert "/qunxia bili ..." in text
    assert "/qunxia 词库 ..." in text


@pytest.mark.anyio
async def test_qunxia_status_aggregates_module_states() -> None:
    module = QunxiaModule(
        storage=DummyStorage(),
        moderation_service=ModerationService(),
        bili_service=BiliService(),
        lexicon_service=LexiconService(),
    )
    config = normalize_config(
        {
            "enable_group_admin": True,
            "enable_bilibili_parser": True,
            "enable_lexicon": True,
            "blocked_words": ["全局词"],
            "spam_limit_count": 3,
            "spam_limit_seconds": 9,
            "bili_auto_parse": True,
            "bili_parse_once": True,
            "lexicon_cooldown_seconds": 5,
        }
    )

    text = await module.get_status_text("group-1", config)

    assert "群匣状态总览" in text
    assert "概览" in text
    assert "- 作用范围：当前群" in text
    assert "群管" in text
    assert "- 当前生效敏感词：2 个" in text
    assert "- 限频配置：3 次 / 9 秒" in text
    assert "B 站" in text
    assert "- 自动解析：关闭" in text
    assert "- 同消息仅解析一次：开启" in text
    assert "词库" in text
    assert "- 当前群词条数：1" in text
    assert "- 全局词条数：1" in text
    assert "提示" in text
    assert "详细操作请使用 `/qunxia 群管`、`/qunxia bili`、`/qunxia 词库`。" in text
