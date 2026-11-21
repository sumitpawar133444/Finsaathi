from __future__ import annotations

import pytest

from core.signals.payee import payee_from_narration


@pytest.mark.parametrize(
    ("narration", "payee"),
    [
        ("UPI/DR/62605095/UBER INDIA/uber@axisbank/Ride", "UBER INDIA"),
        ("UPI/DR/62605131/BLR*FRESHMENU/freshmenu@ybl/Lunch", "BLR*FRESHMENU"),
        ("NACH DR/DEMO FINANCE LTD/LN4471", "DEMO FINANCE LTD"),
        ("NEFT-HDFC0001234-RAMESH KUMAR-RENT NOV", "RAMESH KUMAR"),
        ("ATM WDL SBI ATM INDIRANAGAR", "SBI INDIRANAGAR"),
        ("NETFLIX SUBSCRIPTION", "NETFLIX SUBSCRIPTION"),
    ],
)
def test_the_payee_is_read_from_common_narrations(narration: str, payee: str) -> None:
    assert payee_from_narration(narration) == payee


@pytest.mark.parametrize("narration", [None, "", "UPI/DR/62605095/9876543210@ybl", "IMPS 123456"])
def test_nothing_readable_gives_none(narration: str | None) -> None:
    assert payee_from_narration(narration) is None
