from __future__ import annotations

import asyncio
import json
import logging
from copy import deepcopy
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger(__name__)


def get_plugin_data_dir(plugin_name: str = "astrbot_plugin_qunxia") -> Path:
    try:
        from astrbot.core.utils.astrbot_path import get_astrbot_data_path

        data_root = Path(get_astrbot_data_path())
    except Exception:
        data_root = Path("data")

    path = data_root / "plugin_data" / plugin_name
    path.mkdir(parents=True, exist_ok=True)
    return path


class PluginStorage:
    def __init__(self, owner: Any, *, plugin_name: str):
        self._owner = owner
        self._plugin_name = plugin_name
        self._fallback_path = get_plugin_data_dir(plugin_name) / "kv_fallback.json"
        self._lock = asyncio.Lock()

    async def get_group_admin_settings(self, group_id: str) -> dict[str, Any]:
        return await self._get_json(self._key("group_admin", "settings", group_id), {})

    async def save_group_admin_settings(self, group_id: str, payload: dict[str, Any]) -> None:
        await self._set_json(self._key("group_admin", "settings", group_id), payload)

    async def get_bili_settings(self, group_id: str) -> dict[str, Any]:
        return await self._get_json(self._key("bili", "settings", group_id), {})

    async def save_bili_settings(self, group_id: str, payload: dict[str, Any]) -> None:
        await self._set_json(self._key("bili", "settings", group_id), payload)

    async def get_lexicon_settings(self, group_id: str) -> dict[str, Any]:
        return await self._get_json(self._key("lexicon", "settings", group_id), {})

    async def save_lexicon_settings(self, group_id: str, payload: dict[str, Any]) -> None:
        await self._set_json(self._key("lexicon", "settings", group_id), payload)

    async def get_lexicon_entries(
        self,
        *,
        scope: str = "group",
        group_id: str | None = None,
    ) -> list[dict[str, Any]]:
        key = self._key("lexicon", "entries", scope, group_id or "global")
        return await self._get_json(key, [])

    async def save_lexicon_entries(
        self,
        *,
        scope: str = "group",
        group_id: str | None = None,
        payload: list[dict[str, Any]],
    ) -> None:
        key = self._key("lexicon", "entries", scope, group_id or "global")
        await self._set_json(key, payload)

    def get_cache_path(self, filename: str) -> Path:
        return get_plugin_data_dir(self._plugin_name) / filename

    async def _get_json(self, key: str, default: Any) -> Any:
        getter = getattr(self._owner, "get_kv_data", None)
        if callable(getter):
            try:
                try:
                    value = await getter(key)
                except TypeError:
                    value = await getter(key, deepcopy(default))
                return deepcopy(default) if value is None else deepcopy(value)
            except Exception as exc:
                LOGGER.warning("KV 读取失败，已回退到文件存储: %s", exc)

        async with self._lock:
            data = self._read_fallback_file()
            return deepcopy(data.get(key, default))

    async def _set_json(self, key: str, value: Any) -> None:
        setter = getattr(self._owner, "put_kv_data", None)
        if callable(setter):
            try:
                await setter(key, deepcopy(value))
                return
            except Exception as exc:
                LOGGER.warning("KV 写入失败，已回退到文件存储: %s", exc)

        async with self._lock:
            data = self._read_fallback_file()
            data[key] = deepcopy(value)
            self._fallback_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def _key(self, *parts: str) -> str:
        return ":".join(part for part in parts if part)

    def _read_fallback_file(self) -> dict[str, Any]:
        if not self._fallback_path.exists():
            return {}

        try:
            return json.loads(self._fallback_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            LOGGER.warning("检测到损坏的 fallback KV 文件，将自动重建。")
            return {}
