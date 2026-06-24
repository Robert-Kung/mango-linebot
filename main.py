from __future__ import annotations

import json
import logging

from fastapi import BackgroundTasks, FastAPI, Request, Response

from adapters.line.signature import verify_signature

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("mango")


def create_app(*, settings, dispatcher) -> FastAPI:
    app = FastAPI(title="芒果團購 LINE Bot")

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

    settings = get_settings()
    catalog = load_catalog()
    repo = SqliteRepository(settings.db_path)
    line_client = LineClient(settings.line_channel_access_token)

    sheets_sync = _maybe_build_sheets(settings)
    orders = OrderService(repo, catalog, sheets_sync=sheets_sync)
    payments = PaymentService(repo, settings.bank_info_display, sheets_sync=sheets_sync)
    conversation = ConversationService(
        repo, catalog, orders, payments, profile=line_client.get_display_name
    )
    dispatcher = Dispatcher(conversation, line_client)

    app = create_app(settings=settings, dispatcher=dispatcher)
    _maybe_start_poller(app, settings, repo, line_client, sheets_sync)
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


def _maybe_start_poller(app, settings, repo, line_client, sheets_sync):
    if sheets_sync is None:
        return
    import asyncio

    from services.shipping_notify import ShippingNotifier

    notifier = ShippingNotifier(repo, sheets_sync, line_client)

    @app.on_event("startup")
    async def _start_poll():
        async def loop():
            while True:
                try:
                    sheets_sync.poll_and_apply(repo, notifier)
                    sheets_sync.rebuild_picking_sheet(repo.list_for_picking())
                except Exception:  # noqa: BLE001
                    log.exception("Sheets poll 失敗")
                await asyncio.sleep(settings.sheets_poll_interval_seconds)

        asyncio.create_task(loop())


app = build_app() if __name__ != "__main__" else None

if __name__ == "__main__":
    import uvicorn

    from config.settings import get_settings

    uvicorn.run("main:build_app", factory=True, host="0.0.0.0", port=get_settings().app_port)
