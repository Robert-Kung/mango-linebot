from __future__ import annotations

from pathlib import Path

import yaml

from domain.product import Catalog, Product, ShippingPolicy

from .settings import ROOT, get_settings


def load_catalog(path: str | Path | None = None) -> Catalog:
    """從 YAML 載入商品目錄與運費規則。改價/改運費只改 YAML，不動程式。"""
    if path is None:
        path = ROOT / get_settings().products_file
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))

    products = [
        Product(sku=p["sku"], spec=p["spec"], grade=p["grade"], price=int(p["price"]))
        for p in data["products"]
    ]
    ship = data["shipping"]
    shipping = ShippingPolicy(
        fee_by_boxes={int(k): int(v) for k, v in ship["fee_by_boxes"].items()},
        fee_2plus=int(ship["fee_2plus"]),
    )
    return Catalog(products=products, shipping=shipping)
