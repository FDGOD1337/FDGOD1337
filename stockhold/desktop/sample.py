"""Read-only example for --demo. No credentials or network access."""


def snapshot():
    items = [
        ("MIC-01", "Микрофон студийный", 1, 1),
        ("ARM-02", "Стойка для микрофона", 8, 2),
        ("CBL-03", "Кабель XLR, 3 м", 20, 4),
        ("HPH-04", "Наушники мониторные", 5, 0),
        ("USB-05", "Аудиоинтерфейс USB", 3, 1),
        ("POP-06", "Поп-фильтр", 12, 0),
    ]
    inventory = [
        dict(sku=sku, name=name, on_hand=total, reserved=held, available=total - held)
        for sku, name, total, held in items
    ]
    orders = [
        ("WEB-108", "reserved", {"MIC-01": 1, "ARM-02": 1, "CBL-03": 2}),
        ("WEB-107", "reserved", {"USB-05": 1, "ARM-02": 1, "CBL-03": 2}),
        ("WEB-106", "shipped", {"HPH-04": 1, "CBL-03": 1}),
        ("WEB-105", "cancelled", {"POP-06": 2}),
    ]
    return inventory, [
        dict(
            order_id=key,
            status=status,
            lines=[dict(sku=sku, quantity=qty) for sku, qty in goods.items()],
        )
        for key, status, goods in orders
    ]
