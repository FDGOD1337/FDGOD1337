-- Existing orders remain open until shipment or cancellation.
ALTER TABLE reservations
    DROP CONSTRAINT reservations_status_check,
    ADD CONSTRAINT reservations_status_check
        CHECK (status IN ('reserved', 'shipped', 'cancelled', 'expired')),
    ADD COLUMN ttl_seconds integer CHECK (ttl_seconds BETWEEN 1 AND 86400),
    ADD COLUMN expires_at timestamptz,
    ADD CONSTRAINT complete_deadline CHECK ((ttl_seconds IS NULL) = (expires_at IS NULL));

ALTER TABLE order_events
    DROP CONSTRAINT order_events_kind_check,
    ADD CONSTRAINT order_events_kind_check
        CHECK (kind IN ('reserved', 'shipped', 'cancelled', 'expired'));

CREATE INDEX reservations_due ON reservations (expires_at, order_id)
    WHERE status = 'reserved' AND expires_at IS NOT NULL;
