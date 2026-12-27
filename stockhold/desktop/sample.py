"""Single-user practice warehouse. State lives only in this process."""

from collections import Counter
from copy import deepcopy

from transport import ClientError, order_lines


class Practice:
    def __init__(self):
        self.items = {
            "MIC-01": ("Микрофон студийный", 1),
            "ARM-02": ("Стойка для микрофона", 8),
            "CBL-03": ("Кабель XLR, 3 м", 20),
            "HPH-04": ("Наушники мониторные", 5),
            "USB-05": ("Аудиоинтерфейс USB", 3),
            "POP-06": ("Поп-фильтр", 12),
        }
        self.orders = {}
        for key, status, lines in [
            ("WEB-105", "cancelled", {"POP-06": 2}),
            ("WEB-106", "shipped", {"HPH-04": 1, "CBL-03": 1}),
            ("WEB-107", "reserved", {"USB-05": 1, "ARM-02": 1, "CBL-03": 2}),
            ("WEB-108", "reserved", {"MIC-01": 1, "ARM-02": 1, "CBL-03": 2}),
        ]:
            self.orders[key] = order_lines(key, {sku: str(qty) for sku, qty in lines.items()}) | {
                "status": status
            }

    def snapshot(self):
        held = Counter()
        for order in self.orders.values():
            if order["status"] == "reserved":
                for line in order["lines"]:
                    held[line["sku"]] += line["quantity"]
        inventory = [
            dict(sku=sku, name=name, on_hand=total, reserved=held[sku], available=total - held[sku])
            for sku, (name, total) in self.items.items()
        ]
        return inventory, deepcopy(list(reversed(self.orders.values())))

    def next_id(self):
        number = 109
        while f"WEB-{number}" in self.orders:
            number += 1
        return f"WEB-{number}"

    def check(self, order):
        """The form supplies one validated quantity per SKU."""
        key = order["order_id"]
        if key in self.orders:
            raise ClientError(f"Заказ {key} уже есть в демо. Укажите другой номер.")
        stock, _ = self.snapshot()
        free = {item["sku"]: item["available"] for item in stock}
        for line in order["lines"]:
            sku = line["sku"]
            if line["quantity"] > free[sku]:
                raise ClientError(f"{sku} — доступно {free[sku]} шт. Уменьшите количество.")

    def reserve(self, order):
        self.check(order)
        key = order["order_id"]
        self.orders[key] = deepcopy(order) | {"status": "reserved"}
        return self.orders[key]

    def finish(self, key, action):
        order = self.orders[key]
        if order["status"] != "reserved":
            raise ClientError("Заказ уже закрыт.")
        order["status"] = {"ship": "shipped", "cancel": "cancelled"}[action]
        if action == "ship":
            for line in order["lines"]:
                sku = line["sku"]
                name, total = self.items[sku]
                self.items[sku] = name, total - line["quantity"]
        # Show the most recently changed order first, as in the connected client.
        self.orders[key] = self.orders.pop(key)
        return order


def snapshot():
    return Practice().snapshot()
