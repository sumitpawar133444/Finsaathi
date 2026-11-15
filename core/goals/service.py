"""Savings goals (M10): store the user's goals and show each with its computed progress and monthly need.

The maths is core/decision/goals.py; this module checks the limits in config/rules/goals.yaml, keeps goals private
to their owner, writes an audit entry for every change, and attaches a fact with its source to every number shown
(AGENTS rule 2): the user's own inputs are `user_input`, computed figures are `saathi_calculation`.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.decision.goals import (
    ENGINE,
    PAISE,
    GoalNumbers,
    GoalsTotals,
    compute_goal,
    goal_rules,
    initial_status,
    totals,
)
from core.gateway.audit import append_audit
from core.money import format_inr
from db.models import Goal, User

USER_INPUT: Final = "user_input"
CALCULATION: Final = "saathi_calculation"
AMOUNT_FIELDS: Final = {
    "target_amount": "The target",
    "current_savings": "The amount saved",
    "monthly_contribution": "The monthly contribution",
}
_STATUS_ORDER: Final = {"active": 0, "paused": 1, "completed": 2}


class GoalError(Exception):
    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.status = status


def fact(key: str, label: str, value: Any, *, source: str, source_ref: str, observed_at: datetime) -> dict[str, Any]:
    rendered = value.isoformat() if isinstance(value, date) else str(value) if isinstance(value, Decimal) else value
    return {
        "key": key,
        "label": label,
        "value": rendered,
        "source": source,
        "source_ref": source_ref,
        "observed_at": observed_at.isoformat(),
    }


def calculation(key: str, label: str, value: Any, observed_at: datetime) -> dict[str, Any]:
    """A figure computed by core.decision.goals; `key` names the function or field that produced it."""
    return fact(key, label, value, source=CALCULATION, source_ref=f"{ENGINE}:{key}", observed_at=observed_at)


# --- validation -----------------------------------------------------------------------------------------------


def checked(values: Mapping[str, Any], today: date) -> dict[str, Any]:
    """Applies the limits that come from config or the clock (types and ranges are checked by the API models), and
    returns the values with amounts in rupees and paise."""
    cap = goal_rules().max_amount
    clean = dict(values)
    for key, label in AMOUNT_FIELDS.items():
        amount = clean.get(key)
        if amount is None:
            continue
        if amount > cap:
            raise GoalError(f"{label} can be at most {format_inr(cap)}.")
        clean[key] = Decimal(amount).quantize(PAISE)
    target_date = clean.get("target_date")
    if target_date is not None and target_date <= today:
        raise GoalError("Choose a target date after today.")
    return clean


# --- storage --------------------------------------------------------------------------------------------------


def list_goals(session: Session, user: User) -> list[Goal]:
    """Active first, then paused, then completed; oldest first within each."""
    rows = session.execute(select(Goal).where(Goal.user_id == user.id)).scalars().all()
    return sorted(rows, key=lambda goal: (_STATUS_ORDER[goal.status], goal.created_at))


def get_goal(session: Session, user: User, goal_id: uuid.UUID) -> Goal:
    goal = session.get(Goal, goal_id)
    if goal is None or goal.user_id != user.id:
        raise GoalError("Goal not found.", 404)
    return goal


def create_goal(session: Session, user: User, values: Mapping[str, Any], today: date) -> Goal:
    values = checked(values, today)
    count = session.execute(select(func.count()).select_from(Goal).where(Goal.user_id == user.id)).scalar_one()
    limit = goal_rules().max_goals_per_user
    if count >= limit:
        raise GoalError(f"You can keep up to {limit} goals. Delete one you no longer need first.")
    target, saved = values["target_amount"], values.get("current_savings") or Decimal(0).quantize(PAISE)
    goal = Goal(
        id=uuid.uuid4(),
        user_id=user.id,
        name=values["name"],
        type=values["type"],
        target_amount=target,
        target_date=values.get("target_date"),
        current_savings=saved,
        monthly_contribution=values.get("monthly_contribution"),
        priority=values.get("priority") or "medium",
        status=initial_status(target, saved),
    )
    session.add(goal)
    session.flush()
    append_audit(session, action="goal.created", actor_user_id=user.id, payload={"goal": goal.id, "type": goal.type})
    return goal


def update_goal(session: Session, user: User, goal_id: uuid.UUID, changes: Mapping[str, Any], today: date) -> Goal:
    goal = get_goal(session, user, goal_id)
    changes = checked(changes, today)
    for key, value in changes.items():
        setattr(goal, key, value)
    session.flush()
    append_audit(
        session, action="goal.updated", actor_user_id=user.id, payload={"goal": goal.id, "fields": sorted(changes)}
    )
    return goal


def delete_goal(session: Session, user: User, goal_id: uuid.UUID) -> None:
    goal = get_goal(session, user, goal_id)
    session.delete(goal)
    session.flush()
    append_audit(session, action="goal.deleted", actor_user_id=user.id, payload={"goal": goal_id})


# --- views ----------------------------------------------------------------------------------------------------


def numbers_of(goal: Goal, today: date) -> GoalNumbers:
    return compute_goal(
        target=goal.target_amount,
        saved=goal.current_savings,
        target_date=goal.target_date,
        contribution=goal.monthly_contribution,
        status=goal.status,
        today=today,
    )


def required_label() -> str:
    return f"Needed each month (rounded up to the next {format_inr(goal_rules().rounding_step)})"


def goal_facts(goal: Goal, numbers: GoalNumbers, now: datetime) -> list[dict[str, Any]]:
    def given(key: str, label: str, value: Any) -> dict[str, Any]:
        return fact(
            key, label, value, source=USER_INPUT, source_ref=f"goals/{goal.id}#{key}", observed_at=goal.updated_at
        )

    facts = [given("target_amount", "Target", goal.target_amount)]
    if goal.target_date is not None:
        facts.append(given("target_date", "Target date", goal.target_date))
    facts.append(given("current_savings", "Saved so far", goal.current_savings))
    if goal.monthly_contribution is not None:
        facts.append(given("monthly_contribution", "You put aside each month", goal.monthly_contribution))
    facts += [
        calculation("remaining", "Still to save", numbers.remaining, now),
        calculation("progress_pct", "Progress (%)", numbers.progress_pct, now),
    ]
    if numbers.months_left is not None:
        facts.append(calculation("months_left", "Whole months left", numbers.months_left, now))
    if numbers.required_monthly is not None:
        facts.append(calculation("required_monthly", required_label(), numbers.required_monthly, now))
    if numbers.expected_completion is not None:
        facts.append(calculation("expected_completion", "Expected to finish", numbers.expected_completion, now))
    if numbers.on_track is not None:
        facts.append(calculation("on_track", "On track", numbers.on_track, now))
    return facts


def goal_view(goal: Goal, today: date, now: datetime) -> dict[str, Any]:
    numbers = numbers_of(goal, today)
    return {
        "id": goal.id,
        "name": goal.name,
        "type": goal.type,
        "target_amount": goal.target_amount,
        "target_date": goal.target_date,
        "current_savings": goal.current_savings,
        "monthly_contribution": goal.monthly_contribution,
        "priority": goal.priority,
        "status": goal.status,
        "created_at": goal.created_at,
        "updated_at": goal.updated_at,
        "remaining": numbers.remaining,
        "progress_pct": numbers.progress_pct,
        "months_left": numbers.months_left,
        "required_monthly": numbers.required_monthly,
        "expected_completion": numbers.expected_completion,
        "on_track": numbers.on_track,
        "facts": goal_facts(goal, numbers, now),
    }


def goals_totals(goals: Sequence[Goal], today: date) -> GoalsTotals:
    return totals((goal.status, numbers_of(goal, today)) for goal in goals)
