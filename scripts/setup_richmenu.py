"""一鍵建立圖文選單：建立選單 + 上傳底圖 + 設為預設。

用法：python scripts/setup_richmenu.py [底圖路徑]
- 給底圖路徑則用該圖（建議 2500×1686 PNG）。
- 未給且預設路徑不存在 → 用 Pillow 產生「簡易標籤底圖」fallback，方便先測試。
讀 .env 的 LINE_CHANNEL_ACCESS_TOKEN。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.line.richmenu import CELLS, MENU_HEIGHT, MENU_WIDTH, RichMenuManager
from config.settings import ROOT, get_settings

DEFAULT_IMG = ROOT / "scripts" / "assets" / "richmenu.png"
_COL_X = [0, 833, 1667]
_COL_W = [833, 834, 833]
_ROW_Y = [0, 843]
_ROW_H = 843

# 純文字標籤（無 emoji，內建/CJK 字型可正常渲染）；找不到 CJK 字型時用英文
_LABELS_ZH = ["立即下單", "價目表", "查訂單", "回報轉帳", "運費說明", "客服"]
_LABELS_EN = ["ORDER", "PRICE", "MY ORDERS", "REPORT", "SHIPPING", "SUPPORT"]
_CJK_FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]


def _load_font(size: int):
    from PIL import ImageFont

    for p in _CJK_FONTS:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size), True  # CJK 可用
            except Exception:  # noqa: BLE001
                pass
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size), False
    except Exception:  # noqa: BLE001
        return ImageFont.load_default(), False


def generate_placeholder(path: Path) -> None:
    """用 Pillow 畫一張 2x3 中文標籤底圖（找到 CJK 字型則中文，否則英文），供尚無設計稿時測試。"""
    from PIL import Image, ImageDraw

    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (MENU_WIDTH, MENU_HEIGHT), "#FFF8E7")
    d = ImageDraw.Draw(img)
    font, cjk = _load_font(120)
    labels = _LABELS_ZH if cjk else _LABELS_EN
    for i, (col, row, _, _) in enumerate(CELLS):
        x, y, w = _COL_X[col], _ROW_Y[row], _COL_W[col]
        d.rectangle([x + 12, y + 12, x + w - 12, y + _ROW_H - 12], outline="#E8A33D", width=8)
        text = labels[i]
        bbox = d.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d.text((x + (w - tw) / 2 - bbox[0], y + (_ROW_H - th) / 2 - bbox[1]),
               text, fill="#B5791A", font=font)
    img.save(path)


def main() -> int:
    s = get_settings()
    if not s.line_channel_access_token:
        print("✗ LINE_CHANNEL_ACCESS_TOKEN 未設定")
        return 1

    img_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_IMG
    if not img_path.exists():
        if img_path == DEFAULT_IMG:
            print(f"• 找不到底圖，產生簡易 fallback：{img_path}")
            try:
                generate_placeholder(img_path)
            except Exception as e:  # noqa: BLE001
                print(f"✗ 產生 fallback 底圖失敗（需 Pillow）：{e}")
                print("  請改提供底圖：python scripts/setup_richmenu.py <2500x1686 PNG>")
                return 1
        else:
            print(f"✗ 找不到底圖：{img_path}")
            return 1

    mgr = RichMenuManager(s.line_channel_access_token)
    try:
        rid = mgr.create_and_set_default(str(img_path))
    except Exception as e:  # noqa: BLE001 — fail-loud，不留半套選單
        print(f"✗ 圖文選單建立/上傳失敗：{e}")
        return 1
    print(f"✓ 圖文選單已建立並設為預設：{rid}")
    print("  按鈕：下單 / 價目表 / 查訂單 / 回報 / 運費說明 / 客服")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
