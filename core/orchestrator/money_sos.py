"""Money SOS for a hospital emergency (spec §6.9), for yourself or a Family Circle owner (§6.3).

All figures come from gateway tools and core.decision; every one is stored as a case fact with its source.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.claims.nhcx import PREAUTH_TOOL, ClaimsError, case_number, latest_fact, nhcx_ready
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
from db.models import Action, ApprovalRequest, Case, CaseFact, CaseOption, TimelineEvent, User

ENGINE = "core.decision.money_sos"
SOS_PLAYBOOK = "family_hospital_sos"


class SosError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class CoverDecision:
    """The insurer's own decision on the pre-authorisation (NHCX), replacing the planning figure for the cover."""

    amount: Decimal
    evidence: ToolEvidence
    status: str
    preauth_ref: str | None
    conditions: tuple[str, ...]
    source_label: str
    # Whether NHCX's own signature on the callback was checked (see NHCX_CALLBACK_PUBLIC_KEY_PEM).
    caller_verified: bool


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


def _plan(
    session: Session,
    gateway: ToolGateway,
    ctx: CallContext,
    actor: User,
    owner: User,
    decided: CoverDecision | None = None,
    done: frozenset[str] = frozenset(),
) -> dict[str, Decimal]:
    case = ctx.case
    assert case is not None
    rules = sos_rules()
    policy = gateway.invoke("insurer.get_policy", {}, ctx)
    estimate_result = gateway.invoke("provider.get_estimate", {}, ctx)
    if not estimate_result.data.get("found"):
        raise SosError(f"No current hospital admission was found for {owner_name(session, actor.id, owner)}.", 404)
    estimate = Decimal(estimate_result.data["estimate"])
    claim_tool: str | None
    if decided is None:
        coverage = gateway.invoke("insurer.get_coverage", {"estimate": str(estimate)}, ctx)
        cover = Decimal(coverage.data["approved_amount"])
        cover_evidence = coverage.evidence
        cover_extra: dict[str, Any] = {"preauth_ref": coverage.data.get("preauth_ref")}
        # With NHCX set up and the hospital's details in, the cashless request goes to the insurer over NHCX.
        claim_tool = PREAUTH_TOOL if nhcx_ready(session, case) else "insurer.submit_cashless_request"
    else:
        cover, cover_evidence = decided.amount, decided.evidence
        cover_extra = {
            "preauth_ref": decided.preauth_ref,
            "status": decided.status,
            "conditions": list(decided.conditions),
            "source_label": decided.source_label,
            "caller_verified": decided.caller_verified,
        }
        # The insurer has decided: there is no claim left to send on this plan.
        claim_tool = None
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
        "cashless_approved": _fact(session, case, "cashless_approved", cover, cover_evidence, cover_extra),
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
        preauth_ref=cover_extra["preauth_ref"] or "",
        claim_tool=claim_tool,
        done=done,
    )
    for option in score_options(drafts):
        _store_option(session, case, option)
    return {"cover": cover, "pay_now": paying.amount, "gap": shortfall}


def apply_cover_decision(session: Session, gateway: ToolGateway, case: Case, decided: CoverDecision) -> None:
    """The insurer's decision is in. The same amount as planned only re-sources the cover fact; a different amount
    re-plans pay-now, the gap and the options through core.decision, and the family approves again."""
    planned = latest_fact(session, case.id, "cashless_approved")
    if planned is not None and Decimal(planned.value["amount"]) == decided.amount:
        _fact(
            session,
            case,
            "cashless_approved",
            decided.amount,
            decided.evidence,
            {
                "preauth_ref": decided.preauth_ref,
                "status": decided.status,
                "conditions": list(decided.conditions),
                "source_label": decided.source_label,
                "caller_verified": decided.caller_verified,
            },
        )
        return
    replan(session, gateway, case, decided=decided, trigger="nhcx")


