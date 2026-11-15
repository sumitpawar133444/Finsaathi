"""Saathi's reply templates (config/assistant/replies.yaml): three languages, matching placeholders, no stray digits."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from core.assistant.intents import classify
from core.assistant.replies import (
    REPLIES_DIR,
    REPLY_LANGUAGES,
    ROUTES,
    TEMPLATE_KEYS,
    RepliesError,
    load_replies,
    parse_replies,
    placeholders_of,
)
from core.rules import load_rule_file


def raw() -> dict[str, Any]:
    return copy.deepcopy(load_rule_file("replies", REPLIES_DIR))


def test_every_template_is_in_three_languages_with_the_same_placeholders() -> None:
    replies = load_replies()
    assert set(replies.templates) == TEMPLATE_KEYS
    for key, texts in replies.templates.items():
        assert set(texts) == set(REPLY_LANGUAGES), key
        assert len({placeholders_of(text) for text in texts.values()}) == 1, key


def test_the_brand_is_finsaathi_and_the_assistant_is_saathi() -> None:
    greeting = load_replies().templates["greeting"]
    assert all("FinSaathi" in text and "Saathi" in text for text in greeting.values())
    assert not any("Paytm" in text for texts in load_replies().templates.values() for text in texts.values())


def test_every_route_has_a_label_in_every_language() -> None:
    replies = load_replies()
    for route in ROUTES:
        assert all(replies.action_label(route, language) for language in REPLY_LANGUAGES), route


def test_the_api_accepts_every_route_and_m12_card() -> None:
    from typing import get_args

    from saathi_api.routers.assistant import CardOut, Route

    assert set(get_args(Route)) == set(ROUTES)
    assert {"insights", "net_worth", "credit", "what_if"} <= set(get_args(CardOut.model_fields["type"].annotation))


def test_every_m12_band_and_factor_has_a_label() -> None:
    from core.decision.credit import credit_rules
    from core.signals.health import health_rules

    labels = load_replies().labels
    assert {f"health_band_{b.band}" for b in health_rules().bands} <= set(labels)
    assert {f"credit_band_{b.band}" for b in credit_rules().bands} <= set(labels)
    assert {f"credit_factor_{f}" for f in credit_rules().max_points} <= set(labels)


def test_quick_replies_route_to_their_intent_in_every_language() -> None:
    for key, entry in load_replies().quick_replies.items():
        for language in REPLY_LANGUAGES:
            assert classify(entry[language]).value == entry["intent"], f"{key}/{language}: {entry[language]}"


def test_render_needs_exactly_the_templates_placeholders() -> None:
    replies = load_replies()
    text = replies.render("goal_ready", "en", amount="₹10,00,000", item="car", target="December 2028")
    assert text.startswith("Goal noted: ₹10,00,000 for the car by December 2028.")
    with pytest.raises(RepliesError, match="needs"):
        replies.render("goal_ready", "en", amount="₹10,00,000")
    with pytest.raises(RepliesError, match="needs"):
        replies.render("hospital", "en", extra="x")


def test_dates_and_months_are_localised() -> None:
    from datetime import date

    replies = load_replies()
    assert replies.day(date(2026, 12, 5), "en") == "5 Dec 2026"
    assert replies.day(date(2026, 12, 5), "hi") == "5 दिसंबर 2026"
    assert replies.day(date(2026, 12, 5), "mr") == "5 डिसेंबर 2026"
    assert replies.month_year(2028, 12, "en") == "December 2028"


def test_a_missing_language_is_refused() -> None:
    data = raw()
    del data["templates"]["hospital"]["mr"]
    with pytest.raises(RepliesError, match=r"templates\.hospital needs text in 'mr'"):
        parse_replies(data)


def test_placeholders_must_match_across_languages() -> None:
    data = raw()
    data["templates"]["readiness"]["hi"] = "आपका स्कोर {total} है।"
    with pytest.raises(RepliesError, match="placeholders differ"):
        parse_replies(data)


def test_templates_cannot_hold_their_own_numbers() -> None:
    data = raw()
    data["templates"]["scam"]["en"] = "Call 1930 now."
    with pytest.raises(RepliesError, match="digits"):
        parse_replies(data)
    data = raw()
    data["templates"]["scam"]["hi"] = "१९३० पर कॉल करें।"
    with pytest.raises(RepliesError, match="digits"):
        parse_replies(data)


def test_missing_or_unknown_templates_and_routes_are_refused() -> None:
    data = raw()
    del data["templates"]["emi_ok"]
    with pytest.raises(RepliesError, match="missing"):
        parse_replies(data)
    data = raw()
    data["actions"]["payments"] = {"en": "Pay", "hi": "पे", "mr": "पे"}
    with pytest.raises(RepliesError, match="unknown"):
        parse_replies(data)


def test_quick_replies_need_a_known_intent() -> None:
    data = raw()
    data["quick_replies"]["buy_car"]["intent"] = "shopping"
    with pytest.raises(RepliesError, match="intent"):
        parse_replies(data)


def test_the_app_validates_templates_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    from saathi_api import main

    def broken() -> None:
        raise RepliesError("templates.hospital needs text in 'mr'")

    monkeypatch.setattr(main, "load_replies", broken)
    with pytest.raises(RepliesError):
        main.create_app()
