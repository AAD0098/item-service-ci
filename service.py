"""Minimal item service used by the integration test suite."""

from __future__ import annotations

from typing import Any


class ItemService:
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def health(self) -> dict[str, str]:
        return {"status": "ok"}

    def create_item(self, item_id: str, name: str) -> dict[str, Any]:
        clean_id = item_id.strip()
        clean_name = name.strip()
        if not clean_id or not clean_name:
            raise ValueError("item_id and name must be non-empty")
        if clean_id in self._items:
            raise KeyError(f"item already exists: {clean_id}")
        record = {"id": clean_id, "name": clean_name}
        self._items[clean_id] = record
        return dict(record)

    def get_item(self, item_id: str) -> dict[str, Any]:
        if item_id not in self._items:
            raise KeyError(f"item not found: {item_id}")
        return dict(self._items[item_id])
