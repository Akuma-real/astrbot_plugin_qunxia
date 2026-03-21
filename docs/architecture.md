# 架构设计

## 总览

| 层级 | 目录 | 责任 |
|---|---|---|
| 接入层 | `main.py` | 接收 AstrBot 事件，读取配置，调用服务，输出结果 |
| 展示层 | `modules/` | 把状态对象渲染为用户可读文本 |
| 业务层 | `services/` | 构建插件状态、承载后续真实业务规则 |
| 基础层 | `core/` | 配置归一、路径规则、权限占位、公共工具 |

## 当前数据流

| 步骤 | 输入 | 输出 |
|---|---|---|
| 1 | AstrBot 注入 `config` 到 `main.py` | 原始配置对象 |
| 2 | `core.config.normalize_config()` | `PluginConfig` |
| 3 | `services/*_service.py` 构建状态或业务结果 | 状态对象 / 业务结果 |
| 4 | `modules/presentation.py` 统一渲染 | 回复文本 |
| 5 | `event.plain_result(...)` | AstrBot 发送消息 |

## 关键对象

| 对象 | 所在位置 | 说明 |
|---|---|---|
| `PluginConfig` | `core/config.py` | 统一承接 AstrBot 配置并补默认值 |
| `ModerationStatus` / `BiliStatus` / `LexiconStatus` | `services/` | 面向展示层的只读状态对象 |
| `render_help` / `render_status` / `render_list` | `modules/presentation.py` | 将状态对象和提示信息转换为稳定文本输出 |

## 存储约定

| 类型 | 位置 |
|---|---|
| 插件运行配置实体 | `data/config/<plugin_name>_config.json` |
| 插件大文件 / 自有数据 | `data/plugin_data/<plugin_name>/` |
| 仓库内文档与示例 | 保留在当前插件仓库内 |

## 后续扩展方式

| 扩展项 | 推荐做法 |
|---|---|
| 新命令 | 先在 `services/` 定义纯逻辑，再由 `main.py` 接入 |
| 新状态展示 | 先新增状态对象字段，再扩充 `render_status()` |
| 持久化能力 | 在 `core/storage.py` 中统一维护路径与读写入口 |
| 权限控制 | 在 `core/permission.py` 中逐步从占位函数升级为真实规则 |
