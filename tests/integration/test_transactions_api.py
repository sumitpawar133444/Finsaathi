"""C4 over HTTP: the transaction list, "fix this / fix similar", learned rules applied to past and future uploads,
deleting a rule reverts only what it changed, the category chips, and export / account deletion."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from core.consent.service import ingest_fi_data
from core.fixtures.rahul_scenario import load_scenario
from core.storage.objects import get_object_store
from db.models import AAConsent, AuditLog, StatementImport, Transaction, UserCategoryRule
from integrations.aa.mock import fixture_fi_data
from saathi_api.seed.rahul import AA_SOURCE

FIXTURES = REPO_ROOT / "data" / "fixtures" / "statements"


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def upload(client: TestClient, who: dict[str, str], name: str) -> dict[str, Any]:
    response = client.post(
        "/imports",
        headers=who,
        files={"file": (name, (FIXTURES / name).read_bytes(), "text/csv")},
        data={"agree": "true"},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def txns(client: TestClient, who: dict[str, str], **params: Any) -> dict[str, Any]:
    response = client.get("/transactions", headers=who, params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def find(client: TestClient, who: dict[str, str], text: str) -> list[dict[str, Any]]:
    return list(txns(client, who, q=text, page_size=200)["items"])


# --- the list -----------------------------------------------------------------------------------------------------


def test_the_list_pages_filters_and_searches(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    baba = people["baba"]
    assert txns(client, baba)["total"] == 0, "nothing without an upload or the insights consent"
    body = upload(client, baba, "sbi_statement.csv")
    first = txns(client, baba, page_size=5)
    assert (first["total"], len(first["items"]), first["has_more"]) == (19, 5, True)
    dates = [item["date"] for item in txns(client, baba, page_size=200)["items"]]
    assert dates == sorted(dates, reverse=True)
    last = txns(client, baba, page_size=5, page=4)
    assert (len(last["items"]), last["has_more"]) == (4, False)
    item = first["items"][0]
    assert item["source"] == "statement_csv" and item["source_ref"].startswith(f"imports/{body['id']}#row=")
    assert item["account"]["source"] == "statement" and item["category_source"] in ("rules", "fallback")
    assert txns(client, baba, category="rent")["total"] == 3
    assert txns(client, baba, q="freshmenu")["total"] == 3
    assert txns(client, baba, **{"from": "2026-10-01", "to": "2026-10-31"})["total"] == 6
    assert txns(client, baba, import_id=body["id"])["total"] == 19
    assert (
        client.get("/transactions", headers=baba, params={"from": "2026-11-01", "to": "2026-10-01"}).status_code == 422
    )


def test_aa_transactions_are_listed_only_under_the_insights_consent(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    body = txns(client, rahul, page_size=200)
    assert body["total"] > 100
    consents = {item["account"]["id"] for item in body["items"]}
    # Rahul's two bank accounts are held once per consent; the list shows only the insights consent's copy.
    assert len(consents) == 2
    assert all(item["account"]["source"] == "aa" for item in body["items"])


# --- learning from a correction -----------------------------------------------------------------------------------


def test_fix_similar_learns_a_rule_for_past_and_future_uploads(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    upload(client, baba, "sbi_statement.csv")
    freshmenu = find(client, baba, "freshmenu")
    assert {item["category"] for item in freshmenu} == {"other"}
    target = freshmenu[0]

    preview = client.get(f"/transactions/{target['id']}/similar", headers=baba, params={"category": "dining"})
    assert preview.status_code == 200, preview.text
    shown = preview.json()
    assert shown["rule"] == {
        "match_kind": "upi_handle",
        "match_value": "freshmenu@ybl",
        "txn_type": "DEBIT",
        "amount_min": None,
        "amount_max": None,
    }
    assert (shown["count"], shown["would_change"], len(shown["sample"])) == (2, 2, 2)
    assert txns(client, baba, category="dining")["total"] == 0, "a preview changes nothing"

    response = client.patch(
        f"/transactions/{target['id']}", headers=baba, json={"category": "dining", "apply_to": "similar"}
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert (result["updated"], result["updated_all_copies"]) == (2, 2)
    assert result["transaction"]["category_source"] == "user"
    rule = result["rule"]
    assert (rule["category"], rule["hits"], rule["match_value"]) == ("dining", 2, "freshmenu@ybl")
    after = {item["id"]: item for item in find(client, baba, "freshmenu")}
    assert {item["category"] for item in after.values()} == {"dining"}
    learned = [item for item in after.values() if item["id"] != target["id"]]
    assert {(item["category_source"], item["category_rule_id"]) for item in learned} == {("learned", rule["id"])}

    # The next upload of the same merchant is right the first time.
    upload(client, baba, "kotak_statement.csv")
    kotak = [item for item in find(client, baba, "freshmenu") if item["account"]["bank"] == "Kotak Mahindra Bank"]
    assert [(item["category"], item["category_source"]) for item in kotak] == [("dining", "learned")]
    rules = client.get("/category-rules", headers=baba).json()
    assert [(r["id"], r["hits"], r["transactions_now"]) for r in rules] == [(rule["id"], 3, 3)]
    chips = client.get("/categories", headers=baba).json()
    assert {"id": "dining", "label": {"en": "Dining", "hi": "Dining", "mr": "Dining"}, "source": "user"} in chips
    assert next(c for c in chips if c["id"] == "food")["label"]["hi"] == "खाना और रेस्टोरेंट"

    session.expire_all()
    actions = [
        a for a in session.execute(select(AuditLog.action)).scalars() if a.startswith(("category_rule", "transaction."))
    ]
    assert actions == ["transaction.category_changed", "category_rule.created", "category_rule.applied"]


def test_deleting_a_rule_reverts_only_what_it_changed(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    upload(client, baba, "sbi_statement.csv")
    swiggy = find(client, baba, "swiggy")
    assert {item["category"] for item in swiggy} == {"food"}
    learned = client.patch(
        f"/transactions/{swiggy[0]['id']}", headers=baba, json={"category": "dining", "apply_to": "similar"}
    ).json()
    # The user then fixes one of the learned ones by hand.
    client.patch(f"/transactions/{swiggy[1]['id']}", headers=baba, json={"category": "groceries", "apply_to": "this"})
    freshmenu = find(client, baba, "freshmenu")
    client.patch(
        f"/transactions/{freshmenu[0]['id']}", headers=baba, json={"category": "dining", "apply_to": "similar"}
    )

    response = client.delete(f"/category-rules/{learned['rule']['id']}", headers=baba)
    assert response.status_code == 200, response.text
    assert response.json()["reverted"] == 1, "only the Swiggy row the rule still owned"
    by_id = {item["id"]: item for item in find(client, baba, "swiggy")}
    assert (by_id[swiggy[0]["id"]]["category"], by_id[swiggy[0]["id"]]["category_source"]) == ("dining", "user")
    assert (by_id[swiggy[1]["id"]]["category"], by_id[swiggy[1]["id"]]["category_source"]) == ("groceries", "user")
    assert (by_id[swiggy[2]["id"]]["category"], by_id[swiggy[2]["id"]]["category_source"]) == ("food", "rules")
    assert {item["category"] for item in find(client, baba, "freshmenu")} == {"dining"}, "other rules untouched"
    assert [r["match_value"] for r in client.get("/category-rules", headers=baba).json()] == ["freshmenu@ybl"]
    assert client.delete(f"/category-rules/{learned['rule']['id']}", headers=baba).status_code == 404
    session.expire_all()
    rule = session.get(UserCategoryRule, uuid.UUID(learned["rule"]["id"]))
    assert rule is not None and rule.disabled_at is not None
    assert session.execute(select(AuditLog).where(AuditLog.action == "category_rule.deleted")).scalar_one()


def test_a_newer_correction_replaces_the_older_rule(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    baba = people["baba"]
    upload(client, baba, "sbi_statement.csv")
    swiggy = find(client, baba, "swiggy")
    client.patch(f"/transactions/{swiggy[0]['id']}", headers=baba, json={"category": "dining", "apply_to": "similar"})
    client.patch(f"/transactions/{swiggy[1]['id']}", headers=baba, json={"category": "takeaway", "apply_to": "similar"})
    rules = client.get("/category-rules", headers=baba).json()
    assert [(r["category"], r["transactions_now"]) for r in rules] == [("takeaway", 1)]
    categories = {item["id"]: item["category"] for item in find(client, baba, "swiggy")}
    assert categories == {swiggy[0]["id"]: "dining", swiggy[1]["id"]: "takeaway", swiggy[2]["id"]: "takeaway"}


def test_fixes_are_checked(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    baba = people["baba"]
    upload(client, baba, "sbi_statement.csv")
    target = find(client, baba, "swiggy")[0]
    bad = client.patch(f"/transactions/{target['id']}", headers=baba, json={"category": "Not A Category!"})
    assert bad.status_code == 422
    assert (
        client.patch(f"/transactions/{target['id']}", headers=people["rahul"], json={"category": "food"}).status_code
        == 404
    )
    assert client.get(f"/transactions/{target['id']}/similar", headers=people["rahul"]).status_code == 404
    band = client.get(
        f"/transactions/{target['id']}/similar", headers=baba, params={"amount_min": 500, "amount_max": 100}
    )
    assert band.status_code == 422
    narrow = client.get(
        f"/transactions/{target['id']}/similar", headers=baba, params={"amount_min": 400, "amount_max": 500}
    ).json()
    assert narrow["rule"]["amount_min"] == "400" and narrow["count"] <= 2


def test_learned_rules_also_apply_when_aa_data_is_fetched_again(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    items = txns(client, rahul, page_size=200)["items"]
    target = next(item for item in items if item["category"] == "food")
    result = client.patch(
        f"/transactions/{target['id']}", headers=rahul, json={"category": "dining", "apply_to": "similar"}
    ).json()
    assert result["updated"] >= 1 and result["updated_all_copies"] >= result["updated"]

    session.expire_all()
    consent = session.execute(
        select(AAConsent).where(
            AAConsent.user_id == uuid.UUID(rahul["X-Saathi-User"]), AAConsent.template == "insights"
        )
    ).scalar_one()
    scenario = load_scenario()
    spec = next(s for s in scenario.aa_consents if s.template == "insights")
    fi = fixture_fi_data(
        scenario,
        scenario.users[spec.user].phone,
        tuple(spec.fi_types),
        spec.data_range_from,
        spec.data_range_to,
        tuple(spec.consent_types),
    )
    ingest_fi_data(session, consent, fi, fetched_at=spec.fetched_at, source=AA_SOURCE)
    session.commit()
    refetched = [
        item for item in txns(client, rahul, page_size=200)["items"] if item["category_rule_id"] == result["rule"]["id"]
    ]
    assert refetched and {item["category"] for item in refetched} == {"dining"}


# --- export and account deletion ----------------------------------------------------------------------------------


def test_export_and_deletion_cover_uploads_and_rules(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    body = upload(client, rahul, "hdfc_statement.csv")
    zomato = find(client, rahul, "zomato")
    statement_zomato = next(item for item in zomato if item["import_id"])
    client.patch(
        f"/transactions/{statement_zomato['id']}", headers=rahul, json={"category": "dining", "apply_to": "similar"}
    )

    exported = client.get("/me/export", headers=rahul).json()
    [statement] = exported["statement_imports"]
    assert (statement["id"], statement["transactions"], statement["bank"]) == (body["id"], 15, "HDFC Bank")
    assert statement["rows"] == {"parsed": 15, "added": 15, "duplicate": 0, "unreadable": 1}
    [rule] = exported["category_rules"]
    assert (rule["category"], rule["match_kind"]) == ("dining", "upi_handle")
    assert {c["purpose"] for c in exported["other_consents"]} == {"credit_report", "statement_import"}

    session.expire_all()
    key = session.get(StatementImport, uuid.UUID(body["id"])).storage_key  # type: ignore[union-attr]
    assert client.post("/me/delete/code", headers=rahul).status_code == 202
    response = client.request("DELETE", "/me", headers=rahul, json={"code": "123456"})
    assert response.status_code == 200, response.text
    assert (response.json()["imports_deleted"], response.json()["category_rules_deleted"]) == (1, 1)
    session.expire_all()
    rahul_id = uuid.UUID(rahul["X-Saathi-User"])
    for model in (StatementImport, UserCategoryRule):
        assert session.execute(select(model).where(model.user_id == rahul_id)).first() is None, model.__name__
    assert session.execute(select(Transaction).where(Transaction.import_id == uuid.UUID(body["id"]))).first() is None
    assert not (get_object_store()._root / key).exists()  # type: ignore[attr-defined]
