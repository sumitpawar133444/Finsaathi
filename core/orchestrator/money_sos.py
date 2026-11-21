"""Money SOS for a hospital emergency (spec §6.9), for yourself or a Family Circle owner (§6.3).

All figures come from gateway tools and core.decision; every one is stored as a case fact with its source.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.decision.loans import loan_cost
from core.decision.money_sos import affordability, gap, pay_now, pay_now_unlinked, sos_rules
from core.decision.options import Guardrail, OptionDraft, OptionMetrics, ScoredOption, score_options
from core.family.service import actor_label, scopes_for
from core.gateway.audit import append_audit
from core.gateway.gateway import CallContext, GatewayDenied, ToolGateway
from core.gateway.tools import ToolEvidence, ToolResult
from core.money import format_inr, format_short
from core.orchestrator.common import add_timeline, owner_name, record_approval, record_fact, require_family_scopes
from core.orchestrator.playbooks import load_playbooks
from db.models import Case, CaseFact, CaseOption, TimelineEvent, User

ENGINE = "core.decision.money_sos"
SOS_PLAYBOOK = "family_hospital_sos"


class SosError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


# --- open -----------------------------------------------------------------------------------------------------


def open_sos(
    session: Session, gateway: ToolGateway, *, actor: User, text: str, acting_for_user_id: uuid.UUID | None = None
) -> Case:
    playbook = load_playbooks()[SOS_PLAYBOOK]
    if not playbook.matches(text):
        raise SosError("Saathi 2.0 can plan hospital emergencies so far; this request needs the v1 app.", 422)
    owner = actor
    if acting_for_user_id is not None and acting_for_user_id != actor.id:
        if playbook.acting_for != "allowed":
            raise SosError(f"{playbook.title} cannot be raised for someone else.", 422)
        found = session.get(User, acting_for_user_id)
        if found is None:
            raise SosError("That person was not found.", 404)
        owner = found
        require_family_scopes(session, actor, owner, playbook)

    case = Case(
        id=uuid.uuid4(),
        user_id=actor.id,
        acting_for_user_id=owner.id if owner.id != actor.id else None,
        playbook=playbook.playbook,
        status="planning",
        urgency="high",
    )
    session.add(case)
    session.flush()
    for_whom = owner_name(session, actor.id, owner)
    who = actor_label(session, actor.id, owner.id) if owner.id != actor.id else "You"
    case.summary = "Hospital emergency" + (f" for {for_whom}" if owner.id != actor.id else "")
    add_timeline(
        session,
        case,
        "sos_raised",
        f"{who} raised a hospital SOS" + (f" for {for_whom}" if owner.id != actor.id else ""),
    )
    append_audit(
        session,
        action="case.opened",
        actor_user_id=actor.id,
        on_behalf_of_user_id=case.acting_for_user_id,
        case_id=case.id,
        payload={"playbook": playbook.playbook},
    )

    ctx = CallContext(session, actor, case, playbook.allowed_tools, purposes=playbook.purposes)
    plan = _plan(session, gateway, ctx, actor, owner)
    case.status = "awaiting_approval"
    add_timeline(
        session,
        case,
        "plan_ready",
        "Plan ready",
        f"Cover {format_inr(plan['cover'])} · pay now {format_inr(plan['pay_now'])} · gap {format_inr(plan['gap'])}",
    )
    session.flush()
    return case


def _plan(session: Session, gateway: ToolGateway, ctx: CallContext, actor: User, owner: User) -> dict[str, Decimal]:
    case = ctx.case
    assert case is not None
    rules = sos_rules()
    policy = gateway.invoke("insurer.get_policy", {}, ctx)
    estimate_result = gateway.invoke("provider.get_estimate", {}, ctx)
    if not estimate_result.data.get("found"):
        raise SosError(f"No current hospital admission was found for {owner_name(session, actor.id, owner)}.", 404)
    estimate = Decimal(estimate_result.data["estimate"])
    coverage = gateway.invoke("insurer.get_coverage", {"estimate": str(estimate)}, ctx)
    cover = Decimal(coverage.data["approved_amount"])
    cash = _cash_position(gateway, ctx, rules.obligations_window_days)
    if cash is None:
        paying = pay_now_unlinked()
        add_timeline(
            session,
            case,
            "accounts_not_linked",
            "No bank account linked",
            "Saathi assumed nothing is paid now. Link accounts to include your savings.",
        )
    else:
        liquid, obligations = Decimal(cash.data["liquid_balance"]), Decimal(cash.data["obligations_total"])
        paying = pay_now(liquid, obligations, rules.safety_buffer, actor.pay_now_cap)
    shortfall = gap(estimate, cover, paying.amount)
    amounts = [str(shortfall), str(estimate)] if shortfall > 0 else [str(estimate)]
    offers = gateway.invoke("lender.get_offers", {"amounts": amounts}, ctx)

    now = utcnow()
    facts = {
        "estimate": _fact(
            session,
            case,
            "estimate",
            estimate,
            estimate_result.evidence,
            {"hospital": estimate_result.data["hospital"], "procedure": estimate_result.data["procedure"]},
        ),
        "cashless_approved": _fact(
            session,
            case,
            "cashless_approved",
            cover,
            coverage.evidence,
            {"preauth_ref": coverage.data.get("preauth_ref")},
        ),
        "safety_buffer": _fact(
            session,
            case,
            "safety_buffer",
            rules.safety_buffer,
            ToolEvidence("config/rules/money_sos.yaml", "safety_buffer", now),
        ),
        "pay_now": _fact(
            session,
            case,
            "pay_now",
            paying.amount,
            ToolEvidence(ENGINE, paying.formula, now),
            {"uncapped": str(paying.uncapped), "capped_by_preference": paying.capped_by_preference},
        ),
        "gap": _fact(
            session, case, "gap", shortfall, ToolEvidence(ENGINE, "max(0, estimate - cashless_approved - pay_now)", now)
        ),
    }
    if cash is not None:
        facts["liquid_balance"] = _fact(
            session,
            case,
            "liquid_balance",
            Decimal(cash.data["liquid_balance"]),
            cash.evidence,
            {"accounts": cash.data["accounts"]},
        )
        facts["obligations_next_14_days"] = _fact(
            session,
            case,
            "obligations_next_14_days",
            Decimal(cash.data["obligations_total"]),
            cash.evidence,
            {"window": cash.data["window"], "items": cash.data["obligations"]},
        )
    if actor.pay_now_cap is not None and cash is not None:
        facts["pay_now_cap"] = _fact(
            session,
            case,
            "pay_now_cap",
            actor.pay_now_cap,
            ToolEvidence("user_preference", f"users.pay_now_cap:{actor.id}", now),
        )
    if policy.data.get("found"):
        facts["sum_insured"] = _fact(
            session,
            case,
            "sum_insured",
            Decimal(policy.data["sum_insured"]),
            policy.evidence,
            {"insurer": policy.data["insurer"]},
        )
    drafts = _options(
        session,
        case,
        offers,
        facts,
        estimate=estimate,
        cover=cover,
        paying=paying.amount,
        shortfall=shortfall,
        inflow=Decimal(cash.data["monthly_inflow"]) if cash else None,
        existing_emis=Decimal(cash.data["existing_emis"]) if cash else None,
        hospital=estimate_result.data["hospital"],
        preauth_ref=coverage.data.get("preauth_ref") or "",
    )
    for option in score_options(drafts):
        _store_option(session, case, option)
    return {"cover": cover, "pay_now": paying.amount, "gap": shortfall}


def _cash_position(gateway: ToolGateway, ctx: CallContext, window_days: int) -> ToolResult | None:
    """The acting user's balances and bills, or None when they have not linked a bank account for Money SOS. The
    gateway refuses (and audits) the read, so no data is fetched without consent (AGENTS rule 4)."""
    try:
        return gateway.invoke("aa.fetch_fi_data", {"window_days": window_days}, ctx)
    except GatewayDenied as denied:
        if denied.code != "consent_required":
            raise
        return None


def _affordability_check(emi: Decimal, inflow: Decimal | None, existing_emis: Decimal | None) -> Guardrail:
    if inflow is None or existing_emis is None:
        return Guardrail(
            "affordability",
            False,
            "Not checked: link a bank account so Saathi can check this EMI fits your income.",
            blocking=False,
        )
    fits = affordability(emi, inflow, existing_emis, sos_rules().affordability_cap)
    return Guardrail(
        "affordability", fits.affordable, f"EMI {format_inr(emi)} against a limit of {format_inr(fits.max_new_emi)}."
    )


def _fact(
    session: Session, case: Case, key: str, amount: Decimal, evidence: ToolEvidence, extra: dict[str, Any] | None = None
) -> CaseFact:
    return record_fact(
        session, case, key, {"amount": _money(amount), "text": format_inr(amount), **(extra or {})}, evidence
    )


def _options(
    session: Session,
    case: Case,
    offers: ToolResult,
    facts: dict[str, CaseFact],
    *,
    estimate: Decimal,
    cover: Decimal,
    paying: Decimal,
    shortfall: Decimal,
    inflow: Decimal | None,
    existing_emis: Decimal | None,
    hospital: str,
    preauth_ref: str,
) -> list[OptionDraft]:
    refs = {key: str(fact.id) for key, fact in facts.items()}
    base = {"hospital": hospital, "estimate": _money(estimate), "preauth_ref": preauth_ref, "pay_now": _money(paying)}
    claim_writes = ("insurer.submit_cashless_request", *(("paytm.create_link",) if paying > 0 else ()))
    gap_funded = Guardrail(
        "gap_funded",
        shortfall == 0,
        "Nothing left to fund." if shortfall == 0 else f"{format_inr(shortfall)} still needs funding.",
    )
    drafts = [
        OptionDraft(
            "claim_only",
            "Claim only",
            "Use the cashless claim and pay your share; nothing borrowed.",
            OptionMetrics(
                extra_cost=Decimal(0),
                risk="low" if shortfall == 0 else "high",
                time_to_funds_days=0,
                effort_steps=len(claim_writes),
            ),
            (gap_funded,),
            claim_writes,
            base,
            (refs["cashless_approved"], refs["gap"]),
        ),
        OptionDraft(
            "redeem_investments",
            "Redeem investments",
            "Sell mutual fund units to cover the gap.",
            OptionMetrics(extra_cost=Decimal(0), risk="medium", time_to_funds_days=3, effort_steps=3),
            (Guardrail("investments_linked", False, "No linked investments to redeem."),),
            (),
            {**base, "note": "Redemptions can carry exit loads and capital-gains tax. This is not advice."},
        ),
        OptionDraft(
            "pay_later",
            "Pay the hospital later",
            "Ask the hospital to wait for the reimbursement.",
            OptionMetrics(extra_cost=Decimal(0), risk="high", time_to_funds_days=0, effort_steps=1),
            (Guardrail("hospital_accepts_later", False, "The hospital needs the deposit before surgery."),),
            (),
            base,
        ),
    ]
    by_kind = {(offer["kind"], Decimal(offer["for_amount"])): offer for offer in offers.data["offers"]}
    gap_offer = by_kind.get(("exact_gap", shortfall)) if shortfall > 0 else None
    full_offer = by_kind.get(("personal", estimate))
    if gap_offer:
        cost = loan_cost(
            shortfall, Decimal(gap_offer["annual_rate_pct"]), int(gap_offer["months"]), Decimal(gap_offer["fee_pct"])
        )
        less = estimate - shortfall
        less_fact = _fact(
            session, case, "less_borrowed", less, ToolEvidence(ENGINE, "estimate - gap", facts["gap"].observed_at)
        )
        drafts.append(
            OptionDraft(
                "claim_plus_plan",
                f"Claim + {format_short(shortfall)} plan",
                f"Cashless covers {format_inr(cover)}, you pay {format_inr(paying)} now, and a "
                f"{gap_offer['months']}-month plan covers the {format_inr(shortfall)} gap.",
                OptionMetrics(
                    extra_cost=cost.extra_cost,
                    risk="low",
                    time_to_funds_days=int(gap_offer["disbursal_days"]),
                    effort_steps=len(claim_writes) + 1,
                ),
                (_affordability_check(cost.emi, inflow, existing_emis),),
                (*claim_writes, "lender.create_plan"),
                {
                    **base,
                    **_loan_data(gap_offer, cost, offers.evidence),
                    "less_borrowed": _money(less),
                    "less_borrowed_text": f"{format_short(less)} less borrowed than a full loan",
                },
                (refs["estimate"], refs["cashless_approved"], refs["pay_now"], refs["gap"], str(less_fact.id)),
            )
        )
    if full_offer:
        cost = loan_cost(
            estimate, Decimal(full_offer["annual_rate_pct"]), int(full_offer["months"]), Decimal(full_offer["fee_pct"])
        )
        drafts.append(
            OptionDraft(
                "full_loan",
                f"Loan for the full {format_short(estimate)}",
                f"Borrow the whole {format_inr(estimate)} and repay once the claim settles.",
                OptionMetrics(
                    extra_cost=cost.extra_cost,
                    risk="medium",
                    time_to_funds_days=int(full_offer["disbursal_days"]),
                    effort_steps=2,
                ),
                (_affordability_check(cost.emi, inflow, existing_emis),),
                ("lender.create_plan",),
                {**base, **_loan_data(full_offer, cost, offers.evidence)},
                (refs["estimate"],),
            )
        )
    return drafts


def _money(amount: Decimal) -> str:
    return str(amount.quantize(Decimal("0.01")))


def _loan_data(offer: dict[str, Any], cost: Any, evidence: ToolEvidence) -> dict[str, Any]:
    return {
        "offer_id": offer["offer_id"],
        "product": offer["product"],
        "amount": _money(cost.principal),
        "annual_rate_pct": offer["annual_rate_pct"],
        "months": cost.months,
        "emi": _money(cost.emi),
        "total_interest": _money(cost.total_interest),
        "processing_fee": _money(cost.processing_fee),
        "extra_cost": _money(cost.extra_cost),
        "disburse_to": offer["disburse_to"],
        "offer_evidence": evidence.as_dict(),
    }


def _store_option(session: Session, case: Case, option: ScoredOption) -> None:
    draft = option.draft
    session.add(
        CaseOption(
            case_id=case.id,
            label=draft.label,
            score=option.total,
            components={
                "key": draft.key,
                "summary": draft.summary,
                "feasible": option.feasible,
                "recommended": option.recommended,
                "scores": {k: str(v) for k, v in option.components.items()},
                "metrics": draft.metrics.model_dump(mode="json"),
                "writes": list(draft.writes),
                "data": draft.data,
                "guardrails": [
                    {"rule": g.rule, "passed": g.passed, "detail": g.detail, "blocking": g.blocking}
                    for g in draft.guardrails
                ],
            },
            flags=[g.rule for g in draft.guardrails if not g.passed],
            evidence_refs=list(draft.evidence_refs),
        )
    )


# --- approve --------------------------------------------------------------------------------------------------


def approve(
    session: Session, gateway: ToolGateway, *, actor: User, case_id: uuid.UUID, option_id: uuid.UUID, method: str
) -> Case:
    case = session.get(Case, case_id)
    if case is None or case.user_id != actor.id:
        raise SosError("Only the person who raised this SOS can approve its plan.", 404)
    option = session.get(CaseOption, option_id)
    if option is None or option.case_id != case.id:
        raise SosError("Option not found.", 404)
    if not option.components.get("feasible"):
        raise SosError(f"{option.label} cannot be carried out: " + ", ".join(option.flags), 409)
    playbook = load_playbooks()[case.playbook]
    approval = record_approval(session, case, option, actor, method)
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else actor
    assert owner is not None
    who = actor_label(session, actor.id, owner.id) if owner.id != actor.id else "You"
    add_timeline(session, case, "approved", f"{who} approved: {option.label}", f"Approved by {method}")
    ctx = CallContext(session, actor, case, playbook.allowed_tools, approval=approval, purposes=playbook.purposes)
    data = option.components["data"]
    for tool in option.components["writes"]:
        result = gateway.invoke(
            tool, _write_args(tool, data), replace(ctx, idempotency_key=f"{case.id}:{option.id}:{tool}")
        )
        title, detail = _action_text(tool, data, result)
        on_behalf = f" for {owner_name(session, actor.id, owner)}" if owner.id != actor.id else ""
        add_timeline(session, case, f"action:{tool}", title, f"{who}{on_behalf} · {detail}")
    case.status = "actions_submitted"
    session.flush()
    return case


def _write_args(tool: str, data: dict[str, Any]) -> dict[str, Any]:
    if tool == "insurer.submit_cashless_request":
        return {"hospital": data["hospital"], "amount": data["estimate"], "preauth_ref": data["preauth_ref"]}
    if tool == "paytm.create_link":
        return {"amount": data["pay_now"], "payee": "hospital", "purpose": "Hospital deposit: your share"}
    if tool == "lender.create_plan":
        return {"offer_id": data["offer_id"], "amount": data["amount"], "disburse_to": data["disburse_to"]}
    raise SosError(f"No arguments are defined for {tool}.", 500)


def _action_text(tool: str, data: dict[str, Any], result: ToolResult) -> tuple[str, str]:
    reference = result.data.get("reference", "")
    if tool == "insurer.submit_cashless_request":
        return "Cashless request sent to the insurer", f"{format_inr(Decimal(data['estimate']))} · ref {reference}"
    if tool == "paytm.create_link":
        return "Payment link ready", f"{format_inr(Decimal(data['pay_now']))} to the hospital · ref {reference}"
    return "Loan plan requested", f"{format_inr(Decimal(data['amount']))} · ref {reference}"


# --- read -----------------------------------------------------------------------------------------------------


def can_view(session: Session, viewer: User, case: Case) -> bool:
    """The person who raised it, the person it is for, and members holding track_case over that person."""
    if viewer.id in (case.user_id, case.acting_for_user_id):
        return True
    owner_id = case.acting_for_user_id or case.user_id
    return "track_case" in scopes_for(session, viewer.id, owner_id)


def visible_cases(session: Session, viewer: User) -> list[Case]:
    cases = session.execute(select(Case).order_by(Case.created_at.desc())).scalars().all()
    return [case for case in cases if can_view(session, viewer, case)]


def case_view(session: Session, case: Case, viewer: User) -> dict[str, Any]:
    facts = session.execute(select(CaseFact).where(CaseFact.case_id == case.id)).scalars().all()
    options = session.execute(select(CaseOption).where(CaseOption.case_id == case.id)).scalars().all()
    events = (
        session.execute(
            select(TimelineEvent)
            .where(TimelineEvent.case_id == case.id)
            .order_by(TimelineEvent.at, TimelineEvent.created_at)
        )
        .scalars()
        .all()
    )
    by_key = {fact.key: fact for fact in facts}

    def amount(key: str) -> str | None:
        return by_key[key].value["amount"] if key in by_key else None

    ranked = sorted(options, key=lambda o: (not o.components.get("feasible"), -o.score, o.label))
    recommended = next((o for o in ranked if o.components.get("recommended")), None)
    raised_by = session.get(User, case.user_id)
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else raised_by
    return {
        "id": case.id,
        "playbook": case.playbook,
        "status": case.status,
        "summary": case.summary,
        "raised_by": {"user_id": case.user_id, "name": raised_by.name if raised_by else None},
        "acting_for": None
        if case.acting_for_user_id is None or owner is None
        else {"user_id": owner.id, "label": owner_name(session, viewer.id, owner)},
        "plan": {
            "estimate": amount("estimate"),
            "cashless_approved": amount("cashless_approved"),
            "pay_now": amount("pay_now"),
            "gap": amount("gap"),
            "recommended": recommended.label if recommended else None,
            "recommended_option_id": recommended.id if recommended else None,
            "less_borrowed": recommended.components["data"].get("less_borrowed_text") if recommended else None,
        },
        "facts": [
            {
                "id": f.id,
                "key": f.key,
                "value": f.value,
                "source": f.source,
                "source_ref": f.source_ref,
                "observed_at": f.observed_at,
            }
            for f in facts
        ],
        "options": [
            {
                "id": o.id,
                "label": o.label,
                "score": str(o.score),
                **{
                    k: o.components.get(k)
                    for k in (
                        "key",
                        "summary",
                        "feasible",
                        "recommended",
                        "scores",
                        "metrics",
                        "writes",
                        "guardrails",
                        "data",
                    )
                },
                "flags": o.flags,
                "evidence_refs": o.evidence_refs,
            }
            for o in ranked
        ],
        "timeline": [{"type": e.type, "title": e.title, "detail": e.detail, "at": e.at} for e in events],
    }
