from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class SeenStore:
    def __init__(self, path: Path, max_items: int = 10000) -> None:
        self.path = path
        self.max_items = max_items
        self._items: list[str] = []
        self._set: set[str] = set()
        self._lock = asyncio.Lock()
        self._load()

    async def contains(self, item_id: str) -> bool:
        async with self._lock:
            return item_id in self._set

    async def add(self, item_id: str) -> None:
        async with self._lock:
            if item_id in self._set:
                return
            self._items.append(item_id)
            self._set.add(item_id)
            if len(self._items) > self.max_items:
                old_items = self._items[:-self.max_items]
                self._items = self._items[-self.max_items :]
                self._set.difference_update(old_items)
            self._save()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._items = [str(item) for item in data]
                self._set = set(self._items)
        except Exception as exc:
            logger.warning("Could not load seen store %s: %s", self.path, exc)

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(".tmp")
        temp_path.write_text(
            json.dumps(self._items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temp_path.replace(self.path)

