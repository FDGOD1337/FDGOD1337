"""A small, loopback-only HTTP client. Never follow bearer-token redirects."""

import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

AUDIT_PAGE = 200
AUDIT_FIELDS = ("on_hand", "expected_on_hand", "reserved", "expected_reserved")
BASE = "http://127.0.0.1:8000/v1"
IDENTIFIER = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,39}")


class ClientError(Exception):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def order_lines(order_id, quantities, *, ttl_seconds=None):
    if not IDENTIFIER.fullmatch(order_id):
        raise ClientError(
            "Номер заказа — до 40 символов A–Z, 0–9, дефис и подчёркивание. "
            "Первый символ — буква или цифра."
        )
    lines = []
    for sku, raw in quantities.items():
        if not raw:
            continue
        if not re.fullmatch(r"[0-9]{1,7}", raw) or int(raw) > 1_000_000:
            raise ClientError(f"{sku} — укажите целое число от 0 до 1 000 000.")
        if int(raw):
            lines.append({"sku": sku, "quantity": int(raw)})
    if not lines:
        raise ClientError("Укажите количество хотя бы для одного товара.")
    if len(lines) > 100:
        raise ClientError("В заказе может быть не более 100 позиций.")
    order = {"order_id": order_id, "lines": lines}
    if ttl_seconds is not None:
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 86_400:
            raise ClientError("Укажите срок от 1 секунды до 24 часов.")
        order["ttl_seconds"] = ttl_seconds
    return order


class Client:
    def __init__(self, token):
        if not token or not token.isascii() or not token.isprintable() or " " in token:
            raise ClientError("Проверьте ключ оператора.")
        self._token = token
        self._http = build_opener(ProxyHandler({}), NoRedirects())

    def _request(self, path, method="GET", body=None):
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = Request(BASE + path, data=data, headers=headers, method=method)
        try:
            with self._http.open(request, timeout=10) as response:
                return json.load(response)
        except HTTPError as error:
            with error:
                if error.code == 401:
                    raise ClientError("Нет доступа. Проверьте ключ оператора.") from None
                try:
                    detail = json.load(error)["detail"]
                    message = detail["message"]
                except (KeyError, ValueError, TypeError):
                    message = f"Сервер отклонил запрос (HTTP {error.code})."
                raise ClientError(message) from None
        except (URLError, OSError, ValueError):
            raise ClientError(
                "Нет ответа от сервера. Проверьте подключение и обновите данные."
            ) from None

    def snapshot(self):
        data = self._request("/dashboard")
        return data["inventory"], data["orders"]

    def audit_page(self, offset=0):
        if type(offset) is not int or offset < 0:
            raise ClientError("Неверная страница отчёта.")
        data = self._request(f"/audit?limit={AUDIT_PAGE}&offset={offset}")
        rows = data.get("items") if isinstance(data, dict) else None
        if not isinstance(rows, list) or len(rows) > AUDIT_PAGE:
            raise ClientError("Сервер вернул неверный формат отчёта.")
        for row in rows:
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("sku"), str)
                or not IDENTIFIER.fullmatch(row["sku"])
                or not all(type(row.get(field)) is int for field in AUDIT_FIELDS)
            ):
                raise ClientError("В отчёте есть неполная строка. Повторите сверку.")
        return rows

    def reserve(self, order):
        return self._request("/reservations", "POST", order)

    def finish(self, order_id, action):
        if action not in ("ship", "cancel") or not IDENTIFIER.fullmatch(order_id):
            raise ClientError("Проверьте номер заказа и действие.")
        return self._request(f"/reservations/{order_id}/{action}", "POST")
