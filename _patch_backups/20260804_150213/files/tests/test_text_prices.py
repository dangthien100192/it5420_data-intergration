from product_crawler.utils.text import (
    choose_original_price,
    parse_price,
    parse_price_candidates,
)


def test_parse_price_does_not_concatenate_multiple_values():
    assert parse_price(["490.000 đ", "22.000.000 đ", "33.000.000 đ"]) == 490000


def test_huge_concatenated_price_is_rejected():
    huge = 490000220000033000037900001390000490000500000220000149900001390000
    assert parse_price(huge) is None


def test_original_price_is_closest_value_above_current_price():
    values = ["490.000 đ", "22.000.000 đ", "33.000.000 đ", "37.900.000 đ"]
    candidates = parse_price_candidates(values)
    assert choose_original_price(candidates, 21_990_000) == 22_000_000


def test_jsonld_decimal_price():
    assert parse_price("24990000.00") == 24_990_000
