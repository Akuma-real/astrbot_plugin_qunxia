# astrbot_plugin_qunxia

`群匣` 是一个面向 AstrBot 的综合插件，当前首版包含 3 个模块：

| 模块 | 当前能力 |
|---|---|
| 群管 | 群开关、敏感词、刷屏检测、限频、状态查询 |
| Bilibili 解析 | 群级自动解析、自动识别视频链接、`opus` 动态链接与 `b23.tv` 短链 |
| 词库 | 添加、删除、查看、列表、群级开关、关键词自动回复 |

## 项目结构

```text
astrbot_plugin_qunxia/
├─ main.py
├─ metadata.yaml
├─ _conf_schema.json
├─ requirements.txt
├─ README.md
├─ modules/
│  ├─ __init__.py
│  ├─ group_admin.py
│  ├─ bilibili_parser.py
│  ├─ lexicon.py
│  └─ qunxia.py
├─ services/
│  ├─ __init__.py
│  ├─ moderation_service.py
│  ├─ bili_service.py
│  └─ lexicon_service.py
├─ core/
│  ├─ __init__.py
│  ├─ config.py
│  ├─ storage.py
│  ├─ permissions.py
│  └─ utils.py
└─ docs/
   ├─ ai-dev-requirements.md
   └─ prompts/
      └─ scaffold.md
```

## 已实现命令

| 命令组 | 命令 |
|---|---|
| `/qunxia` | `帮助` `状态` |
| `/qunxia 群管` | `帮助` `开启` `关闭` `状态` `敏感词 添加` `敏感词 删除` `敏感词 列表` `限频 设置` |
| `/qunxia bili` | `帮助` `自动解析 开启` `自动解析 关闭` `状态` |
| `/qunxia 词库` | `帮助` `添加` `删除` `查看` `列表` `开启` `关闭` `状态` |

## 配置说明

| 配置项 | 说明 |
|---|---|
| `enable_group_admin` | 群管模块总开关 |
| `enable_bilibili_parser` | Bilibili 解析模块总开关 |
| `enable_lexicon` | 词库模块总开关 |
| `admin_users` | 额外拥有管理权限的用户 ID 列表 |
| `admin_groups` | 允许启用自动能力的群 ID 列表，留空表示所有群 |
| `blocked_words` | 全局敏感词列表 |
| `spam_limit_count` | 刷屏检测与默认限频阈值中的次数 |
| `spam_limit_seconds` | 刷屏检测与默认限频阈值中的时间窗口 |
| `bili_auto_parse` | B 站自动解析默认开关 |
| `bili_parse_once` | 是否避免同一条消息重复解析 |
| `lexicon_match_mode` | 词库默认匹配方式，支持 `exact` / `contains` |
| `lexicon_cooldown_seconds` | 词库触发冷却秒数 |

## 存储约定

| 类型 | 位置 |
|---|---|
| 小型持久化数据 | 优先使用 AstrBot 插件级 KV 存储 |
| KV 不可用时的兼容回退 | `data/plugin_data/astrbot_plugin_qunxia/kv_fallback.json` |
| 后续缓存/导入导出文件 | `data/plugin_data/astrbot_plugin_qunxia/` |

## 使用说明

1. 将仓库放到 AstrBot 插件目录。
2. 安装依赖：`pip install -r requirements.txt`
3. 在 AstrBot WebUI 中确认插件被识别，并调整 `_conf_schema.json` 对应配置。
4. 在群内测试：

```text
/qunxia
/qunxia 状态
/qunxia 群管 敏感词 添加 测试词
/qunxia 词库 添加 你好 => 你好呀
/qunxia bili 自动解析 开启
```

## 行为说明

| 模块 | 说明 |
|---|---|
| 群管 | 命中敏感词、刷屏或限频时会回复提示并调用 `event.stop_event()` 停止后续传播 |
| Bilibili 自动解析 | 只在群聊中生效，且受群级开关与 `admin_groups` 影响 |
| 词库 | 当前首版命令只管理群词库，但代码结构已预留全局词库分层 |

## 平台限制

| 项目 | 说明 |
|---|---|
| 群管理员识别 | 当前优先读取事件中的角色字段，并支持 `admin_users` 白名单兜底；不同平台的管理员字段可能存在差异 |
| Bilibili 链接支持 | 当前支持 BV 号、标准视频链接、`opus` / 动态链接，以及可跳转到这些内容的 `b23.tv` 短链；av 号、番剧、直播、专栏暂未实现 |
| 高阶群管动作 | 禁言、撤回、踢人等能力依赖具体平台 API，当前版本仅保留 TODO 位置 |

## 开发验证

```bash
python -m pytest
```
