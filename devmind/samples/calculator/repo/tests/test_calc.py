import pytest

from calc import add, average, divide, percent_change


def test_add():
    assert add(2, 3) == 5


def test_divide():
    assert divide(9, 3) == 3


def test_divide_by_zero():
    with pytest.raises(ValueError):
        divide(1, 0)


def test_average():
    assert average([1, 2, 3, 4]) == 2.5


def test_average_of_empty_list_raises_value_error():
    with pytest.raises(ValueError, match="empty"):
        average([])


def test_percent_change_increase():
    assert percent_change(50, 75) == 50.0


def test_percent_change_decrease():
    assert percent_change(200, 150) == -25.0
