"""Account Aggregator provider interface (spec §5.2).

Saathi talks to an AA only through `AAProvider`. Adapters translate their wire format into the models below, so
the consent service, normalisation and storage never see provider-specific JSON (except as the raw snapshot).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

ConsentState = Literal["INITIATED", "PENDING", "ACTIVE", "PAUSED", "REJECTED", "REVOKED", "EXPIRED"]
FetchType = Literal["ONETIME", "PERIODIC"]
SessionState = Literal["PENDING", "PARTIAL", "COMPLETED", "EXPIRED", "FAILED"]
TxnType = Literal["CREDIT", "DEBIT"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class AAError(Exception):
    """A provider call failed. `retryable` is True for timeouts and 5xx responses."""

    def __init__(self, message: str, *, code: str | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class WebhookRejected(AAError):
    """The webhook could not be authenticated or parsed. Respond 401/400 and do nothing."""


class ConsentRequest(_Frozen):
    purpose_code: str
    purpose_text: str
    fi_types: tuple[str, ...]
    consent_types: tuple[str, ...]
    data_from: date
    data_to: date
    fetch_type: FetchType
    frequency_seconds: int = Field(gt=0)
    consent_validity_seconds: int = Field(gt=0)
    data_life_seconds: int = Field(gt=0)
    redirect_url: str | None = None
    tags: tuple[str, ...] = ()
    # Pre-select these banks on the AA's screens (Setu: the `fipId` context key). Empty: the AA discovers them.
    fip_ids: tuple[str, ...] = ()


class ConsentHandle(_Frozen):
    handle: str
    status: ConsentState
    redirect_url: str
    # Some providers (Setu) use one id for both the request and the approved consent.
    consent_id: str | None = None


class ConsentStatus(_Frozen):
    handle: str
    status: ConsentState
    consent_id: str | None = None


class SessionRef(_Frozen):
    session_id: str
    consent_id: str
    status: SessionState = "PENDING"


class FITransaction(_Frozen):
    txn_id: str
    txn_date: date
    amount: Decimal = Field(gt=0)
    type: TxnType
    mode: str
    narration: str
    # Not part of the ReBIT deposit schema; adapters fill it only when the source states it explicitly.
    counterparty: str | None = None
    reference: str | None = None


class FIAccountData(_Frozen):
    masked_number: str
    account_type: str | None = None
    current_balance: Decimal
    balance_as_of: datetime
    transactions: tuple[FITransaction, ...] = ()


class FIPolicyData(_Frozen):
    insurer: str
    policy_number_masked: str
    policy_type: str
    sum_insured: Decimal
    room_rent_cap_type: Literal["none", "percent_of_sum_insured", "fixed_per_day"] = "none"
    room_rent_cap_value: Decimal | None = None
    copay_pct: Decimal = Decimal("0")
    waiting_periods: dict[str, Any] = Field(default_factory=dict)
    renewal_date: date | None = None
    clauses: tuple[tuple[str, str], ...] = ()


class FIHoldingData(_Frozen):
    """A term deposit, mutual fund folio, demat holding or similar investment, valued as the FIP reports it (M12).
    The adapter decides the asset class (a gold fund is `gold`, not `mutual_fund`)."""

    asset_class: Literal["fixed_deposit", "mutual_fund", "equity", "gold", "retirement"]
    name: str
    institution: str
    masked_ref: str
    units: Decimal | None = None
    current_value: Decimal = Field(ge=0)
    cost_value: Decimal | None = Field(default=None, ge=0)
    valued_on: date
    details: dict[str, Any] = Field(default_factory=dict)


class FIData(_Frozen):
    """One FIP account's data, decrypted and normalised. `raw` is what the provider returned for it."""

    fip_id: str
    fip_name: str
    fi_type: str
    link_ref: str | None = None
    account: FIAccountData | None = None
    policy: FIPolicyData | None = None
    holding: FIHoldingData | None = None
    raw: dict[str, Any]


class WebhookEvent(_Frozen):
    kind: Literal["consent_status", "session_status", "ignored"]
    # The provider's reference for the consent: its handle or consent id, whichever the notification carries.
    consent_ref: str
    status: str | None = None
    session_id: str | None = None
    notification_id: str | None = None
    error_code: str | None = None


class AAProvider(Protocol):
    name: str

    def create_consent(self, user_ref: str, request: ConsentRequest) -> ConsentHandle: ...
    def get_consent_status(self, handle: str) -> ConsentStatus: ...
    def revoke_consent(self, consent_id: str) -> None: ...
    def request_data(self, consent_id: str, date_from: date, date_to: date) -> SessionRef: ...
    def fetch_data(self, session: SessionRef) -> list[FIData]: ...
    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent: ...
