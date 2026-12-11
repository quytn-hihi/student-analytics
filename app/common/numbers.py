"""Hiển thị số kiểu Việt Nam: dấu phẩy thập phân, làm tròn half-up."""

from decimal import ROUND_HALF_UP, Decimal


def rounded(value: float, digits: int) -> Decimal:
    # float(): nhận cả kiểu số của NumPy. repr của float là cách viết thập phân ngắn nhất
    # của nó, nên 8.45 làm tròn đúng thành 8.5.
    result = Decimal(repr(float(value))).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    return abs(result) if result == 0 else result  # không hiện -0,0


def format_number(value: float, digits: int) -> str:
    return f"{rounded(value, digits):f}".replace(".", ",")


def format_percent(value: float, digits: int = 1) -> str:
    """`value` đã ở thang 0–100."""
    return format_number(value, digits) + "%"
