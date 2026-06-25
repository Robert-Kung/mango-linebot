"""一鍵設定試算表：主表/揀貨表表頭 + 「狀態」欄資料驗證下拉。

用法：python scripts/setup_sheet.py
讀 .env 的 GOOGLE_SERVICE_ACCOUNT_FILE / GOOGLE_SHEET_ID。冪等：可重複執行。
- 主表（第一個分頁）：寫入 HEADERS，並把「狀態」整欄（除表頭）設成固定值下拉。
- 揀貨表分頁：不存在則建立，寫入表頭。
不動任何既有訂單資料列（只設表頭與驗證規則）。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gspread
from google.oauth2.service_account import Credentials

from adapters.sheets.columns import COL_INDEX, HEADERS, PICKING_HEADERS, PICKING_WS_NAME
from config.settings import get_settings
from domain.status import SHEET_STATUS_TO_ENUM

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
STATUS_VALUES = list(SHEET_STATUS_TO_ENUM.keys())  # 待付款/已回報/已對帳/已出貨/已完成/取消


def _set_status_dropdown(sh, ws) -> None:
    """對「狀態」整欄（第 2 列起）套用 ONE_OF_LIST 資料驗證（下拉）。"""
    col0 = COL_INDEX["狀態"]  # 0-based
    requests = [
        {
            "setDataValidation": {
                "range": {
                    "sheetId": ws.id,
                    "startRowIndex": 1,  # 跳過表頭
                    "startColumnIndex": col0,
                    "endColumnIndex": col0 + 1,
                },
                "rule": {
                    "condition": {
                        "type": "ONE_OF_LIST",
                        "values": [{"userEnteredValue": v} for v in STATUS_VALUES],
                    },
                    "showCustomUi": True,  # 顯示下拉箭頭
                    "strict": True,        # 拒絕非清單值
                },
            }
        }
    ]
    sh.batch_update({"requests": requests})


def _col_letter(header: str) -> str:
    return gspread.utils.rowcol_to_a1(2, COL_INDEX[header] + 1)[:-1]


def _set_conditional_formats_and_filter(sh, ws) -> None:
    """主表：金額待確認列標紅、已回報列標黃 + 「待對帳」篩選檢視。冪等（先清同類再加）。"""
    meta = sh.fetch_sheet_metadata()
    sm = next(s for s in meta["sheets"] if s["properties"]["sheetId"] == ws.id)
    n_cf = len(sm.get("conditionalFormats", []))
    note_col, status_col = _col_letter("系統備註"), _col_letter("狀態")
    full_range = {"sheetId": ws.id, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": len(HEADERS)}

    requests = [{"deleteConditionalFormatRule": {"index": 0, "sheetId": ws.id}} for _ in range(n_cf)]
    requests.append({"addConditionalFormatRule": {"index": 0, "rule": {
        "ranges": [full_range],
        "booleanRule": {
            "condition": {"type": "CUSTOM_FORMULA",
                          "values": [{"userEnteredValue": f'=ISNUMBER(SEARCH("待確認",${note_col}2))'}]},
            "format": {"backgroundColor": {"red": 0.98, "green": 0.80, "blue": 0.80}},
        }}}})
    requests.append({"addConditionalFormatRule": {"index": 1, "rule": {
        "ranges": [full_range],
        "booleanRule": {
            "condition": {"type": "CUSTOM_FORMULA",
                          "values": [{"userEnteredValue": f'=${status_col}2="已回報"'}]},
            "format": {"backgroundColor": {"red": 1.0, "green": 0.95, "blue": 0.75}},
        }}}})

    for fv in sm.get("filterViews", []):
        if fv.get("title") == "待對帳":
            requests.append({"deleteFilterView": {"filterId": fv["filterViewId"]}})
    requests.append({"addFilterView": {"filter": {
        "title": "待對帳",
        "range": {"sheetId": ws.id, "startRowIndex": 0, "startColumnIndex": 0, "endColumnIndex": len(HEADERS)},
        "filterSpecs": [{
            "filterCriteria": {"condition": {"type": "TEXT_EQ",
                                             "values": [{"userEnteredValue": "已回報"}]}},
            "columnIndex": COL_INDEX["狀態"],
        }],
    }}})
    sh.batch_update({"requests": requests})


def main() -> int:
    s = get_settings()
    if not s.google_sheet_id:
        print("✗ GOOGLE_SHEET_ID 未設定")
        return 1
    creds = Credentials.from_service_account_file(s.google_service_account_file, scopes=SCOPES)
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(s.google_sheet_id)
    print(f"• 試算表：「{sh.title}」")

    # 主表
    main_ws = sh.get_worksheet(0)
    main_ws.update([HEADERS], "A1")
    print(f"✓ 主表「{main_ws.title}」表頭已設（{len(HEADERS)} 欄）")
    _set_status_dropdown(sh, main_ws)
    col_letter = gspread.utils.rowcol_to_a1(1, COL_INDEX["狀態"] + 1).rstrip("1")
    print(f"✓ 「狀態」欄（{col_letter} 欄）下拉已設：{' / '.join(STATUS_VALUES)}")

    # 揀貨表
    try:
        pick_ws = sh.worksheet(PICKING_WS_NAME)
    except gspread.WorksheetNotFound:
        pick_ws = sh.add_worksheet(title=PICKING_WS_NAME, rows=50, cols=len(PICKING_HEADERS))
        print(f"✓ 已建立「{PICKING_WS_NAME}」分頁")
    pick_ws.update([PICKING_HEADERS], "A1")
    print(f"✓ 揀貨表表頭已設（{len(PICKING_HEADERS)} 欄）")

    _set_conditional_formats_and_filter(sh, main_ws)
    print("✓ 對帳呈現：金額待確認列標紅、已回報列標黃 + 「待對帳」篩選檢視")

    print("\n🎉 試算表設定完成，可開始營運。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
