"""Run the §13 Rahul demo end to end, offline, and check every figure the presenter will say.

    .venv/Scripts/python scripts/demo_run.py        (Windows)
    .venv/bin/python scripts/demo_run.py            (macOS/Linux)
    make demo

Everything runs in-process against a throwaway SQLite database with synthetic data and the mock partners, AA,
LLM and speech providers. Any network connection that is not to this machine is refused, so the run proves the
demo needs no internet. Each scene has a speaking-time budget; docs/DEMO_SCRIPT.md is the presenter's version.
"""

from __future__ import annotations

import ipaddress
import os
import socket
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
DEMO_LIMIT_SECONDS = 360
SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."
BABA_PHONE = "+910000000102"
FIXTURE_OTP = "123456"


class DemoMismatch(AssertionError):
    """A figure on screen differs from the script."""


class NetworkBlocked(OSError):
    pass


def expect(actual: Any, wanted: Any, what: str) -> None:
    if actual != wanted:
        raise DemoMismatch(f"{what}: expected {wanted!r}, got {actual!r}")


@dataclass
class Scene:
    title: str
    budget_seconds: int
    optional: bool = False
    shows: list[str] = field(default_factory=list)
    run_seconds: float = 0.0


def _is_local(host: Any) -> bool:
    if not isinstance(host, str):
        return True  # AF_UNIX paths and the like
    if host in ("localhost", ""):
        return True
    try:
        return ipaddress.ip_address(host.split("%")[0]).is_loopback
    except ValueError:
        return False


@contextmanager
def offline() -> Iterator[None]:
    """Refuse every connection and DNS lookup that is not to this machine."""
    real_connect, real_connect_ex = socket.socket.connect, socket.socket.connect_ex
    real_getaddrinfo, real_create = socket.getaddrinfo, socket.create_connection

    def guard(address: Any) -> None:
        host = address[0] if isinstance(address, tuple) else address
        if not _is_local(host):
            raise NetworkBlocked(f"the offline demo tried to reach {host}")

    def connect(self: socket.socket, address: Any) -> None:
        guard(address)
        real_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> int:
        guard(address)
        return real_connect_ex(self, address)

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        guard((host.decode() if isinstance(host, bytes) else host,))
        return real_getaddrinfo(host, *args, **kwargs)

    def create_connection(address: Any, *args: Any, **kwargs: Any) -> socket.socket:
        guard(address)
        return real_create(address, *args, **kwargs)

    patches = [
        (socket.socket, "connect", connect, real_connect),
        (socket.socket, "connect_ex", connect_ex, real_connect_ex),
        (socket, "getaddrinfo", getaddrinfo, real_getaddrinfo),
        (socket, "create_connection", create_connection, real_create),
    ]
    for owner, name, patched, _ in patches:
        setattr(owner, name, patched)
    try:
        yield
    finally:
        for owner, name, _, original in patches:
            setattr(owner, name, original)


