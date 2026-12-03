"""Small numeric helpers used by a reporting script."""


def add(a: float, b: float) -> float:
    return a + b


def divide(a: float, b: float) -> float:
    if b == 0:
        raise ValueError("cannot divide by zero")
    return a / b


def average(values: list[float]) -> float:
    return sum(values) / len(values)


def percent_change(old: float, new: float) -> float:
    """Percentage change from old to new, e.g. 50 -> 75 is +50.0."""
    if old == 0:
        raise ValueError("old value must be non-zero")
    return (new - old) / new * 100
