"""Run the Setu AA sandbox end to end, by polling, so no public webhook URL is needed.

    python scripts/setu_sandbox_check.py --token-only
    python scripts/setu_sandbox_check.py --phone 9999999999

Reads SETU_* from the environment or .env. Creates a consent from a Saathi template, prints Setu's consent screen
URL (choose "Setu FIP-2" there; its OTP is 123456), waits for approval, starts a data session, waits for the data and
prints what the adapter made of it: masked account numbers, balances and transaction counts. Writes nothing to the
database; with --revoke it revokes the consent at the end.
"""

from __future__ import annotations

import argparse
import sys
import time

sys.path[:0] = [".", "services"]

from core.clock import get_clock  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.consent.templates import get_template  # noqa: E402
from integrations.aa.provider import AAError, SessionRef  # noqa: E402
from integrations.aa.setu import SandboxAAProvider, SetuConfig  # noqa: E402

POLL_SECONDS = 5


def provider(redirect_url: str) -> SandboxAAProvider:
    settings = get_settings()
    missing = [
        name
        for name, value in (
            ("SETU_CLIENT_ID", settings.setu_client_id),
            ("SETU_CLIENT_SECRET", settings.setu_client_secret),
            ("SETU_PRODUCT_INSTANCE_ID", settings.setu_product_instance_id),
        )
        if not value
    ]
    if missing:
        sys.exit(f"Set {', '.join(missing)} (from the Bridge) in .env first.")
    return SandboxAAProvider(
        SetuConfig(
            base_url=settings.setu_base_url,
            token_url=settings.setu_token_url,
            client_id=settings.setu_client_id,
            client_secret=settings.setu_client_secret,
            product_instance_id=settings.setu_product_instance_id,
            redirect_url=redirect_url,
            # Only the webhook route checks this; polling never uses it.
            webhook_token=settings.setu_webhook_token or "unused-when-polling",
        )
    )


def wait_for_approval(aa: SandboxAAProvider, handle: str, deadline: float) -> str | None:
    last = None
    while time.monotonic() < deadline:
        status = aa.get_consent_status(handle)
        if status.status != last:
            print(f"  consent {status.status}")
            last = status.status
        if status.status == "ACTIVE":
            return status.consent_id or handle
        if status.status in ("REJECTED", "REVOKED", "EXPIRED"):
            return None
        time.sleep(POLL_SECONDS)
    print("  gave up waiting for approval")
    return None


def wait_for_data(aa: SandboxAAProvider, session: SessionRef, deadline: float) -> None:
    while time.monotonic() < deadline:
        try:
            fi = aa.fetch_data(session)
        except AAError as error:
            if error.code in ("PENDING", None):
                time.sleep(POLL_SECONDS)
                continue
            print(f"  data session {error.code}: {error}")
            return
        print(f"  {len(fi)} account(s) delivered")
        for item in fi:
            account = item.account
            if account is None:
                print(f"  - {item.fip_id} {item.fi_type}: kept raw (not normalised yet)")
                continue
            dates = sorted(txn.txn_date for txn in account.transactions)
            span = f"{dates[0]}..{dates[-1]}" if dates else "no transactions"
            print(
                f"  - {item.fip_id} {item.fi_type} {account.masked_number}: balance {account.current_balance} "
                f"as of {account.balance_as_of:%Y-%m-%d %H:%M}, {len(account.transactions)} transactions ({span})"
            )
        return
    print("  gave up waiting for data")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--token-only", action="store_true", help="only check the Bridge credentials")
    parser.add_argument("--phone", help="10-digit mobile for the consent (VUA); Setu sends its OTP there")
    parser.add_argument("--template", default="cashflow_alerts", help="a template in config/rules/aa_consents.yaml")
    parser.add_argument("--redirect", default="https://setu.co", help="where Setu sends the browser afterwards")
    parser.add_argument("--wait-minutes", type=float, default=10)
    parser.add_argument("--revoke", action="store_true", help="revoke the consent at the end")
    args = parser.parse_args()

    aa = provider(args.redirect)
    try:
        aa.authenticate()
    except AAError as error:
        print(f"Token: refused ({error.code}: {error})")
        return 1
    print("Token: OK")
    if args.token_only:
        return 0
    if not args.phone:
        parser.error("--phone is required unless --token-only")

    request = get_template(args.template).build_request(get_clock().today(), args.redirect)
    handle = aa.create_consent(args.phone, request)
    print(f"Consent {handle.handle}: {handle.status}")
    print(f"  Open and approve (Setu FIP-2, OTP 123456):\n  {handle.redirect_url}")
    deadline = time.monotonic() + args.wait_minutes * 60
    consent_id = wait_for_approval(aa, handle.handle, deadline)
    if consent_id is None:
        return 1
    session = aa.request_data(consent_id, request.data_from, request.data_to)
    print(f"Data session {session.session_id}: {session.status}")
    wait_for_data(aa, session, deadline)
    if args.revoke:
        aa.revoke_consent(consent_id)
        print("Consent revoked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
