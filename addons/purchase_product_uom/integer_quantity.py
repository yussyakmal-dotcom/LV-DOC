# Part of Purchase Product UoM. LGPL-3.
"""Exact arithmetic for integer transaction quantities; no ORM side effects."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction


def _number(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Invalid numeric input") from exc
    if not result.is_finite():
        raise ValueError("Non-finite numeric input")
    return Fraction(result)


def whole_quantity(value):
    quantity = _number(value)
    if quantity < 0 or quantity.denominator != 1:
        raise ValueError("Quantity must be a nonnegative whole number")
    return quantity.numerator


def normalize_purchase(quantity, factor, price):
    """Return exact base quantity and rational unit price, without rounding."""
    quantity = whole_quantity(quantity)
    factor = _number(factor)
    price = _number(price)
    if factor <= 0:
        raise ValueError("Conversion factor must be positive")
    base = quantity * factor
    if base.denominator != 1:
        raise ValueError("Conversion would produce a fractional base quantity")
    return base.numerator, price / factor


def mixed_receipt(entries):
    """Entries are (physical quantity, factor to base); blank quantity is zero."""
    total = Fraction(0)
    for quantity, factor in entries:
        quantity = whole_quantity(0 if quantity is None or quantity is False or quantity == "" else quantity)
        factor = _number(factor)
        if factor <= 0:
            raise ValueError("Conversion factor must be positive")
        total += quantity * factor
    if total.denominator != 1:
        raise ValueError("Receipt would produce a fractional base quantity")
    return total.numerator
