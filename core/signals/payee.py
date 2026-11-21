"""The payee named inside a bank narration, for statement rows that carry no separate counterparty.

"UPI/DR/62605095/UBER INDIA/uber@axisbank/Ride" -> "UBER INDIA"; "NACH DR/DEMO FINANCE LTD/LN123" -> "DEMO FINANCE
LTD". Deterministic: channel words, reference numbers and UPI IDs are dropped, and the first remaining segment is
the payee. Returns None when nothing readable is left, so callers keep their own fallback.
"""

from __future__ import annotations

import re

# Channel and direction words banks put around the payee; never a name on their own.
_NOISE = frozenset(
    {
        "UPI", "DR", "CR", "NEFT", "IMPS", "RTGS", "NACH", "ACH", "ECS", "POS", "ATM", "WDL", "TO", "FROM", "TRF",
        "TRANSFER", "BY", "INB", "MB", "IB", "P2A", "P2M", "BIL", "BILLPAY", "ONL", "PAYMENT", "PMT", "REF",
    }
)  # fmt: skip
_SPLIT = re.compile(r"[/|:]+|\s-\s|-(?=[A-Z])")
_HAS_DIGIT = re.compile(r"\d")
_MAX_LENGTH = 60


def payee_from_narration(narration: str | None) -> str | None:
    if not narration:
        return None
    for segment in _SPLIT.split(narration.strip()):
        words = [
            word
            for word in segment.split()
            if word.upper() not in _NOISE and "@" not in word and not _HAS_DIGIT.search(word)
        ]
        name = " ".join(words).strip(" .,*")
        if len(name) >= 2:
            return name[:_MAX_LENGTH]
    return None
