# StockHold · контракт HTTP API

[Запуск сервера](../README.md) · [Скачать OpenAPI JSON](https://github.com/FDGOD1337/FDGOD1337/releases/download/stockhold-v1.2.0/openapi.json) · [Маршруты FastAPI](../stockhold/api.py) · [Схемы данных](../stockhold/models.py) · [Тесты](../tests)

После запуска `python start.py --server-only` API слушает `http://127.0.0.1:8000`. Описание OpenAPI доступно по пути `/openapi.json`. Интерактивная документация FastAPI доступна по `/docs`. Для обычной работы достаточно оконного клиента.

## Доступ и маршруты

Для `/v1/*` передавайте `Authorization: Bearer <ключ>`. В локальном файле `.env` находятся два разных ключа. `STOCKHOLD_VIEWER_KEY` даёт доступ только к чтению. `STOCKHOLD_OPERATOR_KEY` разрешает также поставки, резервы, отгрузку и отмену.

| Метод | Путь | Назначение |
| --- | --- | --- |
| GET | `/health` | Доступность БД и таблицы остатков, без ключа |
| GET | `/v1/dashboard` | Согласованный снимок остатков и заказов в полях `inventory` и `orders` |
| GET | `/v1/audit` | Только расхождения между остатками и документами |
| POST | `/v1/receipts` | Принять поставку одной позиции, создать карточку нового артикула |
| GET | `/v1/inventory` | Остатки в порядке SKU |
| GET | `/v1/inventory/{sku}` | Остаток одной позиции |
| POST | `/v1/reservations` | Создать резерв целиком |
| GET | `/v1/reservations` | Заказы от последнего изменения, фильтр `status` |
| GET | `/v1/reservations/{order_id}` | Заказ со строками |
| GET | `/v1/reservations/{order_id}/events` | События по порядку записи |
| POST | `/v1/reservations/{order_id}/ship` | Отгрузить заказ |
| POST | `/v1/reservations/{order_id}/cancel` | Отменить заказ |

У списков `inventory`, `reservations` и `audit` есть параметры `limit` от 1 до 200 и `offset` от 0. По умолчанию возвращаются первые 100 записей в поле `items`. При изменении данных между страницами состав выборки может меняться. Статусы заказов — `reserved`, `shipped`, `cancelled` и `expired`. Метод `dashboard` возвращает данные целиком. При превышении 2 000 товаров или 2 000 заказов он ответит `409 dashboard_limit` и предложит использовать списки.

Артикулы и номера состоят из 1–40 символов `A–Z`, `0–9`, `_` и `-`. Первый символ — буква или цифра. В заказе допустимы 1–100 строк. Сумма по одному SKU — целое число от 1 до 1 000 000 в базовых единицах.

## Пример на PowerShell

Создайте отдельную тестовую поставку и зарезервируйте пять единиц. Команды читают операторский ключ в текущем процессе. Файл `.env` должен находиться в текущей папке.

```powershell
$key = (Get-Content .env | Where-Object { $_ -match '^STOCKHOLD_OPERATOR_KEY=' }) -replace '^STOCKHOLD_OPERATOR_KEY=', ''
$headers = @{ Authorization = "Bearer $key" }
$base = 'http://127.0.0.1:8000/v1'
$stock = '{"receipt_id":"IN-501","sku":"WIRE-01","name":"Cable","quantity":10}'
Invoke-RestMethod "$base/receipts" -Method Post -Headers $headers -ContentType application/json -Body $stock
$order = '{"order_id":"WEB-501","lines":[{"sku":"WIRE-01","quantity":5}]}'
Invoke-RestMethod "$base/reservations" -Method Post -Headers $headers -ContentType application/json -Body $order
Invoke-RestMethod "$base/inventory/WIRE-01" -Headers $headers
```

В ответе будет виден остаток до отгрузки.

```json
{"sku":"WIRE-01","name":"Cable","on_hand":10,"reserved":5,"available":5}
```

Для второго заказа из трёх одиночных кабелей и двух пар отправьте в `POST /v1/reservations` такой JSON.

```json
{
  "order_id": "WEB-502",
  "lines": [
    {"sku":"WIRE-01","quantity":3},
    {"sku":"WIRE-01","quantity":4}
  ]
}
```

Сервер вернёт `409` с `detail.code = "insufficient_stock"`. Чтобы освободить резерв первого заказа и посмотреть его историю, выполните команды.

```powershell
Invoke-RestMethod "$base/reservations/WEB-501/cancel" -Headers $headers -Method Post
Invoke-RestMethod "$base/reservations/WEB-501/events" -Headers $headers
```

Теперь доступно 10 единиц, поэтому можно повторить отклонённый заказ `WEB-502`. Если нужно пройти пример с самого начала на том же складе, используйте новые идентификаторы поставки, товара и заказов.

## Резерв на время

Для магазина, который ждёт оплаты, укажите срок в секундах при создании заказа. Выполните после отмены `WEB-501`, пока на складе доступен хотя бы один кабель.

```powershell
$cart = '{"order_id":"WEB-503","ttl_seconds":10,"lines":[{"sku":"WIRE-01","quantity":1}]}'
Invoke-RestMethod "$base/reservations" -Headers $headers -Method Post -ContentType application/json -Body $cart
Start-Sleep -Seconds 12
Invoke-RestMethod "$base/reservations/WEB-503/events" -Headers $headers | Select-Object -ExpandProperty items
Invoke-RestMethod "$base/audit" -Headers $headers
```

Допустимы целые числа от 1 до 86 400. При отсутствии срока или явном `null` заказ бессрочный. В ответе `expires_at` содержит момент окончания с часовым поясом либо `null`. До обработки просроченной записи в выдаче ещё может быть `reserved`, а попытка отгрузки уже вернёт `409 expired`. Обработчик обычно опрашивает базу раз в секунду. После освобождения товара у заказа будет статус `expired` и два события — `reserved` и `expired`.

Сверка возвращает `{"items":[]}`, если всё сходится. В расхождениях `on_hand` и `reserved` взяты из остатков. Поля `expected_on_hand` и `expected_reserved` вычислены из документов.

## Повторы и ошибки

- `201` — новая поставка или резерв. `200` — чтение, успешное завершение заказа либо повтор уже учтённой операции.
- Повтор с тем же номером, составом и сроком возвращает текущее состояние. Срок не продлевается. Номер закрытого заказа использовать заново нельзя.
- `401` — нет корректного ключа. `403` — ключ разрешает только чтение. `404` — неизвестный артикул или заказ.
- `409` — нехватка, занятый номер с другим составом, несовпадение названия товара или несовместимое действие. У бизнес-ошибки есть `detail.code` и `detail.message`.
- `422` — ошибка формата. FastAPI возвращает список полей в `detail`.
- `503` или обрыв сети — проверьте состояние заказа и повторите с тем же номером. Генерация нового номера может привести к повторному резерву.

## Разработка

Для тестов укажите `STOCKHOLD_TEST_DSN` в окружении. Нужна отдельная PostgreSQL 16 с правом создания схем. Каждый тест создаёт уникальную схему и удаляет только её. Строку подключения к рабочей базе не используйте.

```bash
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m pytest -q tests
python -m unittest discover -s desktop -v
```

Для [сравнения версий](measurement.md) нужны отдельный кластер PostgreSQL и тестовая роль с правом создания баз. Этот сценарий запускается в CI отдельно от pytest.

Изолированная проверка окна требует Tk и графического сеанса. Выполните `python desktop/client.py --self-test`. Для проверки сервера с двумя процессами и восемью HTTP-клиентами есть [race.py](../race.py).
