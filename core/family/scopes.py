"""Family Circle scopes (spec §6.3). Enforcement at the gateway arrives in M4; the database already refuses
any scope outside GRANTABLE_SCOPES, so `move_owner_money` can never be stored."""

from __future__ import annotations

from typing import Final

GRANTABLE_SCOPES: Final = ("view_policy", "raise_claim", "track_case", "view_accounts")
DEFAULT_ON_SCOPES: Final = ("view_policy", "raise_claim", "track_case")
NEVER_GRANTABLE_SCOPES: Final = ("move_owner_money",)
