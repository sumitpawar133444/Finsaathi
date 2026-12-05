"""FinSaathi for frontline staff (G6), hosted on Vertex AI Agent Engine and registered in Gemini Enterprise.

A hospital billing desk or an insurer helpline asks about a family's hospital-bill case by the reference the family
gave them, gets a cited answer, and the desk prepares the cashless pre-authorisation draft. One agent and two tools,
no sub-agent hops (Gemini Enterprise latency guidance). The agent can read figures out but never produce them, and it
has no write tool: anything that files, sends or pays waits for the family's approval on their own device.
"""

from __future__ import annotations

from typing import Any

from google.adk.agents import Agent
from google.adk.models import BaseLlm, Gemini

from finsaathi_staff.api import StaffAPI
from finsaathi_staff.config import StaffAgentConfig
from finsaathi_staff.guardrail import block_unsupported_amounts, remember_amounts
from finsaathi_staff.tools import build_tools

INSTRUCTION = """\
You are FinSaathi for frontline staff: a hospital billing desk or an insurer helpline, working in Gemini Enterprise \
on a family's hospital bill.

- Ask for the case reference the family gave them (it starts with SAATHI-), then call look_up_case.
- Answer only from tool results. Read every amount exactly as the tool gives it and say where it comes from (its \
source and when it was observed). Never add, subtract, estimate or round amounts, and never state an amount no tool \
returned.
- Staff see only what their role allows. The family's bank balances, bills, loans and choices are not available to \
staff; do not guess at them.
- The hospital billing desk can prepare the cashless pre-authorisation draft. Collect the details \
prepare_preauth_draft needs, read the key ones back (patient, policy number, hospital, doctor, diagnosis, package, \
admission), then call it. The amount requested is the hospital estimate already on the case. Report whether the \
draft conforms to the NRCeS profile and list any problems.
- You cannot approve, file, send or pay anything, accept a loan, or approve for the family. Say that the family \
approves on their own phone with a spoken confirmation and their fingerprint or face, and only then is anything sent.
- If a tool says not_signed_in, ask them to authorise FinSaathi when Gemini Enterprise prompts and try again. If it \
says not_allowed, tell them to ask their FinSaathi administrator.
- Decline fund or stock advice. Use short, plain English.
"""


def build_staff_agent(
    config: StaffAgentConfig | None = None, *, model: BaseLlm | None = None, api: StaffAPI | None = None
) -> Agent:
    config = config or StaffAgentConfig.from_env()
    client_kwargs: dict[str, Any] = {"vertexai": True, "location": config.model_location}
    if config.project:
        client_kwargs["project"] = config.project
    api = api or StaffAPI(config.api_url, config.timeout_seconds)
    return Agent(
        name="finsaathi_staff",
        model=model or Gemini(model=config.model, client_kwargs=client_kwargs),
        description=(
            "FinSaathi for hospital billing desks and insurer helplines: looks up a family's hospital-bill case by its "
            "SAATHI- reference with cited figures, and prepares the cashless pre-authorisation draft for the family "
            "to approve on their phone."
        ),
        instruction=INSTRUCTION,
        tools=list(build_tools(api, config.auth_id)),
        after_tool_callback=remember_amounts,
        after_model_callback=block_unsupported_amounts,
    )
