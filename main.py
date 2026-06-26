from __future__ import annotations

import json
import logging

from fastapi import BackgroundTasks, FastAPI, Request, Response

from adapters.line.signature import verify_signature

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("mango")


def create_app(*, settings, dispatcher) -> FastAPI:
    app = FastAPI(title="芒果團購 LINE Bot")

    # 商品圖自託管（公開唯讀），供 Flex hero 以 PUBLIC_BASE_URL/static/... 引用
    from pathlib import Path as _Path

    from fastapi.staticfiles import StaticFiles

    static_dir = _Path(__file__).resolve().parent / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/webhook")
    async def webhook(request: Request, background_tasks: BackgroundTasks):
        body = await request.body()
        signature = request.headers.get("X-Line-Signature")
        if not verify_signature(body, signature, settings.line_channel_secret):
            return Response(status_code=400, content="invalid signature")
        try:
            payload = json.loads(body or b"{}")
        except json.JSONDecodeError:
            return Response(status_code=400, content="bad json")
        for event in payload.get("events", []):
            background_tasks.add_task(dispatcher.process_event, event)
        return {"status": "ok"}  # 即時回 200，重活在背景

    return app


def build_app() -> FastAPI:
    """以實際設定組裝 app（部署入口）。"""
    from config.catalog import load_catalog
    from config.settings import get_settings
    from adapters.db.sqlite_repo import SqliteRepository
    from adapters.line.client import LineClient
    from services.conversation import ConversationService
    from services.dispatcher import Dispatcher
    from services.order_service import OrderService
    from services.payment_service import PaymentService

    from config.config_service import ConfigService
    from config.holder import ConfigHolder, ConfigSnapshot

    settings = get_settings()
    seed = ConfigSnapshot(catalog=load_catalog())  # YAML 種子（SKU 主鍵真相 + fallback）
    holder = ConfigHolder(seed)
    repo = SqliteRepository(settings.db_path)
    line_client = LineClient(settings.line_channel_access_token)

    sheets_sync = _maybe_build_sheets(settings)
    config_service = ConfigService(holder, seed, sheets=sheets_sync)
    config_service.reload()  # 啟動先嘗試套用試算表設定（失敗則沿用種子）

    orders = OrderService(repo, holder, sheets_sync=sheets_sync)
    payments = PaymentService(repo, settings.bank_info_display, sheets_sync=sheets_sync)
    from config.product_images import make_image_url_fn

    if settings.public_base_url and not settings.public_base_url.startswith("https://"):
        log.warning("PUBLIC_BASE_URL 非 https，Flex 商品圖 hero 會被 LINE 拒載，將退純文字。")
    conversation = ConversationService(
        repo, holder, orders, payments,
        profile=line_client.get_display_name,
        contact_info=settings.contact_info,
        product_image_url=make_image_url_fn(settings.public_base_url),
    )
    dispatcher = Dispatcher(conversation, line_client)

    app = create_app(settings=settings, dispatcher=dispatcher)
    _maybe_start_poller(app, settings, repo, line_client, sheets_sync, config_service)
    return app


def _maybe_build_sheets(settings):
    if not settings.google_sheet_id:
        log.info("未設定 GOOGLE_SHEET_ID，Sheets 同步停用。")
        return None
    try:
        from adapters.sheets.sheets_sync import SheetsSync

        return SheetsSync(
            service_account_file=settings.google_service_account_file,
            sheet_id=settings.google_sheet_id,
        )
    except Exception:  # noqa: BLE001
        log.exception("Sheets 同步初始化失敗，停用。")
        return None


def _maybe_start_poller(app, settings, repo, line_client, sheets_sync, config_service):
    if sheets_sync is None:
        return
    import asyncio

    from services.shipping_notify import ShippingNotifier

    notifier = ShippingNotifier(repo, sheets_sync, line_client)
    interval = settings.sheets_poll_interval_seconds
    # 設定重載降頻（5 分鐘），與訂單 poll 解耦以省 API 配額
    reload_every = max(1, (5 * 60) // max(interval, 1))

    def _one_cycle(tick: int):
        applied = sheets_sync.poll_and_apply(repo, notifier)
        pickable = repo.list_for_picking()
        sheets_sync.rebuild_picking_sheet(pickable)
        sheets_sync.rebuild_pending_ship_sheet(pickable)
        # 設定重載 + 心跳同步降頻（5 分鐘一次），避免每輪固定寫入吃配額
        if tick % reload_every == 0:
            config_service.reload()
            _write_heartbeat(repo, sheets_sync, config_service, applied)

    def _write_heartbeat(repo, sheets, config_service, applied):
        from datetime import datetime

        from adapters.db.order_id import TZ
        from domain.status import OrderStatus

        pending_resend = sum(
            1 for o in repo.list_by_status(OrderStatus.SHIPPED) if not o.shipped_notified_at
        )
        try:
            sheets.write_system_status({
                "最後同步成功": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
                "本輪處理筆數": applied,
                "待補送出貨通知": pending_resend,
                "設定狀態": config_service.last_status,
            })
        except Exception:  # noqa: BLE001
            log.warning("寫系統狀態失敗")

    @app.on_event("startup")
    async def _start_poll():
        async def loop():
            tick = 0
            while True:
                tick += 1
                try:
                    # 同步 gspread I/O 丟到執行緒，不阻塞 event loop（webhook 接收）
                    await asyncio.to_thread(_one_cycle, tick)
                except Exception:  # noqa: BLE001
                    log.exception("Sheets poll 失敗")
                await asyncio.sleep(interval)

        asyncio.create_task(loop())


if __name__ == "__main__":
    import uvicorn

    from config.settings import get_settings

    uvicorn.run("main:build_app", factory=True, host="0.0.0.0", port=get_settings().app_port)
