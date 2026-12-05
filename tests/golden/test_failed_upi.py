"""Golden: the failed ₹20,000 hospital UPI payment, T+5 deadline and ₹100/day from day 6 (spec §6.14)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target, utcnow
from db.models import AAConsent, Account, Action, MoneyOwed, Transaction
from mcp_servers.payments.tools import set_order_status
from tests.golden.checks import assert_english, assert_rupees_traced

TXN_REF = "SYNUPI2026120900123"


def on(client: TestClient, when: str) -> dict[str, Any]:
    get_clock().travel_to(parse_travel_target(when), freeze=True)
    body: dict[str, Any] = client.post("/dev/signals/run").json()
    return body


@pytest.fixture
def rahul(client: TestClient) -> dict[str, str]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {"X-Saathi-User": users["rahul"]}


def owed(client: TestClient, who: dict[str, str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = client.get("/money-owed", headers=who).json()
    return found


def owed_alerts(client: TestClient, who: dict[str, str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = [a for a in client.get("/alerts", headers=who).json() if a["type"] == "money_owed"]
    return found


def test_nothing_is_owed_before_the_payment(client: TestClient, rahul: dict[str, str]) -> None:
    on(client, "2026-12-08T09:00")
    assert owed(client, rahul) == []


def test_deadline_is_t_plus_5_and_compensation_starts_on_day_6(client: TestClient, rahul: dict[str, str]) -> None:
    expected = {
        "2026-12-09T20:00": "0.00",
        "2026-12-14T09:00": "0.00",
        "2026-12-15T09:00": "100.00",
        "2026-12-17T09:00": "300.00",
    }
    for when, compensation in expected.items():
        on(client, when)
        [item] = owed(client, rahul)
        assert (item["kind"], item["amount"], item["txn_date"], item["tat_deadline"]) == (
            "failed_upi_merchant",
            "20000.00",
            "2026-12-09",
            "2026-12-14",
        )
        assert item["compensation_due"] == compensation, when
        assert item["rule"]["key"] == "upi_merchant_debited_not_confirmed"
        assert item["evidence"]["source_ref"].endswith(f"#{TXN_REF}")


def test_alerts_before_and_after_the_deadline(client: TestClient, rahul: dict[str, str]) -> None:
    on(client, "2026-12-09T20:00")
    [pending] = owed_alerts(client, rahul)
    assert (
        pending["title"] == "₹20,000 to Demo Multispeciality Hospital, Pune (synthetic) should be back by 14 Dec 2026"
    )
    on(client, "2026-12-15T09:00")
    [overdue] = owed_alerts(client, rahul)
    assert overdue["title"] == "₹20,000 refund is overdue — ₹100 compensation owed so far"
    assert overdue["severity"] == "high"
    for alert in (pending, overdue):
        assert_rupees_traced(alert["title"] + " " + alert["body"], alert["data"]["facts"])
        assert_english(alert["title"] + alert["body"])


def test_rerunning_the_job_does_not_duplicate(client: TestClient, rahul: dict[str, str], session: Session) -> None:
    on(client, "2026-12-15T09:00")
    on(client, "2026-12-15T10:00")
    assert session.execute(select(func.count()).select_from(MoneyOwed)).scalar_one() == 1
    assert len(owed_alerts(client, rahul)) == 1


def test_raise_a_dispute_then_paytm_reverses_it(client: TestClient, rahul: dict[str, str], session: Session) -> None:
    on(client, "2026-12-12T09:00")
    [item] = owed(client, rahul)
    early = client.post(f"/money-owed/{item['id']}/raise", json={}, headers=rahul)
    assert early.status_code == 409  # the bank still has until the 14th

    on(client, "2026-12-17T09:00")
    started = client.post(f"/money-owed/{item['id']}/raise", json={}, headers=rahul).json()
    assert started["status"] == "open" and started["approval"]["amounts"] == ["20000.00"]
    disputed = SoftDevice(client, rahul).approve(started["approval"])["result"]
    assert (disputed["status"], disputed["compensation_due"]) == ("disputed", "300.00")
    [action] = session.execute(select(Action)).scalars().all()
    assert action.tool == "paytm.raise_dispute"
    assert action.args_redacted["compensation_claimed"] == "300.00"
    case = client.get(f"/cases/{disputed['case_id']}", headers=rahul).json()
    assert_rupees_traced(" ".join(e["detail"] or "" for e in case["timeline"]), case["facts"])
    facts = {fact["key"]: fact for fact in case["facts"]}
    assert facts["tat_deadline"]["source"] == "config/rules/rbi_tat.yaml"
    assert facts["compensation_due"]["value"]["amount"] == "300.00"

    set_order_status(TXN_REF, "reversed", reversed_on=date(2026, 12, 18))
    on(client, "2026-12-19T09:00")
    [closed] = owed(client, rahul)
    assert (closed["status"], closed["resolved_on"], closed["compensation_due"]) == ("resolved", "2026-12-18", "400.00")
    assert owed_alerts(client, rahul) == []
    case = client.get(f"/cases/{disputed['case_id']}", headers=rahul).json()
    assert case["timeline"][-1]["title"] == "₹20,000 returned"


def test_a_reversal_credit_in_bank_data_also_closes_it(
    client: TestClient, rahul: dict[str, str], session: Session
) -> None:
    on(client, "2026-12-15T09:00")
    account = session.execute(
        select(Account)
        .join(AAConsent, Account.consent_id == AAConsent.id)
        .where(Account.masked_number == "XXXXXXXX4521", AAConsent.template == "cashflow_alerts")
    ).scalar_one()
    session.add(
        Transaction(
            account_id=account.id,
            txn_date=date(2026, 12, 16),
            amount=Decimal("20000.00"),
            type="CREDIT",
            mode="UPI",
            narration=f"UPI REV {TXN_REF}",
            source="aa:mock",
            source_ref="test:reversal",
            observed_at=utcnow(),
        )
    )
    session.commit()
    on(client, "2026-12-17T09:00")
    [closed] = owed(client, rahul)
    assert (closed["status"], closed["resolved_on"], closed["compensation_due"]) == ("resolved", "2026-12-16", "200.00")


def test_only_the_payer_can_raise(client: TestClient, rahul: dict[str, str]) -> None:
    on(client, "2026-12-17T09:00")
    [item] = owed(client, rahul)
    stranger = client.post(f"/money-owed/{item['id']}/raise", json={}, headers={"X-Saathi-User": str(uuid.uuid4())})
    assert stranger.status_code == 401
