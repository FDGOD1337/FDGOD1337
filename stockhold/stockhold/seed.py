"""Optional demonstration stock. Repeating the same receipts is safe."""

import os

from .database import connect
from .models import Receipt
from .service import receive

GOODS = [
    ("MIC-01", "Микрофон студийный", 1),
    ("ARM-02", "Стойка для микрофона", 8),
    ("CBL-03", "Кабель XLR, 3 м", 20),
    ("HPH-04", "Наушники мониторные", 5),
    ("USB-05", "Аудиоинтерфейс USB", 3),
    ("POP-06", "Поп-фильтр", 12),
]


def seed(dsn: str) -> None:
    with connect(dsn) as db:
        for sku, name, quantity in sorted(GOODS):
            receive(db, Receipt(receipt_id=f"SAMPLE-{sku}", sku=sku, name=name, quantity=quantity))


if __name__ == "__main__":
    seed(os.environ["DATABASE_URL"])
