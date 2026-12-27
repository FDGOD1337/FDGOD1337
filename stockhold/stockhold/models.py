from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Code = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,39}$")]
Quantity = Annotated[int, Field(strict=True, gt=0, le=1_000_000)]
Status = Literal["reserved", "shipped", "cancelled", "expired"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Receipt(Input):
    receipt_id: Code
    sku: Code
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    quantity: Quantity

    @field_validator("name")
    @classmethod
    def printable(cls, value: str) -> str:
        if not value.isprintable():
            raise ValueError("Недопустимые символы в названии")
        return value


class ReceiptResult(BaseModel):
    receipt_id: str
    sku: str
    quantity: int
    received_at: datetime


class Item(BaseModel):
    sku: str
    name: str
    on_hand: int
    reserved: int
    available: int


class Inventory(BaseModel):
    items: list[Item]


class Line(Input):
    sku: Code
    quantity: Quantity


class Order(Input):
    order_id: Code
    ttl_seconds: int | None = Field(
        default=None,
        strict=True,
        ge=1,
        le=86_400,
        description="Срок резерва в секундах. Без значения срок не ограничен.",
    )
    lines: list[Line] = Field(min_length=1, max_length=100)

    @field_validator("lines")
    @classmethod
    def combine_lines(cls, lines: list[Line]) -> list[Line]:
        # Different cart lines may refer to the same physical stock.
        totals: dict[str, int] = {}
        for line in lines:
            totals[line.sku] = totals.get(line.sku, 0) + line.quantity
        return [Line(sku=sku, quantity=totals[sku]) for sku in sorted(totals)]


class Reservation(BaseModel):
    order_id: str
    lines: list[Line]
    status: Status
    created_at: datetime
    updated_at: datetime
    ttl_seconds: int | None
    expires_at: datetime | None


class Reservations(BaseModel):
    items: list[Reservation]


class Event(BaseModel):
    kind: Status
    occurred_at: datetime


class History(BaseModel):
    items: list[Event]


class Dashboard(BaseModel):
    inventory: list[Item]
    orders: list[Reservation]


class Discrepancy(BaseModel):
    sku: str
    on_hand: int
    reserved: int
    expected_on_hand: int
    expected_reserved: int


class Audit(BaseModel):
    items: list[Discrepancy]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail
