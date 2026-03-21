# Repository Guidelines

## Project Structure & Module Organization
`群匣` 是一个面向 AstrBot 的综合插件，当前聚合群管、Bilibili 解析和词库三类能力。主入口固定为 `main.py`，插件类需继承 `Star`。`main.py` 只保留注册、命令入口、事件入口与流程编排；`services/` 放可单测的纯业务逻辑，`modules/` 负责展示层与回复拼装，`core/` 放配置、权限、存储和工具函数。`metadata.yaml`、`_conf_schema.json`、`requirements.txt` 分别负责元数据、配置 Schema 和依赖。测试位于 `tests/`，示例配置放在 `examples/`，开发背景与架构说明放在 `docs/`。

## Build, Test, and Development Commands
- `pip install -r requirements.txt`：安装插件运行依赖。
- `python -m pytest`：运行全部单元测试。
- `python -m pytest tests/test_bili_service.py`：只回归单个模块。

本地联调时，将本项目作为综合插件放入 AstrBot 插件目录，并确认 `metadata.yaml` 可被宿主识别；当前目标版本见 `metadata.yaml`，要求 `astrbot_version >=4.9.2`。

## Coding Style & Naming Conventions
遵循现有 Python 风格：4 空格缩进、保留类型注解、文件名/函数名/变量名使用 `snake_case`、类名使用 `PascalCase`。新功能优先先写 `services/` 中的纯逻辑，再由 `main.py` 接入 handler；长逻辑不要堆在入口文件。网络请求仅使用异步库，如 `httpx`，不要引入 `requests`。命令与回复文本保持当前中文风格，沿用 `/群管`、`/bili`、`/词库` 等命令组。

## Testing Guidelines
测试框架为 `pytest`，异步场景使用 `@pytest.mark.anyio`。测试文件命名遵循 `test_*.py`，测试函数名应直接说明行为，例如 `test_moderation_detects_rate_limit`。修改配置归一化、权限、限频、Bilibili 解析或词库匹配逻辑时，必须补充对应回归测试，优先覆盖边界输入、兼容配置和错误处理。

## Commit & Pull Request Guidelines
当前 Git 历史仅有 `Initial commit`，项目尚未沉淀固定格式。后续建议使用简短的 Conventional Commit 风格，如 `feat: add group lexicon cooldown`、`fix: handle b23 redirect failure`。PR 说明应包含受影响模块、命令或配置项，列出已执行的测试命令；如果修改了用户可见回复或交互，补充示例输出。涉及 `metadata.yaml`、`_conf_schema.json` 或持久化结构时，应明确说明兼容性影响。

## Security & Configuration Tips
运行期数据不要写回仓库目录。小数据优先使用 AstrBot 插件级 KV，回退或大文件使用 `data/plugin_data/astrbot_plugin_qunxia/`。不要提交真实群号、用户 ID、敏感词库、密钥或本地调试产物。阅读项目规则时，优先查看 `docs/README.md`，再按场景进入 `architecture.md`、`ai-context.md` 和 `ai-dev-requirements.md`。
