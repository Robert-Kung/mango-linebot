from __future__ import annotations

from adapters.sheets.columns import KEY_FEE_1, KEY_FEE_2PLUS
from domain.product import Catalog, Product, ShippingPolicy

from .holder import ConfigSnapshot


class ConfigValidationError(Exception):
    """設定非法；呼叫端應整批拒絕、沿用上一版好設定。"""


def _pos_int(raw: str, label: str) -> int:
    try:
        v = int(str(raw).strip())
    except (ValueError, TypeError):
        raise ConfigValidationError(f"{label} 非整數：{raw!r}")
    if v <= 0:
        raise ConfigValidationError(f"{label} 須為正整數：{v}")
    return v


def _truthy_on_shelf(raw: str) -> bool:
    return str(raw).strip() not in ("否", "off", "false", "0", "下架", "N", "n")


def build_snapshot_from_sheet(
    products_rows: list[dict], settings_kv: dict, seed: ConfigSnapshot
) -> ConfigSnapshot:
    """由試算表列 + 設定 kv 組出新快照。任一驗證失敗即拋 ConfigValidationError。

    SKU 主鍵集合 MUST 等於種子（seed）的集合：不可新增/刪除/改 SKU 代碼（保護歷史訂單關聯）。
    """
    seed_skus = {p.sku for p in seed.catalog.products}
    sheet_skus = {str(r.get("SKU", "")).strip() for r in products_rows}
    sheet_skus.discard("")
    if sheet_skus != seed_skus:
        missing = seed_skus - sheet_skus
        extra = sheet_skus - seed_skus
        raise ConfigValidationError(
            f"SKU 集合與系統主鍵不符（缺:{sorted(missing)} 多/改:{sorted(extra)}）—不可新增/改 SKU"
        )

    seed_by_sku = {p.sku: p for p in seed.catalog.products}
    products: list[Product] = []
    for r in products_rows:
        sku = str(r["SKU"]).strip()
        price = _pos_int(r.get("單價", ""), f"SKU {sku} 單價")
        # 規格/粒數可改（僅影響顯示）；空白則沿用種子顯示值
        spec = str(r.get("規格", "")).strip() or seed_by_sku[sku].spec
        grade = str(r.get("粒數", "")).strip() or seed_by_sku[sku].grade
        products.append(Product(sku=sku, spec=spec, grade=grade, price=price,
                                available=_truthy_on_shelf(r.get("上架", "是"))))

    # 運費：設定分頁有值則用、否則沿用種子
    seed_ship = seed.catalog.shipping
    fee1 = _pos_int(settings_kv[KEY_FEE_1], "運費_1箱") if settings_kv.get(KEY_FEE_1) else seed_ship.fee_by_boxes[1]
    fee2 = _pos_int(settings_kv[KEY_FEE_2PLUS], "運費_2箱以上") if settings_kv.get(KEY_FEE_2PLUS) else seed_ship.fee_2plus
    shipping = ShippingPolicy(fee_by_boxes={1: fee1}, fee_2plus=fee2)

    catalog = Catalog(products=products, shipping=shipping)
    # 文案：設定分頁覆寫種子 copy（沿用種子為 fallback）
    copy = {**seed.copy, **{k: v for k, v in settings_kv.items()
                            if k not in (KEY_FEE_1, KEY_FEE_2PLUS)}}
    return ConfigSnapshot(catalog=catalog, copy=copy)
