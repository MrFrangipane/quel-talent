"""Amounts in requests and responses: exact decimals in Python, plain numbers in JSON."""

from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, Field, PlainSerializer, WithJsonSchema

from app.shared.domain.money import to_cents

_as_number = PlainSerializer(float, return_type=float, when_used="json")
# Checked before rounding: the largest whole amount the database columns can hold.
_storable = Field(le=9_999_999_999)

Money = Annotated[Decimal, _as_number, WithJsonSchema({"type": "number"})]
PositiveMoney = Annotated[
    Decimal,
    _storable,
    AfterValidator(to_cents),
    Field(gt=0),
    _as_number,
    WithJsonSchema({"type": "number", "exclusiveMinimum": 0}),
]
PositiveOrZeroMoney = Annotated[
    Decimal,
    _storable,
    AfterValidator(to_cents),
    Field(ge=0),
    _as_number,
    WithJsonSchema({"type": "number", "minimum": 0}),
]
