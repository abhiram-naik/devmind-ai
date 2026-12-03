"""A minimal in-memory stock ledger."""


class OutOfStockError(Exception):
    """Raised when more units are requested than are available."""


class Inventory:
    def __init__(self) -> None:
        self._stock: dict[str, int] = {}

    def add_stock(self, sku: str, qty: int) -> int:
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._stock[sku] = self._stock.get(sku, 0) + qty
        return self._stock[sku]

    def quantity(self, sku: str) -> int:
        return self._stock.get(sku, 0)
