from __future__ import annotations

import logging

from config.holder import ConfigHolder, ConfigSnapshot
from domain.order import Order
from domain.pricing import build_item, quote_order
from domain.product import Catalog
from domain.status import OrderStatus

log = logging.getLogger(__name__)


def _as_holder(catalog_or_holder) -> ConfigHolder:
    """接受 Catalog 或 ConfigHolder；前者包成靜態 holder（向後相容測試/單機）。"""
    if isinstance(catalog_or_holder, ConfigHolder):
        return catalog_or_holder
    return ConfigHolder(ConfigSnapshot(catalog=catalog_or_holder))


class CancelNotAllowed(Exception):
    pass


class OrderService:
    """訂單成立、查詢、取消。業務邏輯層，依注入的 repo 與 catalog。"""

    def __init__(self, repo, catalog, sheets_sync=None):
        self.repo = repo
        self._holder = _as_holder(catalog)
        self.sheets = sheets_sync

    @property
    def catalog(self) -> Catalog:
        return self._holder.catalog  # 每次取當下快照 → 熱重載即時生效

    class ItemUnavailable(Exception):
        def __init__(self, display: str):
            super().__init__(display)
            self.display = display

    def create_from_draft(self, line_user_id: str, draft: dict) -> Order:
        """由已確認草稿成立訂單。金額於此重算（不信任 client 帶值）。"""
        catalog = self.catalog  # 取當輪快照，全程一致
        # 草稿品項可能在加入後被下架 → 明確拒絕、不成單（避免 500）
        for it in draft["items"]:
            if not catalog.is_available(it["sku"]):
                p = catalog.get(it["sku"])
                raise self.ItemUnavailable(p.display_name if p else it["sku"])
        items = [build_item(catalog, it["sku"], int(it["qty"])) for it in draft["items"]]
        if not items:
            raise ValueError("草稿無品項")
        quote = quote_order(items, catalog)
        order = Order(
            order_id="",
            line_user_id=line_user_id,
            line_display_name=draft.get("line_display_name", ""),
            customer_name=draft["customer_name"],
            phone=draft["phone"],
            address=draft["address"],
            items=items,
            shipping_fee=quote.shipping_fee,
            total=quote.total,
            status=OrderStatus.PENDING_PAYMENT,
            note=draft.get("note", ""),
        )
        created = self.repo.create_order(order)
        self._sync_to_sheets(created)
        return created

    def _sync_to_sheets(self, order: Order) -> None:
        """背景鏡像至試算表（DB 為真相，失敗重試一次後僅記錄，不影響成單）。"""
        if not self.sheets:
            return
        for attempt in (1, 2):
            try:
                self.sheets.append_order(order)
                break
            except Exception:  # noqa: BLE001
                log.warning("Sheets append 第 %d 次失敗：%s", attempt, order.order_id)
        else:
            log.error("Sheets append 最終失敗，DB 仍為真相：%s", order.order_id)
        try:
            self.sheets.rebuild_picking_sheet(self.repo.list_for_picking())
        except Exception:  # noqa: BLE001
            log.warning("揀貨表重建失敗：%s", order.order_id)

    def list_for_user(self, line_user_id: str) -> list[Order]:
        return self.repo.list_orders_by_user(line_user_id)

    def get_owned(self, order_id: str, line_user_id: str) -> Order | None:
        """取單並驗證擁有權，避免洩漏他人訂單。"""
        order = self.repo.get_order(order_id)
        if order is None or order.line_user_id != line_user_id:
            return None
        return order

    def cancel(self, order_id: str, line_user_id: str) -> Order:
        order = self.get_owned(order_id, line_user_id)
        if order is None:
            raise KeyError("查無此訂單")
        if order.status != OrderStatus.PENDING_PAYMENT:
            raise CancelNotAllowed(order.status.value)
        return self.repo.update_status(order_id, OrderStatus.CANCELLED)
