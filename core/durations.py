"""ISO 8601 durations used in consent templates: PnW, PnD, PTnH, PTnM, combined (P1DT12H). Months and years are
rejected because their length varies; express them in days."""

from __future__ import annotations

import re
from datetime import timedelta

_DURATION = re.compile(r"^P(?:(?P<weeks>\d+)W)?(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?)?$")


def parse_duration(value: str) -> timedelta:
    match = _DURATION.match(value.strip())
    if not match or value.strip() in ("P", "PT") or value.strip().endswith("T"):
        raise ValueError(f"unsupported ISO 8601 duration {value!r}; use weeks, days, hours or minutes")
    parts = {key: int(number) for key, number in match.groupdict().items() if number}
    if not parts:
        raise ValueError(f"empty duration {value!r}")
    return timedelta(**parts)