def run_demo(client: Any, with_scam: bool = True, say: Callable[[str], None] = lambda _: None) -> list[Scene]:
    """Play the §13 demo through the API. `client` is a FastAPI TestClient (or anything with its interface)."""

    def ok(response: Any) -> Any:
        if response.status_code >= 300:
            raise DemoMismatch(
                f"{response.request.method} {response.request.url}: {response.status_code} {response.text}"
            )
        return response.json()

    def travel(at: str) -> None:
        ok(client.post("/dev/time-travel", params={"date": at, "freeze": "true"}))

    def alerts(who: dict[str, str], kind: str) -> list[dict[str, Any]]:
        return [a for a in ok(client.get("/alerts", headers=who)) if a["type"] == kind]

    scenes: list[Scene] = []

    @contextmanager
    def scene(title: str, budget: int, optional: bool = False) -> Iterator[Scene]:
        current = Scene(title, budget, optional)
        say(f"\n{title}  [{budget}s{' , optional' if optional else ''}]")
        started = time.perf_counter()
        yield current
        current.run_seconds = time.perf_counter() - started
        scenes.append(current)

    def show(current: Scene, line: str) -> None:
        current.shows.append(line)
        say(f"  - {line}")

    with scene("1. Wed 2 Dec, 7:30 PM: the EMI alert", 40) as s:
        travel("2026-12-02T19:30")
        users = ok(client.post("/dev/seed/rahul", params={"family_circle": "false"}))["users"]
        rahul, baba = {"X-Saathi-User": users["rahul"]}, {"X-Saathi-User": users["baba"]}
        ok(client.post("/dev/signals/run"))
        [emi] = alerts(rahul, "emi_bounce")
        expect(emi["title"], "EMI on 5th may bounce \u2014 move ₹4,400 from savings?", "EMI alert")
        expect(
            (emi["data"]["emi_amount"], emi["data"]["projected_balance"], emi["data"]["shortfall"]),
            ("14200.00", "9800.00", "4400.00"),
            "EMI figures",
        )
        show(s, emi["title"])
        [shock] = alerts(rahul, "bill_shock")
        expect(shock["title"], "Credit card bill of ₹38,000 is 1.6\u00d7 your usual ₹24,000", "bill shock")
        show(s, shock["title"])
        before = ok(client.get("/readiness", headers=rahul))
        expect(before["score"], 37, "readiness before the Family Circle")
        show(s, f"Readiness {before['score']}/100")

    with scene("2. Coverage gap on Baba's policy", 30) as s:
        [gap] = alerts(baba, "coverage_gap")
        expect(gap["title"], "Your policy: room-rent cap \u2014 consider a top-up", "Baba's coverage gap")
        expect(gap["data"]["flags"][0]["clause_ref"], "4.2", "clause")
        show(s, f"Baba sees: {gap['title']} (clause {gap['data']['flags'][0]['clause_ref']})")
        expect(alerts(rahul, "coverage_gap"), [], "Rahul cannot see Baba's policy yet")
        show(s, "Rahul sees nothing about Baba's policy: no Family Circle yet")

    with scene("3. Rahul sets up Baba's Family Circle", 45) as s:
        sent = ok(
            client.post(
                "/family/invites",
                headers=rahul,
                json={"owner_phone": BABA_PHONE, "relation": "son", "owner_alias": "Baba"},
            )
        )
        expect(sent["requested_scopes"], ["view_policy", "raise_claim", "track_case"], "requested scopes")
        accepted = ok(
            client.post(f"/family/invites/{sent['invite_id']}/accept", headers=baba, json={"otp": FIXTURE_OTP})
        )
        expect(accepted["status"], "active", "circle status")
        show(s, "Baba approves on his own phone with the OTP: view_policy, raise_claim, track_case for 365 days")
        ok(client.post("/dev/signals/run"))
        [rahuls_gap] = alerts(rahul, "coverage_gap")
        expect(rahuls_gap["title"], "Baba's policy: room-rent cap \u2014 consider a top-up", "Rahul's coverage gap")
        show(s, f"Rahul now sees: {rahuls_gap['title']}")
        after = ok(client.get("/readiness", headers=rahul))
        expect(after["score"], 62, "readiness with the Family Circle")
        show(s, f"Readiness {before['score']} -> {after['score']}/100; the two remaining fixes are listed")

    with scene("4. Wed 9 Dec, 2:10 AM: Family SOS for Baba", 55) as s:
        travel("2026-12-09T02:10")
        case = ok(client.post("/cases", headers=rahul, json={"text": SOS_TEXT, "acting_for_user_id": users["baba"]}))
        plan = case["plan"]
        expect(
            (plan["estimate"], plan["cashless_approved"], plan["pay_now"], plan["gap"]),
            ("160000.00", "110000.00", "20000.00", "30000.00"),
            "SOS plan",
        )
        expect(plan["recommended"], "Claim + ₹30K plan", "recommended option")
        show(s, "Estimate ₹1,60,000 · cashless ₹1,10,000 · Rahul pays now ₹20,000 · gap ₹30,000")
        show(s, f"Recommended: {plan['recommended']} ({plan['less_borrowed']})")

    with scene("5. Approve: say it, then biometrics", 30) as s:
        from core.approvals.softdevice import SoftDevice

        started = ok(
            client.post(
                f"/cases/{case['id']}/approve", headers=rahul, json={"option_id": plan["recommended_option_id"]}
            )
        )
        approval = started["approval"]
        expect(approval["amounts"], ["20000.00", "30000.00", "160000.00"], "amounts to confirm aloud")
        device = SoftDevice(client, rahul)
        wrong = device.confirm(approval, "haan approve 1,60,000, 20,000 aur 25,000")
        expect(wrong["matched"], False, "a wrong amount spoken is refused")
        approved = device.approve(wrong["approval"])["result"]
        expect(approved["status"], "actions_submitted", "case status")
        show(s, "Read-back, Key Fact Statement, then 'haan, approve' with the exact amounts, checked by code")
        show(s, "A mismatched amount is refused; the device key signs the exact intents; single-use tokens run them")
        babas = ok(client.get(f"/cases/{case['id']}", headers=baba))
        titles = [event["title"] for event in babas["timeline"]]
        expect(titles[0], "Rahul (son) raised a hospital SOS for Baba", "Baba's timeline")
        for wanted in ("Cashless request sent to the insurer", "Payment link ready", "Loan plan requested"):
            if wanted not in titles:
                raise DemoMismatch(f"Baba's timeline is missing {wanted!r}: {titles}")
        show(s, "Cashless request, ₹20,000 payment link and ₹30,000 plan submitted, each with an idempotency key")
        show(s, "Baba's phone shows every step, done by Rahul (son) on his behalf")

    with scene("6. +14 days, Wed 23 Dec: the appeal", 45) as s:
        travel("2026-12-23T10:00")
        letter = (REPO / "data" / "samples" / "settlement_letter_baba.txt").read_text(encoding="utf-8")
        appeal = ok(
            client.post("/appeals", headers=rahul, json={"letter_text": letter, "acting_for_user_id": users["baba"]})
        )
        expect((appeal["deducted_amount"], appeal["clause_refs"]), ("18000.00", ["4.2"]), "settlement letter")
        if "₹18,000" not in appeal["draft_rendered"] or "Clause 4.2" not in appeal["draft_rendered"]:
            raise DemoMismatch("the appeal draft lost its cited figures")
        show(s, "₹18,000 deducted for room category; the hospital record says the requested room was unavailable")
        show(s, f"Cited appeal drafted with {len(appeal['citations'])} sources; nothing is sent until Rahul approves")

    with scene("7. Money owed: the failed ₹20,000 UPI payment", 30) as s:
        ok(client.post("/dev/signals/run"))
        [owed] = ok(client.get("/money-owed", headers=rahul))
        expect((owed["amount"], owed["tat_deadline"]), ("20000.00", "2026-12-14"), "money owed")
        expect(owed["compensation_due"], "900.00", "RBI compensation at ₹100/day from 15 Dec")
        show(s, "₹20,000 should have been back by 14 Dec; ₹900 compensation owed so far (₹100/day)")

    if with_scam:
        with scene("8. Sat 26 Dec, 1:30 AM: Scam SOS (optional)", 40, optional=True) as s:
            travel("2026-12-26T01:30")
            suspicious = ok(client.get("/fraud/suspicious", headers=rahul))
            expect(suspicious["flagged_total"], "24997.00", "flagged scam payments")
            started = ok(client.post("/fraud/sos", headers=rahul, json={}))
            result = device.approve(started["approval"])["result"] if started["approval"] else started
            states = {
                block["masked_number"]: {outcome["state"] for outcome in block["outcomes"]}
                for block in result["blocks"]
            }
            expect(states.get("XXXXXXXX4521"), {"not_blocked"}, "salary bank honesty")
            expect(states.get("XXXXXXXX7710"), {"blocked"}, "savings bank block")
            show(s, "3 payments totalling ₹24,997 flagged")
            show(s, "UPI and debit card on XXXXXXXX7710 blocked, confirmed by the savings bank's API")
            show(s, "Salary bank says NOT blocked, with the steps to call them, and the 1930 report is drafted")

    with scene("9. Consent dashboard: revoke and delete", 35) as s:
        consents = ok(client.get("/aa/consents", headers=rahul))
        cashflow = next(c for c in consents if c["template"] == "cashflow_alerts")
        revoked = ok(client.post(f"/aa/consents/{cashflow['id']}/revoke", headers=rahul))
        expect(revoked["consent"]["status"], "REVOKED", "consent status")
        expect(set(revoked["consent"]["data_held"].values()), {0}, "data held after revoke")
        deleted = revoked["deleted"]
        show(s, f"Revoked; deleted {deleted['transactions']} transactions and {deleted['accounts']} accounts")
        audit = ok(client.get("/dev/audit/verify"))
        expect(audit["ok"], True, "audit chain")
        show(s, f"Audit chain verified: {audit['checked']} hash-chained entries")

    return scenes


