from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SpecRule:
    canonical_key: str
    aliases: tuple[str, ...]
    target_unit: str | None = None


RULES = (
    SpecRule("ram_gb", ("ram", "bộ nhớ ram", "dung lượng ram"), "GB"),
    SpecRule("storage_gb", ("bộ nhớ trong", "dung lượng", "rom", "ổ cứng", "ssd"), "GB"),
    SpecRule("screen_size_inch", ("kích thước màn hình", "màn hình"), "INCH"),
    SpecRule("battery_mah", ("dung lượng pin", "pin", "battery capacity"), "MAH"),
    SpecRule("refresh_rate_hz", ("tần số quét", "refresh rate"), "HZ"),
    SpecRule("charging_w", ("công suất sạc", "sạc nhanh"), "W"),
    SpecRule("cpu", ("chip", "cpu", "vi xử lý", "bộ vi xử lý")),
    SpecRule("gpu", ("gpu", "card đồ họa", "đồ họa")),
    SpecRule("operating_system", ("hệ điều hành", "os")),
)


def _fold(value: str) -> str:
    value = unicodedata.normalize("NFD", value.lower())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def _alias_matches(folded_key: str, alias: str) -> bool:
    folded_alias = _fold(alias)
    # The generic key "pin" means battery capacity only when it is the whole
    # source key. This prevents "Thời lượng pin" from becoming battery_mah.
    if folded_alias == "pin":
        return folded_key == folded_alias
    if " " not in folded_alias:
        return re.search(rf"(?:^| ){re.escape(folded_alias)}(?:$| )", folded_key) is not None
    return folded_alias in folded_key


def _number_unit(value: Any, target_unit: str | None) -> dict[str, Any]:
    text = str(value).strip()
    # Textual specifications such as CPU/GPU/OS must remain text. Extracting the
    # first number would incorrectly turn "Apple A19 Pro" into 19.
    if target_unit is None:
        return {"value": text, "unit": None}
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*(tb|gb|mb|mah|hz|w|inch|\")?", text, flags=re.I)
    if not match:
        return {"value": text, "unit": target_unit}
    number = float(match.group(1).replace(",", "."))
    unit = (match.group(2) or target_unit or "").replace('"', 'INCH').upper()
    if target_unit == "GB" and unit == "TB":
        number *= 1024
        unit = "GB"
    return {"value": int(number) if number.is_integer() else number, "unit": unit or target_unit}


def map_specifications(source: str, source_product_id: str, specifications: dict[str, Any]) -> list[dict[str, Any]]:
    facts = []
    for raw_key, raw_value in (specifications or {}).items():
        folded = _fold(str(raw_key))
        matched = next((rule for rule in RULES if any(_alias_matches(folded, alias) for alias in rule.aliases)), None)
        canonical_key = matched.canonical_key if matched else f"other::{folded.replace(' ', '_')}"
        normalized = _number_unit(raw_value, matched.target_unit if matched else None)
        facts.append({
            "canonical_key": canonical_key,
            "normalized_value": normalized,
            "source": source,
            "source_product_id": source_product_id,
            "raw_key": raw_key,
            "raw_value": raw_value,
            "mapping_method": "dictionary+unit_normalization" if matched else "unmapped-preserved",
        })
    return facts
