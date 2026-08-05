from __future__ import annotations

from typing import Any

from integration.records import format_product_text


def pair_text(left: dict[str, Any], right: dict[str, Any]) -> tuple[str, str]:
    return format_product_text(left), format_product_text(right)
