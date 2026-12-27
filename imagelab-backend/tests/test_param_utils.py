import pytest

from app.utils.params import safe_bool, safe_float, safe_int


class TestSafeFloat:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (3.5, 3.5),
            (4, 4.0),
            ("  2.25  ", 2.25),
            ("0", 0.0),
        ],
    )
    def test_valid_values(self, value, expected):
        assert safe_float(value, 1.0) == expected

    @pytest.mark.parametrize(
        "value",
        [None, "", "bad", True, False, float("nan"), float("inf"), float("-inf"), "nan", "inf", []],
    )
    def test_invalid_or_non_finite_fall_back_to_default(self, value):
        assert safe_float(value, 2.5) == 2.5

    def test_clamps_to_bounds(self):
        assert safe_float(-5.0, 1.0, min_val=0.0, max_val=2.0) == 0.0
        assert safe_float(9.0, 1.0, min_val=0.0, max_val=2.0) == 2.0
        assert safe_float(float("nan"), 1.0, min_val=0.0, max_val=2.0) == 1.0


class TestSafeInt:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (7, 7),
            (3.9, 3),
            ("  42  ", 42),
            ("3.0", 3),
            ("12.7", 12),
            (10**25, 10**25),
        ],
    )
    def test_valid_values(self, value, expected):
        assert safe_int(value, 5) == expected

    @pytest.mark.parametrize(
        "value",
        [None, "", "bad", True, False, float("nan"), float("inf"), float("-inf"), "nan", "1e999", []],
    )
    def test_invalid_or_non_finite_fall_back_to_default(self, value):
        assert safe_int(value, 5) == 5

    def test_clamps_to_bounds(self):
        assert safe_int(-2, 5, min_val=1, max_val=10) == 1
        assert safe_int(99, 5, min_val=1, max_val=10) == 10
        assert safe_int(float("nan"), 5, min_val=1, max_val=10) == 5


class TestSafeBool:
    @pytest.mark.parametrize("value", [True, 1, 1.0, "TRUE", "true", " 1 ", "yes", "ON"])
    def test_truthy_values(self, value):
        assert safe_bool(value, default=False) is True

    @pytest.mark.parametrize("value", [False, 0, 0.0, "FALSE", "false", " 0 ", "no", "OFF"])
    def test_falsy_values(self, value):
        assert safe_bool(value, default=True) is False

    @pytest.mark.parametrize("value", [None, "", "maybe", float("nan"), float("inf"), object()])
    def test_unrecognized_values_fall_back_to_default(self, value):
        assert safe_bool(value, default=True) is True
        assert safe_bool(value, default=False) is False
