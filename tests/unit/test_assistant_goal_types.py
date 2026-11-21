"""Goal type from chat words (config/rules/goal_types.yaml) and "show my goals" phrasing (intents.yaml goal_summary)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from core.assistant.goal_types import asks_about_goals, goal_type_of, goal_type_rules, parse_goal_types
from core.assistant.intents import Intent, classify
from core.decision.goals import GOAL_TYPES
from core.rules import RuleFileError, load_rule_file


@pytest.mark.parametrize(
    ("text", "goal_type"),
    [
        ("I want to save 10 lakh for a car by December 2028", "vehicle"),
        ("saving for a new bike", "vehicle"),
        ("scooter by 2027", "vehicle"),
        ("down payment for a house", "home"),
        ("a flat in Pune", "home"),
        ("my daughter's college fees", "education"),
        ("school admission", "education"),
        ("shaadi ke liye paise jodna", "wedding"),
        ("my wedding next year", "wedding"),
        ("a holiday in Goa", "travel"),
        ("trip to Manali", "travel"),
        ("I want to retire early", "retirement"),
        ("build an emergency fund", "emergency_fund"),
        ("emergency savings for the house", "emergency_fund"),
        ("pay off my personal loan", "debt_repayment"),
        ("clear my debt", "debt_repayment"),
        ("a new iPhone", "custom"),
        ("", "custom"),
        (None, "custom"),
        # Hindi and Marathi: whole words, so कार inside सरकार is not a car.
        ("मुझे कार के लिए 5 लाख बचाने हैं", "vehicle"),
        ("सरकार की योजना में बचत", "custom"),
        ("मला लग्नासाठी पैसे साठवायचे आहेत", "wedding"),
        ("घरासाठी बचत करायची आहे", "home"),
        ("बेटी की पढ़ाई के लिए", "education"),
    ],
)
def test_goal_type_from_words(text: str | None, goal_type: str) -> None:
    assert goal_type_of(text) == goal_type


def test_every_type_except_custom_has_words_in_order() -> None:
    types = [rule.type for rule in goal_type_rules()]
    assert set(types) == set(GOAL_TYPES) - {"custom"}
    assert types[0] == "emergency_fund", "v1 checks emergency before home, vehicle and the rest"


def test_bad_goal_type_files_are_refused() -> None:
    data: dict[str, Any] = copy.deepcopy(load_rule_file("goal_types"))
    data["types"].append({"type": "yacht", "words": {"en": ["yacht"]}})
    with pytest.raises(RuleFileError, match="yacht"):
        parse_goal_types(data)
    data = copy.deepcopy(load_rule_file("goal_types"))
    data["types"][0]["words"]["hi"] = ["emergency"]
    with pytest.raises(RuleFileError, match="wrong script"):
        parse_goal_types(data)
    data = copy.deepcopy(load_rule_file("goal_types"))
    data["types"].append(copy.deepcopy(data["types"][0]))
    with pytest.raises(RuleFileError, match="twice"):
        parse_goal_types(data)


@pytest.mark.parametrize(
    "text",
    [
        "show my goals",
        "How are my goals doing?",
        "goal progress",
        "mere goals dikhao",
        "मेरे लक्ष्य दिखाओ",
        "माझी ध्येये दाखवा",
    ],
)
def test_questions_about_saved_goals(text: str) -> None:
    assert classify(text) is Intent.GOAL
    assert asks_about_goals(text)


@pytest.mark.parametrize(
    "text", ["I want to save 10 lakh for a car by 2028", "My goal is a car", "save for a trip", "goalkeeper"]
)
def test_new_goals_are_not_summary_questions(text: str) -> None:
    assert not asks_about_goals(text)