def replan(
    session: Session,
    gateway: ToolGateway,
    case: Case,
    *,
    decided: CoverDecision | None = None,
    trigger: str,
) -> None:
    """Supersede the current options and plan again, as the person who raised the SOS. Earlier facts stay as the
    record; the newest fact of each kind is the one the plan shows. Claim steps already carried out (the payment
    link) are not offered again, and a case with earlier actions goes to needs_review rather than straight back to
    awaiting approval."""
    done = frozenset(
        session.execute(select(Action.tool).where(Action.case_id == case.id, Action.status == "completed")).scalars()
    )
    actor = session.get(User, case.user_id)
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else actor
    if actor is None or owner is None:
        raise SosError("The people on this case no longer exist.", 409)
    for option in session.execute(select(CaseOption).where(CaseOption.case_id == case.id)).scalars():
        if not option.components.get("superseded"):
            option.components = {**option.components, "feasible": False, "recommended": False, "superseded": True}
            option.flags = [*option.flags, "superseded"]
    playbook = load_playbooks()[case.playbook]
    ctx = CallContext(
        session, actor, case, playbook.allowed_tools, initiated_by=f"replan:{trigger}", purposes=playbook.purposes
    )
    plan = _plan(session, gateway, ctx, actor, owner, decided, done)
    case.status = "needs_review" if done else "awaiting_approval"
    cover, paying, shortfall = (format_inr(plan[key]) for key in ("cover", "pay_now", "gap"))
    figures = f"Cover {cover} · pay now {paying} · gap {shortfall}"
    add_timeline(
        session,
        case,
        "plan_updated",
        "Plan updated",
        f"{figures} · earlier actions stay in place, review before approving again" if done else figures,
    )
    append_audit(
        session,
        action="case.replanned",
        actor_user_id=actor.id,
        on_behalf_of_user_id=case.acting_for_user_id,
        case_id=case.id,
        payload={"trigger": trigger, "cover": _money(plan["cover"]), "gap": _money(plan["gap"])},
    )
    session.flush()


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
        session,
        case,
        key,
        {"amount": _money(amount), "text": format_inr(amount), **(extra or {})},
        evidence,
        supersedes=True,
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
    claim_tool: str | None,
    done: frozenset[str],
) -> list[OptionDraft]:
    refs = {key: str(fact.id) for key, fact in facts.items()}
    base = {"hospital": hospital, "estimate": _money(estimate), "preauth_ref": preauth_ref, "pay_now": _money(paying)}
    claim_writes = tuple(
        tool
        for tool in (*((claim_tool,) if claim_tool else ()), *(("paytm.create_link",) if paying > 0 else ()))
        if tool not in done
    )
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


APPROVAL_KIND = "money_sos"


def request_approval(
    session: Session, gateway: ToolGateway, *, actor: User, case_id: uuid.UUID, option_id: uuid.UUID
) -> ApprovalRequest:
    """Start the approval of an option (plan §5): intents for exactly the writes it would make, and the read-back.
    Nothing is carried out until the spoken confirmation and the device signature are in."""
    case = session.get(Case, case_id)
    if case is None or case.user_id != actor.id:
        raise SosError("Only the person who raised this SOS can approve its plan.", 404)
    option = session.get(CaseOption, option_id)
    if option is None or option.case_id != case.id:
        raise SosError("Option not found.", 404)
    if not option.components.get("feasible"):
        raise SosError(f"{option.label} cannot be carried out: " + ", ".join(option.flags), 409)
    if PREAUTH_TOOL in option.components["writes"] and not nhcx_ready(session, case):
        raise SosError("The NHCX claim cannot be sent now: the exchange or the hospital's details are missing.", 409)
    data = option.components["data"]
    writes = [
        approvals.PlannedWrite(tool, _write_args(tool, data), f"{case.id}:{option.id}:{tool}")
        for tool in option.components["writes"]
    ]
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else None
    kfs = _key_facts(data) if "lender.create_plan" in option.components["writes"] else None
    try:
        return approvals.prepare(
            session,
            _tools(gateway),
            actor=actor,
            case=case,
            kind=APPROVAL_KIND,
            writes=writes,
            option=option,
            for_whom=owner_name(session, actor.id, owner) if owner else None,
            kfs=kfs,
        )
    except approvals.ApprovalError as error:
        raise SosError(str(error), error.status) from None


def _tools(gateway: ToolGateway) -> dict[str, Any]:
    return {name: spec for name in load_playbooks()[SOS_PLAYBOOK].actions if (spec := gateway.spec(name))}


def _key_facts(data: dict[str, Any]) -> dict[str, Any]:
    """The loan's Key Fact Statement, shown and acknowledged before the spoken confirmation (plan §5 rule 7).
    Every figure is the decision engine's, from the option."""
    return {
        "product": data.get("product"),
        "principal": data.get("amount"),
        "annual_rate_pct": data.get("annual_rate_pct"),
        "months": data.get("months"),
        "emi": data.get("emi"),
        "total_interest": data.get("total_interest"),
        "processing_fee": data.get("processing_fee"),
        "extra_cost": data.get("extra_cost"),
        "disburse_to": data.get("disburse_to"),
        "offer_id": data.get("offer_id"),
        "offer_evidence": data.get("offer_evidence"),
    }


