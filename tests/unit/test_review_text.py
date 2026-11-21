"""C9: the review's text config, its narration from a composed view, and the printable page's safety."""

from __future__ import annotations

import base64
import hashlib
from typing import Any

import pytest

from core.assistant.guard import numbers_in
from core.config import REPO_ROOT
from core.review import monthly, printable
from core.rules import RuleFileError, load_rule_file

COACH = REPO_ROOT / "config" / "coach"


def _view() -> dict[str, Any]:
    return {
        "month": "2026-11",
        "label": {"en": "November 2026", "hi": "नवंबर 2026", "mr": "नोव्हेंबर 2026"},
        "from": "2026-11-01",
        "to": "2026-11-30",
        "summary": {"income": "110000.00", "spending": "120000.00", "savings": "-10000.00", "transactions": 40},
        "categories": [
            {
                "category": "shopping",
                "label": {"en": "Shopping", "hi": "खरीदारी", "mr": "खरेदी"},
                "spent": "9000.00",
                "plan": "5000.00",
                "plan_budget": "5000.00",
                "difference": "4000.00",
                "status": "over",
            },
            {
                "category": "food",
                "label": {"en": "<b>Food</b>", "hi": "खाना", "mr": "जेवण"},
                "spent": "3000.00",
                "plan": "4000.00",
                "plan_budget": "4000.00",
                "difference": "-1000.00",
                "status": "under",
            },
        ],
        "planned": {"spent": "12000.00", "plan": "9000.00"},
        "changes": {"previous_month": None, "items": []},
        "subscriptions": {"has_data": True, "added": [], "price_changed": [], "unused": []},
        "goals": [],
        "emergency_fund": {"months": None, "target_months": "6", "liquid": None, "essential_monthly": "0"},
        "health": {"score": 40, "max": 100, "band": "needs_attention", "previous_score": None, "change": None},
        "wins": [{"category": "food", "label": {"en": "Food", "hi": "खाना", "mr": "जेवण"}, "under": "1000.00"}],
        "suggested_scenario": None,
        "narration": {"text": "Composed <text> & more."},
        "disclosure": {"en": "Not advice.", "hi": "सलाह नहीं।", "mr": "सल्ला नाही."},
    }


def test_the_text_config_has_every_language_and_no_digits() -> None:
    text = monthly.review_text()
    assert text.ready_alert_days == 1 and text.top_changes == 3
    data = dict(load_rule_file("review", COACH))
    broken = {**data, "sentences": {**data["sentences"], "plan": {"en": "Plan of 5", "hi": "x", "mr": "y"}}}
    with pytest.raises(RuleFileError, match="digits"):
        monthly.parse_text(broken)
    missing = {**data, "labels": {k: v for k, v in data["labels"].items() if k != "title"}}
    with pytest.raises(RuleFileError):
        monthly.parse_text(missing)


def test_the_narration_says_when_spending_ran_ahead_of_income() -> None:
    view = _view()
    text = monthly.narrate(view, "en")
    assert text.startswith(
        "In November 2026, money in was ₹1,10,000 and spending was ₹1,20,000, ₹10,000 more than came in."
    )
    assert "Under plan: food and dining, ₹1,000 under." in text
    assert numbers_in(text) <= {*numbers_in("2026-11 110000 120000 10000 12000 9000 1000")}
    for language in ("hi", "mr"):
        assert "₹10,000" in monthly.narrate(view, language)


def test_the_printable_page_escapes_everything_and_hashes_its_style() -> None:
    page = printable.render(_view(), "en")
    assert "&lt;b&gt;Food&lt;/b&gt;" in page and "Composed &lt;text&gt; &amp; more." in page
    assert "<b>" not in page and "<script" not in page
    digest = base64.b64encode(hashlib.sha256(printable.STYLE.encode()).digest()).decode()
    assert f"'sha256-{digest}'" in printable.csp()
    assert printable.csp().startswith("default-src 'none'")
    assert '<td class="n over">+₹4,000</td>' in page and '<td class="n under">&minus;₹1,000</td>' in page
    assert printable.render(_view(), "xx").startswith('<!doctype html>\n<html lang="en">')
