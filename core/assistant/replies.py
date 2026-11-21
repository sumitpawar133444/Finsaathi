"""Saathi's reply templates in English, Hindi and Marathi (config/assistant/replies.yaml), validated on load.

Each template exists in all three languages with the same {placeholders}, and holds no digits of its own: numbers
only enter through placeholders filled from computed facts.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import Any, Final

from core.assistant.intents import INTENT_NAMES
from core.config import REPO_ROOT
from core.decision.credit import FACTOR_IDS
from core.decision.goals import GOAL_TYPES
from core.loans.catalogue import CATEGORIES
from core.money import format_day
from core.rules import load_rule_file

REPLIES_DIR: Final = REPO_ROOT / "config" / "assistant"
REPLY_LANGUAGES: Final = ("en", "hi", "mr")
# Screens an "open" action can lead to (docs/V1_TO_V2_PARITY.md §7).
ROUTES: Final = (
    "sos",
    "scam_sos",
    "money_owed",
    "appeal_new",
    "hospitals",
    "consents",
    "alerts",
    "readiness",
    "help",
    "goals",
    "afford",
    "loans",
    "insights",
    "net_worth",
    "credit",
    "what_if",
    "subscriptions",
    "plan",
)
TEMPLATE_KEYS: Final = frozenset(
    {
        "scenario_category_down",
        "scenario_category_up",
        "scenario_fixed_up",
        "scenario_fixed_down",
        "scenario_fixed_new",
        "scenario_income_up",
        "scenario_income_down",
        "scenario_income_new",
        "scenario_from",
        "scenario_free_cash",
        "scenario_goal_earlier",
        "scenario_goal_later",
        "scenario_goal_same",
        "scenario_no_goals",
        "scenario_modelling",
        "scenario_ask",
        "scenario_unknown",
        "scenario_consent",
        "subscriptions_summary",
        "subscriptions_attention",
        "subscriptions_none",
        "insights_summary",
        "insights_overspent",
        "insights_change_up",
        "insights_change_down",
        "insights_health",
        "insights_tips",
        "insights_consent",
        "what_if_ask_days",
        "what_if_too_long",
        "what_if_short",
        "what_if_plan",
        "what_if_plan_free",
        "what_if_plan_fee",
        "what_if_no_plan",
        "what_if_ok",
        "what_if_no_salary",
        "what_if_consent",
        "net_worth_summary",
        "net_worth_assets_only",
        "net_worth_consent",
        "credit_summary",
        "credit_weakest",
        "credit_consent",
        "credit_no_record",
        "credit_unavailable",
        "hospital",
        "scam",
        "refund_found",
        "refund_none",
        "appeal",
        "cashless",
        "consent_needed",
        "cashflow_no_data",
        "cashflow_balance",
        "cashflow_lowest",
        "cashflow_next_emi",
        "emi_shortfall",
        "emi_before_salary",
        "emi_ok",
        "emi_none",
        "readiness",
        "afford_ask_what",
        "afford_ask_price",
        "afford_yes",
        "afford_plan_loan",
        "afford_plan_loan_from",
        "afford_down",
        "afford_plan_wait",
        "afford_not_now_wait",
        "afford_not_now",
        "afford_goal_delay",
        "afford_needs_input",
        "loan_ask_amount",
        "loan_compare",
        "loan_compare_from",
        "loan_compare_none",
        "goal_ask_amount",
        "goal_ask_date",
        "goal_ready",
        "goal_draft_monthly",
        "goal_draft_this_month",
        "goal_too_big",
        "goals_summary",
        "goals_none",
        "protection",
        "specialist_helpline",
        "specialist_none",
        "greeting",
        "general_fallback",
        "investment_advice",
    }
)
LABEL_KEYS: Final = frozenset(
    {
        "item_purchase",
        "item_goal",
        "goals_open",
        "investment_what_if",
        "afford_details",
        "month_one",
        "month_many",
        *(f"goal_{goal_type}" for goal_type in GOAL_TYPES),
        *(f"loan_{category}" for category in CATEGORIES),
        *(f"health_band_{band}" for band in ("healthy", "fair", "needs_attention")),
        *(f"credit_band_{band}" for band in ("excellent", "good", "fair", "needs_work", "poor")),
        *(f"credit_factor_{factor}" for factor in FACTOR_IDS),
    }
)
_DIGIT: Final = re.compile(r"[0-9\u0966-\u096F]")


class RepliesError(ValueError):
    pass


def placeholders_of(template: str) -> frozenset[str]:
    names = set()
    for _, name, spec, conversion in string.Formatter().parse(template):
        if name is None:
            continue
        if not name.isidentifier() or spec or conversion:
            raise RepliesError(f"placeholder {{{name}}} must be a plain name")
        names.add(name)
    return frozenset(names)


@dataclass(frozen=True)
class Replies:
    templates: dict[str, dict[str, str]]
    actions: dict[str, dict[str, str]]
    quick_replies: dict[str, dict[str, str]]
    labels: dict[str, dict[str, str]]
    months: dict[str, tuple[str, ...]]

    def placeholders(self, key: str) -> frozenset[str]:
        return placeholders_of(self.templates[key]["en"])

    def render(self, key: str, language: str, **values: str) -> str:
        expected = self.placeholders(key)
        if set(values) != expected:
            raise RepliesError(f"{key} needs {sorted(expected)}, got {sorted(values)}")
        return self.templates[key][language].format(**values)

    def action_label(self, route: str, language: str) -> str:
        return self.actions[route][language]

    def label(self, key: str, language: str) -> str:
        return self.labels[key][language]

    def month_year(self, year: int, month: int, language: str) -> str:
        return f"{self.months[language][month - 1]} {year}"

    def day(self, value: date, language: str) -> str:
        """5 Dec 2026; 5 दिसंबर 2026; 5 डिसेंबर 2026."""
        if language == "en":
            return format_day(value)
        return f"{value.day} {self.months[language][value.month - 1]} {value.year}"


def _languages(where: str, value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise RepliesError(f"{where} must map each language to text")
    texts = {}
    for language in REPLY_LANGUAGES:
        text = value.get(language)
        if not isinstance(text, str) or not text.strip():
            raise RepliesError(f"{where} needs text in {language!r}")
        if _DIGIT.search(text):
            raise RepliesError(f"{where}/{language} has digits; numbers must come from facts")
        texts[language] = text
    return texts


def _plain(section: str, value: Any, required: frozenset[str] | None = None) -> dict[str, dict[str, str]]:
    if not isinstance(value, dict):
        raise RepliesError(f"replies.yaml needs a `{section}` mapping")
    if required is not None and set(value) != required:
        raise RepliesError(
            f"{section}: missing {sorted(required - set(value))}, unknown {sorted(set(value) - required)}"
        )
    entries = {}
    for key, texts in value.items():
        entries[str(key)] = _languages(f"{section}.{key}", texts)
        for language, text in entries[str(key)].items():
            if placeholders_of(text):
                raise RepliesError(f"{section}.{key}/{language} cannot have placeholders")
    return entries


def parse_replies(data: dict[str, Any]) -> Replies:
    raw_templates = data.get("templates")
    if not isinstance(raw_templates, dict):
        raise RepliesError("replies.yaml needs a `templates` mapping")
    if set(raw_templates) != TEMPLATE_KEYS:
        missing, unknown = TEMPLATE_KEYS - set(raw_templates), set(raw_templates) - TEMPLATE_KEYS
        raise RepliesError(f"templates: missing {sorted(missing)}, unknown {sorted(unknown)}")
    templates = {}
    for key, texts in raw_templates.items():
        templates[key] = _languages(f"templates.{key}", texts)
        names = {language: placeholders_of(text) for language, text in templates[key].items()}
        if len(set(names.values())) != 1:
            raise RepliesError(f"templates.{key}: placeholders differ between languages: {names}")

    raw_quick = data.get("quick_replies")
    if not isinstance(raw_quick, dict) or not raw_quick:
        raise RepliesError("replies.yaml needs `quick_replies`")
    quick = {}
    for key, entry in raw_quick.items():
        if not isinstance(entry, dict) or entry.get("intent") not in INTENT_NAMES:
            raise RepliesError(f"quick_replies.{key} needs an `intent` from {list(INTENT_NAMES)}")
        quick[str(key)] = {"intent": str(entry["intent"]), **_languages(f"quick_replies.{key}", entry)}

    raw_months = data.get("months") or {}
    months: dict[str, tuple[str, ...]] = {}
    for language in REPLY_LANGUAGES:
        month_names = raw_months.get(language)
        if (
            not isinstance(month_names, list)
            or len(month_names) != 12
            or not all(isinstance(n, str) and n for n in month_names)
        ):
            raise RepliesError(f"months.{language} needs the twelve month names")
        months[language] = tuple(month_names)

    return Replies(
        templates=templates,
        actions=_plain("actions", data.get("actions"), frozenset(ROUTES)),
        quick_replies=quick,
        labels=_plain("labels", data.get("labels"), LABEL_KEYS),
        months=months,
    )


@lru_cache
def load_replies() -> Replies:
    return parse_replies(load_rule_file("replies", REPLIES_DIR))
