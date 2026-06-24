"""驗證 Service Account 對試算表的連線與讀寫權限。

用法：python scripts/verify_sheet.py
讀 .env 的 GOOGLE_SERVICE_ACCOUNT_FILE / GOOGLE_SHEET_ID，
連線 → 確認/建立表頭 → append 一筆測試列 → 刪除該列。全程不留垃圾資料。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gspread
from google.oauth2.service_account import Credentials

from adapters.sheets.columns import COL_INDEX, HEADERS
from config.settings import get_settings

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def main() -> int:
    s = get_settings()
    if not s.google_sheet_id:
        print("✗ GOOGLE_SHEET_ID 未設定")
        return 1
    key_path = Path(s.google_service_account_file)
    if not key_path.exists():
        print(f"✗ 找不到金鑰檔：{key_path}")
        return 1

    creds = Credentials.from_service_account_file(str(key_path), scopes=SCOPES)
    print(f"• 服務帳戶：{creds.service_account_email}")
    gc = gspread.authorize(creds)

    try:
        sh = gc.open_by_key(s.google_sheet_id)
    except gspread.exceptions.APIError as e:
        print(f"✗ 開啟試算表失敗（多半是沒共用給服務帳戶）：{e}")
        return 1
    print(f"✓ 已開啟試算表：「{sh.title}」")

    ws = sh.get_worksheet(0)
    existing = ws.row_values(1)
    if existing[: len(HEADERS)] != HEADERS:
        ws.update([HEADERS], "A1")
        print("✓ 已寫入表頭")
    else:
        print("✓ 表頭已存在且正確")

    probe = [""] * len(HEADERS)
    probe[COL_INDEX["訂單編號"]] = "__VERIFY__"
    probe[COL_INDEX["姓名"]] = "連線測試"
    ws.append_row(probe, value_input_option="USER_ENTERED")
    cell = ws.find("__VERIFY__", in_column=COL_INDEX["訂單編號"] + 1)
    ws.delete_rows(cell.row)
    print("✓ 寫入/刪除測試列成功 — 讀寫權限正常")
    print("\n🎉 試算表連線驗證通過，可以上線同步。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