def execute_approval(
    session: Session, gateway: ToolGateway, request: ApprovalRequest, tokens: dict[uuid.UUID, str]
) -> dict[str, Any]:
    """Carry out a signed approval: each write with its own single-use token. Returns the case as the actor sees it."""
    case = session.get(Case, request.case_id)
    actor = session.get(User, request.actor_user_id)
    option = session.get(CaseOption, request.option_id) if request.option_id else None
    if case is None or actor is None or option is None:
        raise SosError("This approval's case or option no longer exists.", 409)
    playbook = load_playbooks()[case.playbook]
    approval = record_approval(session, case, option, actor, "biometric")
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else actor
    assert owner is not None
    who = actor_label(session, actor.id, owner.id) if owner.id != actor.id else "You"
    add_timeline(
        session, case, "approved", f"{who} approved: {option.label}", "Spoken confirmation and device signature"
    )
    ctx = CallContext(session, actor, case, playbook.allowed_tools, approval=approval, purposes=playbook.purposes)
    data = option.components["data"]
    results = []
    for intent in approvals.intents_of(session, request):
        try:
            result = approvals.invoke_intent(gateway, ctx, intent, tokens)
        except ClaimsError as error:
            raise SosError(str(error), error.status) from None
        results.append(result)
        title, detail = _action_text(intent.tool, data, result)
        on_behalf = f" for {owner_name(session, actor.id, owner)}" if owner.id != actor.id else ""
        add_timeline(session, case, f"action:{intent.tool}", title, f"{who}{on_behalf} · {detail}")
    case.status = "actions_submitted"
    approvals.mark_executed(session, request, results)
    session.flush()
    return case_view(session, case, actor)


def _write_args(tool: str, data: dict[str, Any]) -> dict[str, Any]:
    if tool == "insurer.submit_cashless_request":
        return {"hospital": data["hospital"], "amount": data["estimate"], "preauth_ref": data["preauth_ref"]}
    if tool == PREAUTH_TOOL:
        return {"hospital": data["hospital"], "amount": data["estimate"]}
    if tool == "paytm.create_link":
        return {"amount": data["pay_now"], "payee": "hospital", "purpose": "Hospital deposit: your share"}
    if tool == "lender.create_plan":
        return {"offer_id": data["offer_id"], "amount": data["amount"], "disburse_to": data["disburse_to"]}
    raise SosError(f"No arguments are defined for {tool}.", 500)


def _action_text(tool: str, data: dict[str, Any], result: ToolResult) -> tuple[str, str]:
    reference = result.data.get("reference", "")
    if tool == "insurer.submit_cashless_request":
        return "Cashless request sent to the insurer", f"{format_inr(Decimal(data['estimate']))} · ref {reference}"
    if tool == PREAUTH_TOOL:
        via = result.data.get("exchange", "NHCX")
        return (
            "Cashless request sent to the insurer over NHCX",
            f"{format_inr(Decimal(data['estimate']))} · {via} · correlation {reference}",
        )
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
    facts = (
        session.execute(
            select(CaseFact).where(CaseFact.case_id == case.id).order_by(CaseFact.observed_at, CaseFact.created_at)
        )
        .scalars()
        .all()
    )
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
    # A re-plan or the insurer's decision adds facts; the ones they replace carry superseded_by.
    by_key = {fact.key: fact for fact in facts if "superseded_by" not in fact.value}

    def amount(key: str) -> str | None:
        return by_key[key].value["amount"] if key in by_key else None

    preauth = by_key.get("preauth_status")

    ranked = sorted(options, key=lambda o: (not o.components.get("feasible"), -o.score, o.label))
    recommended = next((o for o in ranked if o.components.get("recommended")), None)
    raised_by = session.get(User, case.user_id)
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else raised_by
    return {
        "id": case.id,
        # What the family reads out to the hospital desk or the insurer helpline so staff can find the case (G6).
        "reference": case_number(case),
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
            "preauth": None
            if preauth is None
            else {
                key: preauth.value.get(key)
                for key in ("status", "preauth_ref", "approved_amount", "conditions", "source_label", "caller_verified")
            },
        },
        "facts": [
            {
                "id": f.id,
                "key": f.key,
                "value": f.value,
                "source": f.source,
                "source_ref": f.source_ref,
                "observed_at": f.observed_at,
                "superseded": "superseded_by" in f.value,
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
