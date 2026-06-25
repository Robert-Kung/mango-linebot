from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """環境設定，由 .env 注入。機密一律走 .env，不進版控。"""

    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # LINE Messaging API
    line_channel_secret: str = ""
    line_channel_access_token: str = ""

    # Google Sheets
    google_service_account_file: str = "credentials/service-account.json"
    google_sheet_id: str = ""

    # LLM（Phase 2）
    anthropic_api_key: str = ""

    # 匯款資訊（後補；空 → 付款指示顯示「請洽客服」）
    bank_info: str = ""

    # 客服聯絡方式（空 → 回覆會請真人客服聯繫）
    contact_info: str = ""

    # 對外
    app_port: int = 8000
    public_base_url: str = ""

    tz: str = "Asia/Taipei"

    # 資料與設定路徑
    db_path: str = "data/mango.sqlite3"
    products_file: str = "config/products.yaml"

    # 對話 / 同步參數
    session_timeout_minutes: int = 30
    sheets_poll_interval_seconds: int = 60

    @property
    def bank_info_display(self) -> str:
        return self.bank_info.strip() or "請洽客服"


@lru_cache
def get_settings() -> Settings:
    return Settings()
