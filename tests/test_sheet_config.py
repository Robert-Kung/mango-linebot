"""B1 sheet-config：holder 原子替換、嚴格驗證、整批回滾、SKU 不可改、改價不回溯、上架。"""
import pytest

from config.catalog import load_catalog
from config.config_service import ConfigService
from config.holder import ConfigHolder, ConfigSnapshot
from config.sheet_config import ConfigValidationError, build_snapshot_from_sheet


@pytest.fixture
def seed():
    return ConfigSnapshot(catalog=load_catalog())


def _rows_from(catalog, **overrides):
    """由種子目錄產生完整 商品分頁列，可覆寫個別欄位。"""
    rows = []
    for p in catalog.products:
        r = {"SKU": p.sku, "規格": p.spec, "粒數": p.grade, "單價": str(p.price), "上架": "是"}
        if p.sku in overrides:
            r.update(overrides[p.sku])
        rows.append(r)
    return rows


def test_valid_reload_changes_price(seed):
    rows = _rows_from(seed.catalog, **{"10JIN_18": {"單價": "1000"}})
    snap = build_snapshot_from_sheet(rows, {}, seed)
    assert snap.catalog.require("10JIN_18").price == 1000
    # 其他不變
    assert snap.catalog.require("5JIN_12").price == seed.catalog.require("5JIN_12").price


def test_invalid_price_rejects_whole_batch(seed):
    rows = _rows_from(seed.catalog, **{"10JIN_18": {"單價": "abc"}})
    with pytest.raises(ConfigValidationError):
        build_snapshot_from_sheet(rows, {}, seed)


def test_negative_price_rejected(seed):
    rows = _rows_from(seed.catalog, **{"10JIN_18": {"單價": "-5"}})
    with pytest.raises(ConfigValidationError):
        build_snapshot_from_sheet(rows, {}, seed)


def test_sku_set_change_rejected(seed):
    rows = _rows_from(seed.catalog)
    rows[0]["SKU"] = "HACKED"  # 改 SKU 代碼
    with pytest.raises(ConfigValidationError):
        build_snapshot_from_sheet(rows, {}, seed)


def test_missing_sku_rejected(seed):
    rows = _rows_from(seed.catalog)[:-1]  # 少一個 SKU
    with pytest.raises(ConfigValidationError):
        build_snapshot_from_sheet(rows, {}, seed)


def test_display_change_allowed(seed):
    rows = _rows_from(seed.catalog, **{"10JIN_18": {"粒數": "18顆精選"}})
    snap = build_snapshot_from_sheet(rows, {}, seed)
    assert snap.catalog.require("10JIN_18").grade == "18顆精選"


def test_off_shelf_filtered_from_selection(seed):
    rows = _rows_from(seed.catalog, **{"10JIN_18": {"上架": "否"}})
    snap = build_snapshot_from_sheet(rows, {}, seed)
    assert not snap.catalog.is_available("10JIN_18")
    assert snap.catalog.get("10JIN_18") is not None  # 查得到（既有訂單用）
    assert all(p.sku != "10JIN_18" for p in snap.catalog.by_spec("10斤箱裝"))  # 不入選購


def test_shipping_from_settings(seed):
    rows = _rows_from(seed.catalog)
    snap = build_snapshot_from_sheet(rows, {"運費_1箱": "180", "運費_2箱以上": "300"}, seed)
    assert snap.catalog.shipping.fee_for_boxes(1) == 180
    assert snap.catalog.shipping.fee_for_boxes(2) == 300
    assert snap.catalog.shipping.fee_for_boxes(3) == 300 + 180


def test_holder_atomic_replace(seed):
    holder = ConfigHolder(seed)
    snap1 = holder.get()
    new = build_snapshot_from_sheet(_rows_from(seed.catalog, **{"10JIN_18": {"單價": "1234"}}), {}, seed)
    holder.set(new)
    # 舊 snapshot 參照不受影響（不可變），新讀取拿到新值
    assert snap1.catalog.require("10JIN_18").price == 950
    assert holder.get().catalog.require("10JIN_18").price == 1234


class _FakeSheets:
    def __init__(self, rows, kv, fail=False):
        self._rows, self._kv, self._fail = rows, kv, fail

    def read_products_rows(self):
        if self._fail:
            raise RuntimeError("boom")
        return self._rows

    def read_settings_kv(self):
        return self._kv


def test_config_service_keeps_old_on_invalid(seed):
    holder = ConfigHolder(seed)
    bad = _rows_from(seed.catalog, **{"10JIN_18": {"單價": "0"}})
    svc = ConfigService(holder, seed, sheets=_FakeSheets(bad, {}))
    ok, msg = svc.reload()
    assert ok is False and "沿用上一版" in msg
    assert holder.get().catalog.require("10JIN_18").price == 950  # 沿用種子


def test_config_service_keeps_old_on_read_failure(seed):
    holder = ConfigHolder(seed)
    svc = ConfigService(holder, seed, sheets=_FakeSheets([], {}, fail=True))
    ok, msg = svc.reload()
    assert ok is False and "沿用現值" in msg


def test_config_service_applies_valid(seed):
    holder = ConfigHolder(seed)
    good = _rows_from(seed.catalog, **{"10JIN_18": {"單價": "1111"}})
    svc = ConfigService(holder, seed, sheets=_FakeSheets(good, {}))
    ok, _ = svc.reload()
    assert ok is True
    assert holder.get().catalog.require("10JIN_18").price == 1111
