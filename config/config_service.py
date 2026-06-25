from __future__ import annotations

import logging
from datetime import datetime

from adapters.db.order_id import TZ

from .holder import ConfigHolder, ConfigSnapshot
from .sheet_config import ConfigValidationError, build_snapshot_from_sheet

log = logging.getLogger(__name__)


class ConfigService:
    """擁有 ConfigHolder，從試算表重載設定：驗證通過才原子替換，否則沿用上一版好設定。"""

    def __init__(self, holder: ConfigHolder, seed: ConfigSnapshot, sheets=None):
        self.holder = holder
        self.seed = seed
        self.sheets = sheets
        self.last_status = "尚未重載"

    def reload(self) -> tuple[bool, str]:
        """讀試算表 → 驗證 → 成功則替換 holder。回傳 (是否更新, 狀態訊息)。"""
        if self.sheets is None:
            return False, "Sheets 未啟用，沿用種子設定"
        now = datetime.now(TZ).strftime("%m-%d %H:%M")
        try:
            products = self.sheets.read_products_rows()
            settings_kv = self.sheets.read_settings_kv()
        except Exception as e:  # noqa: BLE001 — 分頁缺/讀取失敗：沿用現值
            self.last_status = f"⚠️{now} 設定分頁讀取失敗，沿用現值（{type(e).__name__}）"
            log.warning(self.last_status)
            return False, self.last_status

        try:
            snap = build_snapshot_from_sheet(products, settings_kv, self.seed)
        except ConfigValidationError as e:
            self.last_status = f"⚠️{now} 設定非法，沿用上一版好設定：{e}"
            log.warning(self.last_status)
            return False, self.last_status

        self.holder.set(snap)  # 原子替換
        self.last_status = f"✓{now} 設定已套用"
        log.info(self.last_status)
        return True, self.last_status
