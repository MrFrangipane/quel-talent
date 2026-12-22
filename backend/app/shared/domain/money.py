from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")


def to_cents(value: Decimal | float | int | str) -> Decimal:
    """An exact amount in euros, rounded to the cent."""
    return Decimal(str(value)).quantize(ZERO, rounding=ROUND_HALF_UP)
