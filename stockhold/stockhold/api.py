import logging
import os
import re
import secrets
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import models, reports, service
from .database import api_pool

bearer = HTTPBearer(auto_error=False)
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]
logger = logging.getLogger(__name__)


def error(description: str) -> dict:
    return {"model": models.ErrorResponse, "description": description}


NOT_FOUND = {404: error("Заказ или артикул не найден")}
WRITE_ERRORS = {
    403: error("Ключ разрешает только чтение"),
    409: error("Конфликт с текущим состоянием склада или документа"),
}


def create_app(dsn: str, operator_key: str, viewer_key: str) -> FastAPI:
    if (
        not dsn
        or operator_key == viewer_key
        or not all(
            re.fullmatch(r"[A-Za-z0-9_-]{32,128}", key) for key in (operator_key, viewer_key)
        )
    ):
        raise ValueError("Укажите базу и два разных ключа доступа длиной от 32 до 128 символов")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Each worker owns its pool. Never inherit open sockets across a process fork.
        with api_pool(dsn) as pool:
            app.state.pool = pool
            yield

    app = FastAPI(
        lifespan=lifespan,
        title="StockHold",
        version="1.2.0",
        description="Резервирование товаров на одном складе.",
    )

    def authorize(
        request: Request,
        token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> None:
        supplied = token.credentials.encode() if token else b""
        operator = secrets.compare_digest(supplied, operator_key.encode())
        viewer = secrets.compare_digest(supplied, viewer_key.encode())
        if not operator and not viewer:
            raise HTTPException(
                401,
                {
                    "code": "unauthorized",
                    "message": "Требуется корректный ключ доступа",
                },
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not operator and request.method != "GET":
            raise HTTPException(403, {"code": "read_only", "message": "Доступ только для чтения"})

    def transaction() -> Iterator[psycopg.Connection]:
        with app.state.pool.connection() as db:
            db.execute("SET LOCAL lock_timeout = '4s'")
            db.execute("SET LOCAL statement_timeout = '8s'")
            yield db

    # Complete the commit before sending an HTTP success response.
    Db = Annotated[psycopg.Connection, Depends(transaction, scope="function")]
    router = APIRouter(
        prefix="/v1",
        dependencies=[Depends(authorize)],
        responses={401: error("Неверный ключ доступа"), 503: error("База временно недоступна")},
    )

    @app.exception_handler(service.Rejected)
    async def rejected(_request: Request, exc: service.Rejected):
        return JSONResponse(
            {"detail": {"code": exc.code, "message": exc.message}},
            status_code=exc.status,
        )

    @app.exception_handler(psycopg.OperationalError)
    async def unavailable(_request: Request, exc: psycopg.OperationalError):
        logger.warning("Database unavailable: %s", type(exc).__name__)
        return JSONResponse(
            {
                "detail": {
                    "code": "unavailable",
                    "message": "Повторите запрос с тем же номером",
                }
            },
            status_code=503,
            headers={"Retry-After": "3"},
        )

    @app.get("/health")
    def health(db: Db) -> dict[str, str]:
        if not db.execute("SELECT to_regclass('inventory') AS relation").fetchone()["relation"]:
            raise HTTPException(503, "Схема базы ещё не создана")
        return {"status": "ok"}

    @router.post(
        "/receipts",
        status_code=201,
        responses={200: {"model": models.ReceiptResult}, **WRITE_ERRORS},
    )
    def receive(data: models.Receipt, response: Response, db: Db) -> models.ReceiptResult:
        """Принять партию. Повтор с тем же receipt_id не увеличивает остаток."""
        receipt, new = service.receive(db, data)
        response.status_code = 201 if new else 200
        return receipt

    @router.get("/dashboard", responses={409: error("Превышен лимит окна склада")})
    def dashboard(db: Db) -> models.Dashboard:
        """Получить остатки и заказы на один момент времени."""
        return reports.dashboard(db)

    @router.get("/audit")
    def audit(db: Db, limit: Limit = 100, offset: Offset = 0) -> models.Audit:
        """Сравнить остатки с документами. При успешной сверке список пуст."""
        return {"items": reports.discrepancies(db, limit, offset)}

    @router.get("/inventory")
    def inventory(db: Db, limit: Limit = 100, offset: Offset = 0) -> models.Inventory:
        return {"items": service.inventory(db, limit, offset)}

    @router.get("/inventory/{sku}", responses=NOT_FOUND)
    def get_item(sku: models.Code, db: Db) -> models.Item:
        return service.get_item(db, sku)

    @router.post(
        "/reservations",
        status_code=201,
        responses={
            200: {"model": models.Reservation, "description": "Повтор существующего заказа"},
            **NOT_FOUND,
            **WRITE_ERRORS,
            409: {
                **error("Недостаточно товара или номер уже занят другим заказом"),
                "content": {
                    "application/json": {
                        "example": {
                            "detail": {
                                "code": "insufficient_stock",
                                "message": "MIC-01 — доступно 0, запрошено 1",
                            }
                        }
                    }
                },
            },
        },
    )
    def reserve(data: models.Order, response: Response, db: Db) -> models.Reservation:
        """Зарезервировать все позиции заказа. Повторный запрос вернёт текущее состояние."""
        result, new = service.reserve(db, data)
        response.status_code = 201 if new else 200
        response.headers["Location"] = f"/v1/reservations/{data.order_id}"
        return result

    @router.get("/reservations")
    def reservations(
        db: Db,
        limit: Limit = 100,
        offset: Offset = 0,
        status: models.Status | None = None,
    ) -> models.Reservations:
        return {"items": service.orders(db, limit, offset, status)}

    @router.get("/reservations/{order_id}", responses=NOT_FOUND)
    def reservation(order_id: models.Code, db: Db) -> models.Reservation:
        return service.get_order(db, order_id)

    @router.get("/reservations/{order_id}/events", responses=NOT_FOUND)
    def history(order_id: models.Code, db: Db) -> models.History:
        return {"items": service.events(db, order_id)}

    @router.post("/reservations/{order_id}/cancel", responses={**NOT_FOUND, **WRITE_ERRORS})
    def cancel(order_id: models.Code, db: Db) -> models.Reservation:
        """Освободить резерв без списания товара."""
        return service.finish(db, order_id, "cancelled")

    @router.post("/reservations/{order_id}/ship", responses={**NOT_FOUND, **WRITE_ERRORS})
    def ship(order_id: models.Code, db: Db) -> models.Reservation:
        """Снять резерв и списать товар со склада в одной транзакции."""
        return service.finish(db, order_id, "shipped")

    app.include_router(router)
    return app


def from_env() -> FastAPI:
    return create_app(
        os.environ["DATABASE_URL"],
        os.environ["STOCKHOLD_OPERATOR_KEY"],
        os.environ["STOCKHOLD_VIEWER_KEY"],
    )