def main() -> int:
    workdir = Path(tempfile.mkdtemp(prefix="saathi-demo-"))
    os.environ.update(
        {
            "SAATHI_ENV": "dev",
            "DATABASE_URL": f"sqlite:///{(workdir / 'saathi.sqlite3').as_posix()}",
            "SAATHI_OBJECT_STORE_DIR": str(workdir / "objects"),
            "AA_PROVIDER": "mock",
            "MOCK_AA_DELIVER_WEBHOOKS": "false",
            "SIGNALS_SCHEDULER_ENABLED": "false",
            "SAATHI_OPENAI_API_KEY": "",
            "SPEECH_PROVIDER": "mock",
            "SARVAM_API_KEY": "",
            "OTEL_EXPORTER_OTLP_ENDPOINT": "",
            "SENTRY_DSN": "",
            "LOG_LEVEL": "WARNING",
        }
    )
    sys.path[:0] = [str(REPO), str(REPO / "services")]

    from alembic import command
    from alembic.config import Config
    from fastapi.testclient import TestClient

    from saathi_api.main import create_app

    started = time.perf_counter()
    with offline():
        config = Config(str(REPO / "alembic.ini"))
        config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
        config.attributes["configure_logger"] = False
        command.upgrade(config, "head")
        with TestClient(create_app()) as client:
            try:
                scenes = run_demo(client, with_scam="--no-scam" not in sys.argv, say=print)
            except DemoMismatch as error:
                print(f"\nDEMO MISMATCH: {error}")
                return 1
    elapsed = time.perf_counter() - started
    spoken = sum(s.budget_seconds for s in scenes)
    core = sum(s.budget_seconds for s in scenes if not s.optional)
    print(f"\nAll figures match. Automated run: {elapsed:.1f}s, offline.")
    print(f"Presenter time: {core // 60}:{core % 60:02d} core, {spoken // 60}:{spoken % 60:02d} with optional scenes")
    if spoken > DEMO_LIMIT_SECONDS or elapsed > DEMO_LIMIT_SECONDS:
        print(f"Over the {DEMO_LIMIT_SECONDS // 60}-minute limit.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
