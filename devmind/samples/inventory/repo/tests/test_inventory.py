import pytest

from inventory import Inventory, OutOfStockError


def test_add_stock_accumulates():
    inv = Inventory()
    inv.add_stock("apple", 3)
    assert inv.add_stock("apple", 2) == 5


def test_add_stock_rejects_non_positive():
    with pytest.raises(ValueError):
        Inventory().add_stock("apple", 0)


def test_remove_stock_returns_remaining():
    inv = Inventory()
    inv.add_stock("apple", 5)
    assert inv.remove_stock("apple", 2) == 3
    assert inv.quantity("apple") == 3


def test_remove_stock_rejects_more_than_available():
    inv = Inventory()
    inv.add_stock("apple", 1)
    with pytest.raises(OutOfStockError):
        inv.remove_stock("apple", 2)
    assert inv.quantity("apple") == 1


def test_remove_stock_rejects_non_positive():
    inv = Inventory()
    inv.add_stock("apple", 1)
    with pytest.raises(ValueError):
        inv.remove_stock("apple", 0)
