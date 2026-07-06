from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    """一個 SKU：規格 + 粒數級 + 單價 + 上架狀態。"""

    sku: str
    spec: str
    grade: str
    price: int
    available: bool = True

    @property
    def display_name(self) -> str:
        return f"{self.spec} {self.grade}"


@dataclass(frozen=True)
class ShippingPolicy:
    """運費規則：1 箱 fee_by_boxes[1]、2 箱 fee_2plus，3 箱以上以 2 箱一組累加
    （例：3 箱 = fee_2plus + fee_by_boxes[1]、4 箱 = fee_2plus × 2）。"""

    fee_by_boxes: dict[int, int]
    fee_2plus: int

    def fee_for_boxes(self, boxes: int) -> int:
        if boxes <= 0:
            return 0
        return (boxes // 2) * self.fee_2plus + (boxes % 2) * self.fee_by_boxes[1]


class Catalog:
    """商品目錄 + 運費規則，供查詢。"""

    def __init__(self, products: list[Product], shipping: ShippingPolicy):
        self._by_sku = {p.sku: p for p in products}
        self._products = list(products)
        self.shipping = shipping

    @property
    def products(self) -> list[Product]:
        return list(self._products)

    def get(self, sku: str) -> Product | None:
        return self._by_sku.get(sku)

    def require(self, sku: str) -> Product:
        product = self._by_sku.get(sku)
        if product is None:
            raise KeyError(f"未知 SKU：{sku}")
        return product

    def by_spec(self, spec: str) -> list[Product]:
        """選購用：僅回上架品項。"""
        return [p for p in self._products if p.spec == spec and p.available]

    def specs(self) -> list[str]:
        """選購用：僅回有上架品項的規格。"""
        seen: list[str] = []
        for p in self._products:
            if p.available and p.spec not in seen:
                seen.append(p.spec)
        return seen

    def is_available(self, sku: str) -> bool:
        p = self._by_sku.get(sku)
        return bool(p and p.available)
