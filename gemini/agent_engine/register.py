"""Register FinSaathi (staff) in a Gemini Enterprise app as a custom ADK agent on Agent Engine (G6).

Follows "Register and manage ADK agents hosted on Agent Runtime" (cloud.google.com/gemini/enterprise/docs/
register-and-manage-an-adk-agent, read 2 Dec 2026), REST v1alpha:
- `authorization`: POST .../projects/PROJECT_NUMBER/locations/LOCATION/authorizations?authorizationId=AUTH_ID with
  serverSideOauth2 {clientId, clientSecret, authorizationUri, tokenUri}. The OAuth client is a Web application client
  with the two vertexaisearch.cloud.google.com redirect URIs; its id and secret are read from STAFF_OAUTH_CLIENT_ID and
  STAFF_OAUTH_CLIENT_SECRET (environment or .env, never arguments), and the scopes from config/rules/staff.yaml.
- `agent`: POST .../engines/APP_ID/assistants/default_assistant/agents with
  adkAgentDefinition.provisionedReasoningEngine and authorizationConfig.toolAuthorizations; an agent with the same
  display name is updated with PATCH instead.
- `list` and `delete AGENT_ID`.

Registering uses one unit of the pooled daily agent-creation quota (Standard or Plus licences; Frontline licences give
none), so run it as an admin with a Standard or Plus licence. Frontline staff then use the agent once it is shared.

  python gemini/agent_engine/register.py authorization
  python gemini/agent_engine/register.py agent --app-id APP_ID
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

import httpx
import yaml

REPO = Path(__file__).resolve().parents[2]
DEPLOYED = REPO / "data" / "agent_engine" / "deployed.json"
REDIRECT_URI = "https://vertexaisearch.cloud.google.com/static/oauth/oauth.html"
AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"
DISPLAY_NAME = "FinSaathi"
DESCRIPTION = (
    "For hospital billing desks and insurer helplines. Give the family's case reference (SAATHI-...) to see the "
    "hospital bill, cashless cover and pre-authorisation status with sources, and prepare the cashless "
    "pre-authorisation draft. Nothing is sent or paid until the family approves on their own phone."
)


@dataclass(frozen=True)
class Target:
    project_id: str
    project_number: str
    location: str  # the Gemini Enterprise app's multi-region: global, us or eu

    @property
    def base(self) -> str:
        return f"https://{self.location}-discoveryengine.googleapis.com/v1alpha"

    def agents_url(self, app_id: str) -> str:
        return (
            f"{self.base}/projects/{self.project_id}/locations/{self.location}/collections/default_collection/"
            f"engines/{app_id}/assistants/default_assistant/agents"
        )

    def authorization_name(self, auth_id: str) -> str:
        return f"projects/{self.project_number}/locations/{self.location}/authorizations/{auth_id}"


def staff_scopes() -> list[str]:
    rules = yaml.safe_load((REPO / "config" / "rules" / "staff.yaml").read_text(encoding="utf-8"))
    return ["openid", *rules["required_scopes"]]


def authorization_uri(client_id: str, scopes: list[str]) -> str:
    """The doc's template: redirect to the static oauth.html page, offline access, consent prompt."""
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "scope": " ".join(scopes),
            "include_granted_scopes": "true",
            "response_type": "code",
            "access_type": "offline",
            "prompt": "consent",
        },
        quote_via=quote,
    )
    return f"{AUTHORIZATION_ENDPOINT}?{query}"


def authorization_request(
    target: Target, auth_id: str, client_id: str, client_secret: str, scopes: list[str]
) -> tuple[str, dict[str, Any]]:
    url = (
        f"{target.base}/projects/{target.project_number}/locations/{target.location}/authorizations"
        f"?authorizationId={quote(auth_id, safe='')}"
    )
    body = {
        "name": target.authorization_name(auth_id),
        "serverSideOauth2": {
            "clientId": client_id,
            "clientSecret": client_secret,
            "authorizationUri": authorization_uri(client_id, scopes),
            "tokenUri": TOKEN_URI,
        },
    }
    return url, body


def agent_body(
    target: Target, reasoning_engine: str, auth_id: str | None, icon_uri: str | None = None
) -> dict[str, Any]:
    # Agent Engine names the resource by project number; the doc's body names it by project id.
    by_number = f"projects/{target.project_number}/"
    if reasoning_engine.startswith(by_number):
        reasoning_engine = f"projects/{target.project_id}/" + reasoning_engine.removeprefix(by_number)
    body: dict[str, Any] = {
        "displayName": DISPLAY_NAME,
        "description": DESCRIPTION,
        "adkAgentDefinition": {"provisionedReasoningEngine": {"reasoningEngine": reasoning_engine}},
    }
    if icon_uri:
        body["icon"] = {"uri": icon_uri}
    if auth_id:
        body["authorizationConfig"] = {"toolAuthorizations": [target.authorization_name(auth_id)]}
    return body


