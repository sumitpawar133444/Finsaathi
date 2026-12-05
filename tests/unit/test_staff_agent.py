"""The staff agent for Agent Engine and Gemini Enterprise (G6): its tools, the token hand-off from Gemini Enterprise,
the guardrail against amounts no tool gave, pickling for Agent Engine, and the registration requests from the doc."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from collections.abc import AsyncGenerator
from decimal import Decimal
from importlib import metadata
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from urllib.parse import parse_qs, urlsplit

import cloudpickle
import httpx
import pytest
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import Field

ROOT = Path(__file__).resolve().parents[2] / "gemini" / "agent_engine"
sys.path.insert(0, str(ROOT))

from finsaathi_staff import guardrail  # noqa: E402
from finsaathi_staff.agent import build_staff_agent  # noqa: E402
from finsaathi_staff.api import StaffAPI  # noqa: E402
from finsaathi_staff.config import StaffAgentConfig  # noqa: E402
from finsaathi_staff.tools import staff_token  # noqa: E402

AUTH_ID = "finsaathi-staff"
REF = "SAATHI-0123456789ABCDEF0123"
CONFIG = StaffAgentConfig(
    api_url="https://saathi.example",
    auth_id=AUTH_ID,
    model="gemini-3.8-flash",
    model_location="global",
    project="",
    timeout_seconds=5.0,
)
CASE = {
    "reference": REF,
    "figures": [
        {
            "key": "estimate",
            "label": "Hospital estimate",
            "amount": "160000.00",
            "text": "₹1,60,000",
            "source": "provider",
            "source_ref": "estimate:SYN-1",
            "observed_at": "2026-12-08T20:40:00Z",
        },
        {
            "key": "cashless_approved",
            "label": "Cashless cover from the insurer",
            "amount": "110000.00",
            "text": "₹1,10,000",
            "source": "insurer",
            "source_ref": "coverage:SYN-1",
            "observed_at": "2026-12-08T20:40:00Z",
        },
    ],
}


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"agent_engine_{name}", ROOT / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class FakeSaathi:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("authorization") != "Bearer desk-token":
            return httpx.Response(401, json={"detail": "The Google access token is not valid or has expired."})
        if request.method == "GET":
            return httpx.Response(200, json=CASE)
        return httpx.Response(422, json={"detail": [{"loc": ["body", "treatment", "diagnosis_code"], "msg": "bad"}]})


class Scripted(BaseLlm):
    model: str = "scripted"
    replies: list[Any] = Field(default_factory=list)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        yield self.replies.pop(0)


def call(name: str, **args: Any) -> LlmResponse:
    return LlmResponse(
        content=types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name=name, args=args))])
    )


def say(text: str) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


def run_turn(replies: list[LlmResponse], state: dict[str, Any], fake: FakeSaathi) -> tuple[str, list[dict[str, Any]]]:
    api = StaffAPI(CONFIG.api_url, 5.0, transport=httpx.MockTransport(fake))
    agent = build_staff_agent(CONFIG, model=Scripted(replies=replies), api=api)

    async def go() -> tuple[str, list[dict[str, Any]]]:
        runner = InMemoryRunner(agent=agent, app_name="staff-test")
        session = await runner.session_service.create_session(
            app_name="staff-test", user_id="desk@hospital.example", state=state
        )
        texts, tool_results = [], []
        async for event in runner.run_async(
            user_id="desk@hospital.example",
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text=f"What is on {REF}?")]),
        ):
            for part in event.content.parts if event.content and event.content.parts else []:
                if part.text:
                    texts.append(part.text)
                if part.function_response:
                    tool_results.append(dict(part.function_response.response or {}))
        return "".join(texts), tool_results

    return asyncio.run(go())


# --- the agent --------------------------------------------------------------------------------------------------


def test_the_agent_has_two_tools_and_none_that_writes() -> None:
    agent = build_staff_agent(CONFIG)
    names = [getattr(tool, "__name__", "") for tool in agent.tools]
    assert names == ["look_up_case", "prepare_preauth_draft"]
    assert not any(word in name for name in names for word in ("submit", "approve", "pay", "send", "accept", "file"))
    assert agent.model.client_kwargs == {"vertexai": True, "location": "global"}  # type: ignore[union-attr]
    assert not agent.sub_agents


def test_a_cited_answer_reads_the_tools_figures_with_the_staff_members_own_token() -> None:
    fake = FakeSaathi()
    text, results = run_turn(
        [call("look_up_case", case_reference=REF), say("The hospital estimate is ₹1,60,000 (provider, 8 Dec).")],
        {AUTH_ID: "desk-token"},
        fake,
    )
    assert text == "The hospital estimate is ₹1,60,000 (provider, 8 Dec)."
    assert results[0]["status"] == "ok" and results[0]["figures"][0]["source"] == "provider"
    (request,) = fake.requests
    assert request.url == f"https://saathi.example/staff/cases/{REF}"
    assert request.headers["authorization"] == "Bearer desk-token"


def test_an_amount_no_tool_gave_is_replaced_before_staff_see_it() -> None:
    text, _ = run_turn(
        [call("look_up_case", case_reference=REF), say("They will need about ₹2 lakh in total.")],
        {AUTH_ID: "desk-token"},
        FakeSaathi(),
    )
    assert text == guardrail.REFUSAL


def test_the_older_temp_prefixed_token_key_is_accepted() -> None:
    # ADK's in-memory sessions drop temp: keys on creation, so this checks the lookup itself.
    context = SimpleNamespace(state={f"temp:{AUTH_ID}": "old-runtime-token"})
    assert staff_token(context, AUTH_ID) == "old-runtime-token"  # type: ignore[arg-type]
    assert staff_token(SimpleNamespace(state={}), AUTH_ID) is None  # type: ignore[arg-type]


def test_without_a_gemini_enterprise_token_nothing_is_fetched() -> None:
    fake = FakeSaathi()
    _, results = run_turn(
        [call("look_up_case", case_reference=REF), say("Please authorise FinSaathi when prompted.")], {}, fake
    )
    assert results[0]["status"] == "not_signed_in" and fake.requests == []


def test_api_refusals_reach_the_model_as_plain_outcomes() -> None:
    fake = FakeSaathi()
    _, results = run_turn(
        [call("look_up_case", case_reference=REF), say("Ask them to authorise again.")], {AUTH_ID: "expired"}, fake
    )
    assert results[0]["status"] == "not_signed_in"
    details = dict.fromkeys(
        [
            "patient_name",
            "patient_gender",
            "patient_birth_date",
            "member_id",
            "policy_number",
            "payer_id",
            "payer_name",
            "hospital_hfr_id",
            "hospital_name",
            "doctor_hpr_id",
            "doctor_name",
            "diagnosis_icd10",
            "diagnosis_text",
            "package_code",
            "package_name",
            "admission_time",
            "expected_discharge_time",
        ],
        "x",
    )
    _, results = run_turn(
        [call("prepare_preauth_draft", case_reference=REF, **details), say("The diagnosis code is wrong.")],
        {AUTH_ID: "desk-token"},
        fake,
    )
    assert results[0] == {"status": "invalid_details", "problems": ["treatment.diagnosis_code: bad"]}
    sent = json.loads(fake.requests[-1].content)
    assert fake.requests[-1].method == "PUT" and sent["treatment"]["diagnosis_code"] == "X"


def test_the_agent_survives_pickling_for_agent_engine() -> None:
    agent = build_staff_agent(CONFIG)
    restored = cloudpickle.loads(cloudpickle.dumps(agent))
    assert [getattr(t, "__name__", "") for t in restored.tools] == ["look_up_case", "prepare_preauth_draft"]


# --- the guardrail ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        ("Estimate ₹1,60,000 and cover ₹1,10,000.", {"160000.00", "110000.00"}),
        ("Pay Rs. 20000 now", {"20000.00"}),
        ("about 1.6 lakh rupees", {"160000.00"}),
        ("₹20k at the desk", {"20000.00"}),
        ("20000 rupees", {"20000.00"}),
        ("Admitted on 2026-12-09 to bed 14, ICD S72.0, ref SAATHI-0123456789ABCDEF0123", set()),
    ],
)
def test_amounts_are_found_in_replies(text: str, amounts: set[str]) -> None:
    assert {str(a) for a in guardrail.amounts_in_text(text)} == amounts


def test_tool_results_supply_both_plain_and_written_amounts() -> None:
    found = guardrail.amounts_in_result(CASE)
    assert {Decimal("160000.00"), Decimal("110000.00")} <= found


# --- deploying and registering ----------------------------------------------------------------------------------


def test_deploy_pins_the_libraries_to_the_versions_installed_here() -> None:
    deploy = _load("deploy")
    pins = deploy.requirements()
    for name in ("google-adk", "cloudpickle"):
        assert f"{name}=={metadata.version(name)}" in pins
    aiplatform = metadata.version("google-cloud-aiplatform")
    assert f"google-cloud-aiplatform[agent_engines,adk]=={aiplatform}" in pins
    assert "GOOGLE_CLOUD_PROJECT" not in deploy.env_vars(CONFIG)


def test_the_authorization_request_follows_the_gemini_enterprise_doc() -> None:
    register = _load("register")
    target = register.Target("finsaathi-test", "123456", "global")
    url, body = register.authorization_request(target, AUTH_ID, "cid.apps.googleusercontent.com", "s3cret", ["openid"])
    assert url == (
        "https://global-discoveryengine.googleapis.com/v1alpha/projects/123456/locations/global/authorizations"
        "?authorizationId=finsaathi-staff"
    )
    assert body["name"] == "projects/123456/locations/global/authorizations/finsaathi-staff"
    oauth = body["serverSideOauth2"]
    assert (oauth["clientId"], oauth["clientSecret"], oauth["tokenUri"]) == (
        "cid.apps.googleusercontent.com",
        "s3cret",
        "https://oauth2.googleapis.com/token",
    )
    parts = urlsplit(oauth["authorizationUri"])
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == "https://accounts.google.com/o/oauth2/v2/auth"
    query = parse_qs(parts.query)
    assert query["redirect_uri"] == ["https://vertexaisearch.cloud.google.com/static/oauth/oauth.html"]
    assert {k: v[0] for k, v in query.items() if k not in ("client_id", "redirect_uri", "scope")} == {
        "include_granted_scopes": "true",
        "response_type": "code",
        "access_type": "offline",
        "prompt": "consent",
    }
    assert "%20" in oauth["authorizationUri"] or " " not in query["scope"][0]
    assert register.staff_scopes() == ["openid", "https://www.googleapis.com/auth/userinfo.email"]


def test_the_agent_registration_follows_the_gemini_enterprise_doc() -> None:
    register = _load("register")
    target = register.Target("finsaathi-test", "123456", "global")
    engine = "projects/finsaathi-test/locations/us-central1/reasoningEngines/42"
    assert target.agents_url("staff-app") == (
        "https://global-discoveryengine.googleapis.com/v1alpha/projects/finsaathi-test/locations/global/collections/"
        "default_collection/engines/staff-app/assistants/default_assistant/agents"
    )
    body = register.agent_body(target, engine, AUTH_ID)
    assert body["adkAgentDefinition"] == {"provisionedReasoningEngine": {"reasoningEngine": engine}}
    assert body["authorizationConfig"] == {
        "toolAuthorizations": ["projects/123456/locations/global/authorizations/finsaathi-staff"]
    }
    assert body["displayName"] == "FinSaathi" and "approves on their own phone" in body["description"]
    by_number = register.agent_body(target, "projects/123456/locations/us-central1/reasoningEngines/42", None)
    assert by_number["adkAgentDefinition"]["provisionedReasoningEngine"]["reasoningEngine"] == engine
    assert "authorizationConfig" not in by_number
    register.check_location("global", engine)
    register.check_location("us", engine)
    with pytest.raises(SystemExit):
        register.check_location("eu", engine)
