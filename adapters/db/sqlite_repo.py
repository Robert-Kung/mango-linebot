from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from domain.order import Order, OrderItem
from domain.status import OrderStatus, assert_transition

from .order_id import TZ, make_order_id, today_str

SCHEMA = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")


def _now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def _items_to_json(items: list[OrderItem]) -> str:
    return json.dumps(
        [
            {
                "sku": i.sku,
                "spec": i.spec,
                "grade": i.grade,
                "qty": i.qty,
                "unit_price": i.unit_price,
            }
            for i in items
        ],
        ensure_ascii=False,
    )


def _items_from_json(raw: str) -> list[OrderItem]:
    return [OrderItem(**d) for d in json.loads(raw)]


def _row_to_order(row: sqlite3.Row) -> Order:
    return Order(
        order_id=row["order_id"],
        line_user_id=row["line_user_id"],
        line_display_name=row["line_display_name"],
        customer_name=row["customer_name"],
        phone=row["phone"],
        address=row["address"],
        shipping_method=row["shipping_method"],
        items=_items_from_json(row["items_json"]),
        shipping_fee=row["shipping_fee"],
        total=row["total"],
        status=OrderStatus(row["status"]),
        pay_last5=row["pay_last5"],
        pay_amount=row["pay_amount"],
        tracking_no=row["tracking_no"],
        note=row["note"],
        shipped_notified_at=row["shipped_notified_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class SqliteRepository:
    """orders + conversation_sessions 的 SQLite 實作（真相來源）。"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        # webhook 在背景執行緒處理事件，共用連線須序列化；亦使 confirm token 消費為原子
        self._lock = threading.RLock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self) -> None:
        """補上既有 DB 缺少的欄位（CREATE TABLE IF NOT EXISTS 不會 ALTER 既有表）。"""
        expected = {
            "orders": {
                "line_display_name": "TEXT NOT NULL DEFAULT ''",
                "shipped_notified_at": "TEXT",
            }
        }
        for table, cols in expected.items():
            have = {r["name"] for r in self._conn.execute(f"PRAGMA table_info({table})")}
            for name, decl in cols.items():
                if name not in have:
                    self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")

    # ---- orders ----

    def create_order(self, order: Order) -> Order:
        """於單一 IMMEDIATE 交易內配發當日序號並寫入，order_id 保證唯一。"""
        now = _now_iso()
        with self._lock, self._conn:  # 序列化 + 隱式交易，例外則 rollback
            cur = self._conn.execute("BEGIN IMMEDIATE")
            date_str = today_str()
            cur = self._conn.execute(
                "SELECT seq FROM order_seq WHERE date_str=?", (date_str,)
            )
            row = cur.fetchone()
            seq = (row["seq"] + 1) if row else 1
            self._conn.execute(
                "INSERT INTO order_seq(date_str, seq) VALUES(?,?) "
                "ON CONFLICT(date_str) DO UPDATE SET seq=excluded.seq",
                (date_str, seq),
            )
            order_id = make_order_id(date_str, seq)
            self._conn.execute(
                """INSERT INTO orders(
                    order_id, line_user_id, line_display_name, customer_name, phone, address,
                    shipping_method, items_json, shipping_fee, total, status,
                    pay_last5, pay_amount, tracking_no, note, shipped_notified_at,
                    created_at, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    order_id, order.line_user_id, order.line_display_name,
                    order.customer_name, order.phone,
                    order.address, order.shipping_method, _items_to_json(order.items),
                    order.shipping_fee, order.total, order.status.value,
                    order.pay_last5, order.pay_amount, order.tracking_no, order.note,
                    order.shipped_notified_at, now, now,
                ),
            )
        order.order_id = order_id
        order.created_at = now
        order.updated_at = now
        return order

    def get_order(self, order_id: str) -> Order | None:
        row = self._conn.execute(
            "SELECT * FROM orders WHERE order_id=?", (order_id,)
        ).fetchone()
        return _row_to_order(row) if row else None

    def list_orders_by_user(self, line_user_id: str) -> list[Order]:
        rows = self._conn.execute(
            "SELECT * FROM orders WHERE line_user_id=? ORDER BY created_at DESC",
            (line_user_id,),
        ).fetchall()
        return [_row_to_order(r) for r in rows]

    def list_pending_payment(self, line_user_id: str) -> list[Order]:
        rows = self._conn.execute(
            "SELECT * FROM orders WHERE line_user_id=? AND status=? ORDER BY created_at",
            (line_user_id, OrderStatus.PENDING_PAYMENT.value),
        ).fetchall()
        return [_row_to_order(r) for r in rows]

    def list_for_picking(self) -> list[Order]:
        """待出貨（未出貨/未取消）訂單，供揀貨表彙總。"""
        statuses = (
            OrderStatus.PENDING_PAYMENT.value,
            OrderStatus.PAID_REPORTED.value,
            OrderStatus.PAID.value,
        )
        rows = self._conn.execute(
            f"SELECT * FROM orders WHERE status IN ({','.join('?' * len(statuses))}) "
            "ORDER BY created_at",
            statuses,
        ).fetchall()
        return [_row_to_order(r) for r in rows]

    def list_by_status(self, status: OrderStatus) -> list[Order]:
        rows = self._conn.execute(
            "SELECT * FROM orders WHERE status=? ORDER BY created_at", (status.value,)
        ).fetchall()
        return [_row_to_order(r) for r in rows]

    def update_status(self, order_id: str, status: OrderStatus) -> Order:
        current = self.get_order(order_id)
        if current is None:
            raise KeyError(f"查無訂單：{order_id}")
        assert_transition(current.status, status)
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE orders SET status=?, updated_at=? WHERE order_id=?",
                (status.value, _now_iso(), order_id),
            )
        return self.get_order(order_id)  # type: ignore[return-value]

    def update_fields(self, order_id: str, **fields) -> Order:
        if not fields:
            return self.get_order(order_id)  # type: ignore[return-value]
        allowed = {
            "pay_last5", "pay_amount", "tracking_no", "note",
            "customer_name", "phone", "address", "shipped_notified_at",
        }
        bad = set(fields) - allowed
        if bad:
            raise ValueError(f"不可更新欄位：{bad}")
        cols = ", ".join(f"{k}=?" for k in fields)
        with self._lock, self._conn:
            self._conn.execute(
                f"UPDATE orders SET {cols}, updated_at=? WHERE order_id=?",
                (*fields.values(), _now_iso(), order_id),
            )
        return self.get_order(order_id)  # type: ignore[return-value]

    def mark_shipped_notified(self, order_id: str, when: str) -> bool:
        """僅在 shipped_notified_at 為空時寫入；回傳是否本次取得通知權（防重送）。"""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE orders SET shipped_notified_at=? "
                "WHERE order_id=? AND shipped_notified_at IS NULL",
                (when, order_id),
            )
        return cur.rowcount > 0

    # ---- sessions ----

    def get_session(self, line_user_id: str) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM conversation_sessions WHERE line_user_id=?", (line_user_id,)
        ).fetchone()
        if not row:
            return None
        return {
            "line_user_id": row["line_user_id"],
            "step": row["step"],
            "draft": json.loads(row["draft_json"]),
            "updated_at": row["updated_at"],
        }

    def save_session(self, line_user_id: str, step: str, draft: dict) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO conversation_sessions(line_user_id, step, draft_json, updated_at) "
                "VALUES(?,?,?,?) ON CONFLICT(line_user_id) DO UPDATE SET "
                "step=excluded.step, draft_json=excluded.draft_json, updated_at=excluded.updated_at",
                (line_user_id, step, json.dumps(draft, ensure_ascii=False), _now_iso()),
            )

    def clear_session(self, line_user_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "DELETE FROM conversation_sessions WHERE line_user_id=?", (line_user_id,)
            )

    def purge_expired(self, older_than_iso: str) -> int:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM conversation_sessions WHERE updated_at < ?", (older_than_iso,)
            )
        return cur.rowcount

    def consume_session_token(self, line_user_id: str, token: str) -> dict | None:
        """原子消費草稿的一次性 confirm token：

        token 相符才回傳草稿並**同時清除 session**（token 失效）；
        重複點擊或 LINE 逾時重送同一 postback 取不到 token → 回 None，不再成單。
        """
        with self._lock:
            row = self._conn.execute(
                "SELECT step, draft_json FROM conversation_sessions WHERE line_user_id=?",
                (line_user_id,),
            ).fetchone()
            if not row:
                return None
            draft = json.loads(row["draft_json"])
            if not token or draft.get("confirm_token") != token:
                return None
            with self._conn:
                self._conn.execute(
                    "DELETE FROM conversation_sessions WHERE line_user_id=?",
                    (line_user_id,),
                )
            return draft
