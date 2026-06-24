CREATE TABLE IF NOT EXISTS orders (
    order_id            TEXT PRIMARY KEY,
    line_user_id        TEXT NOT NULL,
    line_display_name   TEXT NOT NULL DEFAULT '',
    customer_name       TEXT NOT NULL,
    phone               TEXT NOT NULL,
    address             TEXT NOT NULL,
    shipping_method     TEXT NOT NULL DEFAULT '宅配',
    items_json          TEXT NOT NULL,
    shipping_fee        INTEGER NOT NULL,
    total               INTEGER NOT NULL,
    status              TEXT NOT NULL,
    pay_last5           TEXT,
    pay_amount          INTEGER,
    tracking_no         TEXT,
    note                TEXT NOT NULL DEFAULT '',
    shipped_notified_at TEXT,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(line_user_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

-- 當日訂單序號，create_order 於同一交易內遞增，確保 order_id 唯一
CREATE TABLE IF NOT EXISTS order_seq (
    date_str TEXT PRIMARY KEY,
    seq      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS conversation_sessions (
    line_user_id TEXT PRIMARY KEY,
    step         TEXT NOT NULL,
    draft_json   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
