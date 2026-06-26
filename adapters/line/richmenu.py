from __future__ import annotations

# 圖文選單版面：2500×1686，2 列 × 3 欄，深連結既有 postback 動作。
MENU_WIDTH = 2500
MENU_HEIGHT = 1686
_COL_X = [0, 833, 1667]
_COL_W = [833, 834, 833]
_ROW_Y = [0, 843]
_ROW_H = [843, 843]

# (col, row, 標籤, postback data) — 與 conversation.handle_postback 的 act 對應
CELLS = [
    (0, 0, "🥭 立即下單", "act=start"),
    (1, 0, "📋 價目表", "act=price"),
    (2, 0, "🔍 查訂單", "act=my_orders"),
    (0, 1, "💸 回報轉帳", "act=report"),
    (1, 1, "🚚 運費說明", "act=faq"),
    (2, 1, "☎️ 客服", "act=contact"),
]


def build_menu_dict(name: str = "芒果狗主選單", chat_bar_text: str = "選單") -> dict:
    """產生 RichMenuRequest 的 dict（純函式，可測）。"""
    areas = []
    for col, row, label, data in CELLS:
        areas.append({
            "bounds": {"x": _COL_X[col], "y": _ROW_Y[row], "width": _COL_W[col], "height": _ROW_H[row]},
            "action": {"type": "postback", "data": data, "displayText": label},
        })
    return {
        "size": {"width": MENU_WIDTH, "height": MENU_HEIGHT},
        "selected": True,
        "name": name,
        "chatBarText": chat_bar_text,
        "areas": areas,
    }


class RichMenuManager:
    """圖文選單建立/上傳/設預設的封裝（line-bot-sdk v3）。"""

    def __init__(self, access_token: str):
        from linebot.v3.messaging import Configuration

        self._config = Configuration(access_token=access_token)

    def create_and_set_default(self, image_path: str, content_type: str = "image/png") -> str:
        """建立選單 → 上傳底圖 → 設為預設。回傳 richMenuId。任一步失敗即拋出（fail-loud）。"""
        from linebot.v3.messaging import (
            ApiClient,
            MessagingApi,
            MessagingApiBlob,
            RichMenuRequest,
        )

        with ApiClient(self._config) as api_client:
            api = MessagingApi(api_client)
            blob = MessagingApiBlob(api_client)
            # 先刪既有選單，避免重複 setup 累積孤兒選單（冪等）
            try:
                for m in api.get_rich_menu_list().richmenus:
                    api.delete_rich_menu(m.rich_menu_id)
            except Exception:  # noqa: BLE001 — 清理失敗不阻斷建立
                pass
            rich_menu_id = api.create_rich_menu(
                RichMenuRequest.from_dict(build_menu_dict())
            ).rich_menu_id
            with open(image_path, "rb") as f:
                blob.set_rich_menu_image(rich_menu_id, body=f.read(), _headers={"Content-Type": content_type})
            api.set_default_rich_menu(rich_menu_id)
        return rich_menu_id
