CREATE TABLE inventory (
    sku text PRIMARY KEY CHECK (sku ~ '^[A-Z0-9][A-Z0-9_-]{0,39}$'),
    name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
    on_hand bigint NOT NULL DEFAULT 0 CHECK (on_hand >= 0),
    reserved bigint NOT NULL DEFAULT 0 CHECK (reserved BETWEEN 0 AND on_hand),
    available bigint GENERATED ALWAYS AS (on_hand - reserved) STORED
);

CREATE TABLE receipts (
    receipt_id text PRIMARY KEY,
    sku text NOT NULL REFERENCES inventory(sku),
    quantity integer NOT NULL CHECK (quantity > 0),
    received_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE reservations (
    order_id text PRIMARY KEY,
    status text NOT NULL DEFAULT 'reserved' CHECK (status IN ('reserved', 'shipped', 'cancelled')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX reservations_recent ON reservations (updated_at DESC, order_id);

CREATE TABLE reservation_lines (
    order_id text NOT NULL REFERENCES reservations(order_id),
    sku text NOT NULL REFERENCES inventory(sku),
    quantity integer NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, sku)
);

CREATE TABLE order_events (
    event_id bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    order_id text NOT NULL REFERENCES reservations(order_id),
    kind text NOT NULL CHECK (kind IN ('reserved', 'shipped', 'cancelled')),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (order_id, kind)
);
