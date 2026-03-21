from modules.bilibili_parser import BilibiliParserModule
from modules.group_admin import GroupAdminModule
from modules.lexicon import LexiconModule


class DummyStorage:
    pass


def test_group_admin_help_and_relative_parsing() -> None:
    module = GroupAdminModule(storage=DummyStorage(), service=None)

    help_text = module.help_text()

    assert "群管命令" in help_text
    assert "常用命令" in help_text
    assert "敏感词" in help_text
    assert "/qunxia 群管 开启" in help_text
    assert module.parse_sensitive_word_command("敏感词 添加 测试词") == ("add", "测试词")
    assert module.parse_sensitive_word_command("敏感词 列表") == ("list", "")
    assert module.parse_rate_limit_command("限频 设置 5 10") == (5, 10)


def test_bili_help_and_relative_parsing() -> None:
    module = BilibiliParserModule(storage=DummyStorage(), service=None)

    help_text = module.help_text()

    assert "Bilibili 命令" in help_text
    assert "常用命令" in help_text
    assert "/qunxia bili 状态" in help_text
    assert module.parse_auto_parse_command("自动解析 开启") is True
    assert module.parse_auto_parse_command("自动解析 关闭") is False


def test_lexicon_help_and_relative_parsing() -> None:
    module = LexiconModule(storage=DummyStorage(), service=None)

    help_text = module.help_text()

    assert "词库命令" in help_text
    assert "常用命令" in help_text
    assert "提示" in help_text
    assert "/qunxia 词库 添加 <关键词> => <回复内容>" in help_text
    assert module.parse_add_command("添加 你好 => 你好呀") == ("你好", "你好呀")
    assert module.parse_simple_keyword_command("删除 你好", command_name="删除") == "你好"
    assert module.parse_simple_keyword_command("查看 你好", command_name="查看") == "你好"