def check_location(app_location: str, reasoning_engine: str) -> None:
    """The doc's compatibility table: a global app takes any region, us takes us-*, eu takes europe-*."""
    region = reasoning_engine.split("/locations/")[1].split("/")[0]
    allowed = {"global": "", "us": "us-", "eu": "europe-"}[app_location]
    if not region.startswith(allowed):
        raise SystemExit(f"An app in {app_location} cannot use an Agent Engine in {region}.")


# --- calling the API --------------------------------------------------------------------------------------------


def _token() -> str:
    import google.auth
    import google.auth.transport.requests

    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    credentials.refresh(google.auth.transport.requests.Request())  # type: ignore[no-untyped-call]
    return str(credentials.token)


def _headers(project_id: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {_token()}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id,
    }


def _project_number(project_id: str) -> str:
    response = httpx.get(
        f"https://cloudresourcemanager.googleapis.com/v1/projects/{project_id}", headers=_headers(project_id)
    )
    response.raise_for_status()
    return str(response.json()["projectNumber"])


def _show(response: httpx.Response) -> dict[str, Any]:
    try:
        body: dict[str, Any] = response.json()
    except ValueError:
        body = {"text": response.text}
    if response.status_code >= 400:
        raise SystemExit(
            f"{response.request.method} {response.request.url} -> {response.status_code}\n{json.dumps(body)}"
        )
    return body


def _env(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        env_file = REPO / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                key, _, raw = line.partition("=")
                if key.strip() == name:
                    value = raw.strip().strip('"').strip("'")
    if not value:
        raise SystemExit(f"Set {name} (in the environment or .env).")
    return value


def _deployed() -> str | None:
    if DEPLOYED.exists():
        name: str = json.loads(DEPLOYED.read_text(encoding="utf-8"))["resource_name"]
        return name
    return None


def create_authorization(target: Target, auth_id: str) -> None:
    url, body = authorization_request(
        target, auth_id, _env("STAFF_OAUTH_CLIENT_ID"), _env("STAFF_OAUTH_CLIENT_SECRET"), staff_scopes()
    )
    response = httpx.post(url, headers=_headers(target.project_id), json=body, timeout=60)
    if response.status_code == 409:
        # TODO(verify): the doc gives no update call for authorization resources; recreate it in the console.
        print(f"Authorization {target.authorization_name(auth_id)} already exists; left as it is.")
        return
    created = _show(response)
    print(f"Created authorization {created.get('name', target.authorization_name(auth_id))}")


def register_agent(
    target: Target, app_id: str, reasoning_engine: str, auth_id: str | None, icon_uri: str | None
) -> None:
    check_location(target.location, reasoning_engine)
    headers = _headers(target.project_id)
    url = target.agents_url(app_id)
    listed = _show(httpx.get(url, headers=headers, timeout=60))
    existing = next((a for a in listed.get("agents", []) if a.get("displayName") == DISPLAY_NAME), None)
    body = agent_body(target, reasoning_engine, auth_id, icon_uri)
    if existing is None:
        created = _show(httpx.post(url, headers=headers, json=body, timeout=60))
        print(f"Registered {created.get('name')}")
    else:
        updated = _show(httpx.patch(f"{target.base}/{existing['name']}", headers=headers, json=body, timeout=60))
        print(f"Updated {updated.get('name', existing['name'])}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=os.environ.get("GOOGLE_CLOUD_PROJECT", ""))
    parser.add_argument("--location", default="global", choices=["global", "us", "eu"], help="the app's multi-region")
    parser.add_argument("--auth-id", default=os.environ.get("FINSAATHI_AUTH_ID", "finsaathi-staff"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("authorization", help="create the OAuth authorization resource")
    agent = sub.add_parser("agent", help="register or update the agent in the app")
    agent.add_argument("--app-id", required=True)
    agent.add_argument("--reasoning-engine", default=None, help="defaults to the last deploy's resource name")
    agent.add_argument("--icon-uri", default=None)
    agent.add_argument("--no-authorization", action="store_true")
    listing = sub.add_parser("list", help="list the agents in the app")
    listing.add_argument("--app-id", required=True)
    delete = sub.add_parser("delete", help="remove an agent from the app")
    delete.add_argument("--app-id", required=True)
    delete.add_argument("agent_id")
    args = parser.parse_args(argv)

    project = args.project or _env("GOOGLE_CLOUD_PROJECT")
    target = Target(project, _project_number(project), args.location)
    if args.command == "authorization":
        create_authorization(target, args.auth_id)
    elif args.command == "agent":
        engine = args.reasoning_engine or _deployed()
        if not engine:
            raise SystemExit("Deploy first (gemini/agent_engine/deploy.py) or pass --reasoning-engine.")
        register_agent(target, args.app_id, engine, None if args.no_authorization else args.auth_id, args.icon_uri)
    elif args.command == "list":
        listed = _show(httpx.get(target.agents_url(args.app_id), headers=_headers(project), timeout=60))
        for item in listed.get("agents", []):
            print(item.get("name"), "|", item.get("displayName"), "|", item.get("state", ""))
    else:
        url = f"{target.agents_url(args.app_id)}/{quote(args.agent_id, safe='')}"
        print(json.dumps(_show(httpx.delete(url, headers=_headers(project), timeout=60))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
