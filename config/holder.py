from __future__ import annotations

from dataclasses import dataclass, field

from domain.product import Catalog


@dataclass(frozen=True)
class ConfigSnapshot:
    """不可變的設定快照：catalog（含運費）+ 文案。整個快照一次組好，不逐欄更新。"""

    catalog: Catalog
    copy: dict = field(default_factory=dict)


class ConfigHolder:
    """持有單一 ConfigSnapshot，以單次 attribute rebind 原子替換。

    讀方一次 `get()` 取得整個 snapshot 後不得逐欄 re-read；
    替換 `set()` 是單一指派（CPython 原子），故讀方永遠拿到完整一致的舊版或新版、不半套。
    """

    def __init__(self, snapshot: ConfigSnapshot):
        self._current = snapshot

    def get(self) -> ConfigSnapshot:
        return self._current

    def set(self, snapshot: ConfigSnapshot) -> None:
        self._current = snapshot  # 單次指派，原子

    # 便捷存取（仍是對「當下整個 snapshot」的單次取用）
    @property
    def catalog(self) -> Catalog:
        return self._current.catalog
