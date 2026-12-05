"""The FinSaathi orchestrator and its specialists (plan §3). Tools arrive with G2 (AA), G3 (NHCX) and G4 (approvals).

Two shapes over the same specialists:
- text (Agent Engine, `root_agent`): an orchestrator on the reasoning model that hands the conversation to
  sub-agents.
- voice (the gateway's live runner): one agent on the Live model does all the talking and calls the specialists as
  tools on the reasoning model. Under `run_live()` each hand-off would open a new Live connection; measured on
  1 Dec 2026, that put 4.7-6.5 s before each reply against 0.6-0.9 s without it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.tools.agent_tool import AgentTool

from gemini.agents.finsaathi.tools import check_bank_balance
from gemini.settings import get_gemini_settings

_SPECIALISTS = {
    "intake": (
        "Finds the user's language and intent, and asks for missing details one at a time.",
        "Work out the user's language (English, Hindi, Marathi or Hinglish) and what they need. "
        "Ask one short question at a time for anything missing. Never state an amount yourself.",
    ),
    "evidence": (
        "Gathers facts from Account Aggregator, the policy and NHCX eligibility.",
        "Collect facts only through your tools and keep each fact's source. Do not guess. For bank balances and bills "
        "due, call check_bank_balance. If it says consent_required, say they need to link their bank in the Saathi "
        "app first; give no figures.",
    ),
    "planner": (
        "Gets options and amounts from the deterministic decision engine and explains them.",
        "Every amount comes from a decision-engine tool result. Read amounts out; never calculate them.",
    ),
    "action": (
        "Prepares claims, pre-auths, loans and payment links, and asks for the family's approval.",
        "Prepare the action and ask for approval. Nothing is filed, accepted or sent without a valid approval token.",
    ),
    "guardrail": (
        "Refuses fund or stock advice and any number no tool returned.",
        "Decline investment advice. Remove any number that did not come from a tool result.",
    ),
}

_SPECIALIST_TOOLS: dict[str, tuple[Callable[..., Any], ...]] = {"evidence": (check_bank_balance,)}

VOICE_ROLE = """\
You are FinSaathi, on a voice call with a family facing a hospital bill or a money emergency. You do all the talking \
yourself: work out what they need and ask one short question at a time for anything missing.
Call a tool only when you need what it gives; most turns need none.
- evidence: facts from their bank accounts, the insurance policy or the insurer's eligibility answer.
- planner: options and amounts from the decision engine.
- action: prepare a claim, pre-authorisation, loan or payment link. Nothing is filed, accepted or sent without the \
family's approval.
Decline any fund or stock advice.
"""


def llm(model: str, *, live: bool) -> Gemini | str:
    """The model for one agent: a bare name uses the SDK's environment (ADC); an API key needs explicit arguments."""
    client_kwargs = get_gemini_settings().genai_client_kwargs(live=live)
    return Gemini(model=model, client_kwargs=client_kwargs) if client_kwargs else model


def specialist(name: str, model: str) -> Agent:
    description, instruction = _SPECIALISTS[name]
    return Agent(
        name=name,
        model=llm(model, live=False),
        description=description,
        instruction=instruction,
        tools=list(_SPECIALIST_TOOLS.get(name, ())),
    )


def build_root_agent(model: str) -> Agent:
    """The text channel: an orchestrator that hands each part of the conversation to a specialist."""
    return Agent(
        name="finsaathi",
        model=llm(model, live=False),
        description="FinSaathi: helps families through hospital bills and money emergencies.",
        instruction=(
            "You are FinSaathi. Hand each part of the conversation to the right sub-agent. "
            "You may read numbers that tools return; you may never produce them."
        ),
        sub_agents=[specialist(name, model) for name in _SPECIALISTS],
    )


def build_voice_agent(live_model: str, specialist_model: str, voice_rules: str) -> Agent:
    """The voice channel: one speaking agent on the Live model, with the specialists as tools on `specialist_model`."""
    return Agent(
        name="finsaathi",
        model=llm(live_model, live=True),
        description="FinSaathi: helps families through hospital bills and money emergencies.",
        instruction=f"{VOICE_ROLE}\n{voice_rules}",
        tools=[AgentTool(specialist(name, specialist_model)) for name in ("evidence", "planner", "action")],
    )


root_agent = build_root_agent(get_gemini_settings().gemini_model)
