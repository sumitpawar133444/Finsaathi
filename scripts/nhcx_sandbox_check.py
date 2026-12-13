"""Check NHCX sandbox access step by step, without a public callback URL.

    python scripts/nhcx_sandbox_check.py --token-only
    python scripts/nhcx_sandbox_check.py

Reads ABDM_* and NHCX_* from the environment or .env. --token-only gets an ABDM session token (needs only the sandbox
client id and secret). Without it, the script also fetches the payer's certificate from the participant registry and,
once NHCX_PARTICIPANT_CODE and NHCX_PRIVATE_KEY_PEM are set, our own, checking that the key opens a message sealed to
our registered certificate, which is what every payer answer will need. It sends no claim and writes nothing; it
refuses non-sandbox hosts. CI runs it with the repository's ABDM secrets.
"""

from __future__ import annotations

import argparse
import sys

sys.path[:0] = [".", "services"]

from core.config import get_settings  # noqa: E402
from integrations.nhcx.client import NHCXClient, NHCXConfig, NHCXError  # noqa: E402
from integrations.nhcx.jwe import JWEError, open_message, private_key_from_pem, seal  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--token-only", action="store_true", help="only get an ABDM session token")
    args = parser.parse_args()
    settings = get_settings()
    connection = settings.nhcx_connection()
    urls = (connection.gateway_url, connection.exchange_url, connection.participant_service_url)
    if any("prod" in url for url in urls):
        sys.exit("This check runs against the NHCX sandbox only; NHCX_* URLs point at production.")
    credentials = ("ABDM_CLIENT_ID", "ABDM_CLIENT_SECRET")
    missing = [name for name in settings.nhcx_missing if name in credentials]
    if missing:
        sys.exit(f"Set {', '.join(missing)} in .env first (see the NHCX section of .env.example).")
    participant_missing = [name for name in settings.nhcx_missing if name not in credentials]
    print(f"Target: {settings.nhcx_target} ({connection.gateway_url})")
    client = NHCXClient(
        NHCXConfig(
            gateway_url=connection.gateway_url,
            exchange_url=connection.exchange_url,
            participant_service_url=connection.participant_service_url,
            cm_id=settings.nhcx_cm_id,
            client_id=connection.client_id,
            client_secret=settings.abdm_client_secret.get_secret_value(),
        )
    )
    try:
        token = client.authenticate(force=True)
        print(f"ABDM session token: ok ({len(token)} characters)")
        if args.token_only:
            return 0
        client.public_key(connection.payer_code)
        print(f"Payer certificate for {connection.payer_code}: ok")
        if participant_missing:
            print(f"Next: register as an NHCX provider participant, then set {', '.join(participant_missing)}.")
            return 0
        ours = client.public_key(connection.participant_code)
        print(f"Our certificate for {connection.participant_code}: ok")
        private = private_key_from_pem(connection.private_key())
        _, opened = open_message(seal({"check": "nhcx"}, {}, ours), private)
        if opened != {"check": "nhcx"}:
            raise JWEError("the message did not survive the round trip")
        print("NHCX_PRIVATE_KEY_PEM opens messages sealed to our registered certificate: ok")
    except (NHCXError, JWEError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 1
    print(f"Next: register {settings.public_url.rstrip('/')}/nhcx as the callback URL on the participant record.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
