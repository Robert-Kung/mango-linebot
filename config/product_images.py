from __future__ import annotations

from pathlib import Path

from .settings import ROOT

IMAGES_DIR = ROOT / "static" / "products"
_EXTS = (".jpeg", ".jpg", ".png")


def image_filename(sku: str) -> str | None:
    """回該 SKU 的圖檔名（static/products/{sku}.{ext}），不存在回 None。"""
    for ext in _EXTS:
        if (IMAGES_DIR / f"{sku}{ext}").exists():
            return f"{sku}{ext}"
    return None


def make_image_url_fn(public_base_url: str):
    """產生 sku→公開圖片 URL 的函式；base 為空或非 https 則一律回 None（Flex hero 需 https）。"""
    base = (public_base_url or "").rstrip("/")
    if not base.startswith("https://"):
        return lambda sku: None

    def _url(sku: str) -> str | None:
        name = image_filename(sku)
        return f"{base}/static/products/{name}" if name else None

    return _url
