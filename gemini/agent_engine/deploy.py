"""Deploy FinSaathi (staff) to Vertex AI Agent Engine, or update it in place (G6).

Run by hand after the tests pass (plan: agent deploys change what Gemini Enterprise users see):

  python gemini/agent_engine/deploy.py --api-url https://saathi-api.example.run.app

The agent is pickled with cloudpickle as the top-level package `finsaathi_staff` and shipped with `extra_packages`;
google-adk, google-cloud-aiplatform and cloudpickle are pinned to the versions installed here, as the Gemini
Enterprise guide asks. The resource name is written to data/agent_engine/deployed.json for register.py.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

from finsaathi_staff.agent import build_staff_agent  # noqa: E402
from finsaathi_staff.config import StaffAgentConfig  # noqa: E402

DISPLAY_NAME = "FinSaathi staff"
DESCRIPTION = "FinSaathi for hospital billing desks and insurer helplines (Gemini Enterprise custom agent)."
DEPLOYED = REPO / "data" / "agent_engine" / "deployed.json"
_PINNED = ("google-adk", "google-cloud-aiplatform", "cloudpickle", "google-genai", "httpx", "pydantic")


def requirements() -> list[str]:
    pins = {name: metadata.version(name) for name in _PINNED}
    return [
        f"google-cloud-aiplatform[agent_engines,adk]=={pins['google-cloud-aiplatform']}",
        *(f"{name}=={version}" for name, version in pins.items() if name != "google-cloud-aiplatform"),
    ]


def env_vars(config: StaffAgentConfig) -> dict[str, str]:
    # GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION are set by Agent Engine itself.
    return {
        "SAATHI_API_URL": config.api_url,
        "FINSAATHI_AUTH_ID": config.auth_id,
        "FINSAATHI_MODEL": config.model,
        "FINSAATHI_MODEL_LOCATION": config.model_location,
        "FINSAATHI_API_TIMEOUT_SECONDS": str(config.timeout_seconds),
    }


def _existing(agent_engines: Any) -> Any | None:
    for engine in agent_engines.list(filter=f'display_name="{DISPLAY_NAME}"'):
        return engine
    return None


def _smoke(remote: Any) -> None:
    """One turn without a staff token: the agent should answer and ask them to authorise, giving no case data."""
    replies = []
    for event in remote.stream_query(user_id="deploy-check", message="Look up case SAATHI-0123456789ABCDEF0123."):
        for part in (event.get("content") or {}).get("parts", []):
            if part.get("text"):
                replies.append(part["text"])
            if part.get("function_response"):
                replies.append(f"[tool] {json.dumps(part['function_response'].get('response'))[:200]}")
    print("Smoke turn:\n  " + "\n  ".join(replies or ["(no reply)"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=os.environ.get("GOOGLE_CLOUD_PROJECT", ""))
    parser.add_argument("--region", default=os.environ.get("AGENT_ENGINE_REGION", "us-central1"))
    parser.add_argument("--staging-bucket", default=os.environ.get("AGENT_ENGINE_STAGING_BUCKET", ""))
    parser.add_argument("--api-url", default=os.environ.get("SAATHI_API_PUBLIC_URL", ""))
    parser.add_argument("--auth-id", default=os.environ.get("FINSAATHI_AUTH_ID", "finsaathi-staff"))
    parser.add_argument("--model", default=os.environ.get("FINSAATHI_MODEL", "gemini-3.8-flash"))
    parser.add_argument("--min-instances", type=int, default=None)
    parser.add_argument("--max-instances", type=int, default=None)
    parser.add_argument("--allow-http", action="store_true", help="accept a non-HTTPS API URL (never for real staff)")
    parser.add_argument("--no-smoke", action="store_true")
    args = parser.parse_args(argv)

    if not args.project:
        raise SystemExit("Set --project or GOOGLE_CLOUD_PROJECT.")
    if not args.api_url or (not args.api_url.startswith("https://") and not args.allow_http):
        raise SystemExit("Give the public HTTPS URL of saathi-api with --api-url (or SAATHI_API_PUBLIC_URL).")
    bucket = args.staging_bucket or f"gs://{args.project}-agent-engine"

    import vertexai
    from vertexai import agent_engines

    vertexai.init(project=args.project, location=args.region, staging_bucket=bucket)
    config = StaffAgentConfig(
        api_url=args.api_url.rstrip("/"),
        auth_id=args.auth_id,
        model=args.model,
        model_location="global",
        project="",
        timeout_seconds=10.0,
    )
    # AdkApp is what the guide deploys; the SDK's own type hints for create/update do not list it.
    app: Any = agent_engines.AdkApp(agent=build_staff_agent(config), enable_tracing=True)
    options: dict[str, Any] = {
        "requirements": requirements(),
        # Archived relative to the working directory, so the package lands as top-level finsaathi_staff.
        "extra_packages": ["finsaathi_staff"],
        "display_name": DISPLAY_NAME,
        "description": DESCRIPTION,
        "env_vars": env_vars(config),
    }
    if args.min_instances is not None:
        options["min_instances"] = args.min_instances
    if args.max_instances is not None:
        options["max_instances"] = args.max_instances
    print("Requirements: " + ", ".join(options["requirements"]))

    os.chdir(HERE)
    existing = _existing(agent_engines)
    if existing is None:
        remote = agent_engines.create(app, **options)
    else:
        remote = agent_engines.update(resource_name=existing.resource_name, agent_engine=app, **options)
    print(f"Agent Engine: {remote.resource_name}")
    DEPLOYED.parent.mkdir(parents=True, exist_ok=True)
    DEPLOYED.write_text(
        json.dumps({"resource_name": remote.resource_name, "api_url": config.api_url, "auth_id": config.auth_id}),
        encoding="utf-8",
    )
    if not args.no_smoke:
        _smoke(remote)
    return 0


if __name__ == "__main__":
    sys.exit(main())
