-- MboaChop monolith: ONE SQLite file, seven tables, four business areas.
-- Every module of the application may read and write every table: that is the problem.
-- The "-- area:" line above each table names the module that was meant to look after it.

-- area: catalogue
CREATE TABLE markets (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    quarter     TEXT NOT NULL
);

-- area: catalogue
CREATE TABLE vendors (
    id          TEXT PRIMARY KEY,
    market_id   TEXT NOT NULL REFERENCES markets (id),
    name        TEXT NOT NULL,
    kind        TEXT NOT NULL,
    phone       TEXT NOT NULL,
    opens_at    TEXT NOT NULL,
    closes_at   TEXT NOT NULL
);

-- area: catalogue
CREATE TABLE products (
    id          TEXT PRIMARY KEY,
    vendor_id   TEXT NOT NULL REFERENCES vendors (id),
    name        TEXT NOT NULL,
    kind        TEXT NOT NULL,              -- Meal | Produce
    price_fcfa  INTEGER NOT NULL,
    available   INTEGER NOT NULL            -- 0 | 1
);

-- area: orders
CREATE TABLE orders (
    id          TEXT PRIMARY KEY,
    user_id     TEXT,
    created     TEXT NOT NULL,              -- ISO 8601 UTC with Z
    status      TEXT NOT NULL,              -- created paid progress dispatched delivered cancelled
    quarter     TEXT NOT NULL,
    landmark    TEXT,
    phone       TEXT NOT NULL
);

-- area: orders
CREATE TABLE order_items (
    order_id    TEXT NOT NULL REFERENCES orders (id),
    position    INTEGER NOT NULL,
    product_id  TEXT NOT NULL REFERENCES products (id),
    quantity    INTEGER NOT NULL,
    note        TEXT,
    PRIMARY KEY (order_id, position)
);

-- area: fulfilment
CREATE TABLE schedules (
    id            TEXT PRIMARY KEY,
    order_id      TEXT NOT NULL REFERENCES orders (id),
    vendor_id     TEXT NOT NULL REFERENCES vendors (id),
    status        TEXT NOT NULL,            -- pending preparing ready collected cancelled
    created       TEXT NOT NULL,
    scheduled_for TEXT NOT NULL
);

-- area: payments
CREATE TABLE payments (
    id            TEXT PRIMARY KEY,
    order_id      TEXT NOT NULL REFERENCES orders (id),
    phone         TEXT NOT NULL,
    amount_fcfa   INTEGER NOT NULL,
    status        TEXT NOT NULL,            -- confirmed | declined
    provider_ref  TEXT NOT NULL,            -- NkapPay receipt, NKP-XXXXXX
    created       TEXT NOT NULL
);
