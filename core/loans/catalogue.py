"""The lender catalogue (config/rules/lenders.yaml): published rate ranges, fees and limits, validated on load.

Every model forbids unknown fields, so a commission, payout or margin can never be stored next to a product, let alone
reach the ranking (AGENTS rule 3). Loaded once at startup (saathi_api.main) so a broken file fails fast.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from core.rules import RuleFileError, load_rule_file

Category = Literal["personal", "car", "two_wheeler", "home"]
CATEGORIES: Final[tuple[Category, ...]] = ("personal", "car", "two_wheeler", "home")
RULES_SOURCE: Final = "config/rules/lenders.yaml"

Pct = Decimal
Rupees = Decimal


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _https(url: str) -> str:
    if not url.startswith("https://"):
        raise ValueError(f"{url!r} must be an https:// link to the lender's own page")
    return url


class FeeSlab(_Strict):
    """One fee rule: a percentage of the loan (floored and capped) or a flat amount, each as a best-worst range.
    `up_to_inr` is the largest loan the slab covers; None for the open-ended last slab."""

    up_to_inr: Rupees | None = Field(default=None, gt=0)
    pct_min: Pct | None = Field(default=None, ge=0, le=10)
    pct_max: Pct | None = Field(default=None, ge=0, le=10)
    min_inr: Rupees | None = Field(default=None, ge=0)
    max_inr: Rupees | None = Field(default=None, ge=0)
    flat_inr_min: Rupees | None = Field(default=None, ge=0)
    flat_inr_max: Rupees | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        pct = self.pct_min is not None or self.pct_max is not None
        flat = self.flat_inr_min is not None or self.flat_inr_max is not None
        if pct == flat:
            raise ValueError("a fee is either pct_min/pct_max or flat_inr_min/flat_inr_max")
        if pct:
            if self.pct_min is None or self.pct_max is None or self.pct_min > self.pct_max:
                raise ValueError("pct_min and pct_max are both needed, pct_min <= pct_max")
            if self.min_inr is not None and self.max_inr is not None and self.min_inr > self.max_inr:
                raise ValueError("min_inr must not be above max_inr")
        else:
            if self.flat_inr_min is None or self.flat_inr_max is None or self.flat_inr_min > self.flat_inr_max:
                raise ValueError("flat_inr_min and flat_inr_max are both needed, min <= max")
            if self.min_inr is not None or self.max_inr is not None:
                raise ValueError("min_inr and max_inr only apply to a percentage fee")
        return self


class ProcessingFee(_Strict):
    plus_gst: bool
    slabs: tuple[FeeSlab, ...] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _single_rule(cls, data: Any) -> Any:
        """`{pct_min: ..., plus_gst: true}` is shorthand for one open-ended slab."""
        if isinstance(data, dict) and "slabs" not in data:
            rule = {key: value for key, value in data.items() if key != "plus_gst"}
            return {"plus_gst": data.get("plus_gst"), "slabs": [rule]}
        return data

    @model_validator(mode="after")
    def _slabs_in_order(self) -> Self:
        *bounded, last = self.slabs
        if last.up_to_inr is not None:
            raise ValueError("the last fee slab must be open-ended (no up_to_inr)")
        limits = [slab.up_to_inr for slab in bounded if slab.up_to_inr is not None]
        if len(limits) != len(bounded):
            raise ValueError("only the last fee slab may be open-ended")
        if limits != sorted(limits) or len(set(limits)) != len(limits):
            raise ValueError("fee slabs must go up in up_to_inr")
        return self

    def slab_for(self, principal: Decimal) -> FeeSlab:
        return next(slab for slab in self.slabs if slab.up_to_inr is None or principal <= slab.up_to_inr)


class Product(_Strict):
    category: Category
    name: str = Field(min_length=1, max_length=80)
    rate_min_pct: Pct = Field(gt=0, le=60)
    rate_max_pct: Pct | None = Field(default=None, gt=0, le=60)
    rate_basis: Literal["advertised", "disclosed_range"]
    rate_note: str | None = None
    processing_fee: ProcessingFee
    tenure_months_min: int | None = Field(default=None, ge=1, le=480)
    tenure_months_max: int | None = Field(default=None, ge=1, le=480)
    amount_min: Rupees | None = Field(default=None, gt=0)
    amount_max: Rupees | None = Field(default=None, gt=0)
    url: str
    also_from: tuple[str, ...] = ()
    last_verified: date

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        _https(self.url)
        for url in self.also_from:
            _https(url)
        if self.rate_max_pct is not None and self.rate_min_pct > self.rate_max_pct:
            raise ValueError("rate_min_pct must not be above rate_max_pct")
        if self.tenure_months_min and self.tenure_months_max and self.tenure_months_min > self.tenure_months_max:
            raise ValueError("tenure_months_min must not be above tenure_months_max")
        if self.amount_min and self.amount_max and self.amount_min > self.amount_max:
            raise ValueError("amount_min must not be above amount_max")
        return self


class Lender(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1, max_length=60)
    kind: Literal["bank", "nbfc", "hfc"]
    website: str
    products: tuple[Product, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _https_site(self) -> Self:
        _https(self.website)
        return self


class TenureLimits(_Strict):
    min: int = Field(ge=1)
    max: int = Field(le=480)


class Catalogue(_Strict):
    source: str = Field(min_length=1)
    last_verified: date
    disclaimer: str = Field(min_length=1)
    ranking: Literal["worst_case_total_cost"]
    ranking_rationale: str = Field(min_length=1)
    gst_pct: Pct = Field(ge=0, le=50)
    gst_source: str = Field(min_length=1)
    default_tenure_months: dict[Category, int]
    tenure_months_limits: TenureLimits
    lenders: tuple[Lender, ...]

    @model_validator(mode="after")
    def _complete(self) -> Self:
        ids = [lender.id for lender in self.lenders]
        if len(set(ids)) != len(ids):
            raise ValueError("lender ids must be unique")
        if set(self.default_tenure_months) != set(CATEGORIES):
            raise ValueError(f"default_tenure_months needs each of {list(CATEGORIES)}")
        limits = self.tenure_months_limits
        if limits.min > limits.max or not all(
            limits.min <= t <= limits.max for t in self.default_tenure_months.values()
        ):
            raise ValueError("default tenures must sit inside tenure_months_limits")
        return self

    def products(self, category: Category) -> list[tuple[Lender, Product]]:
        return [(lender, p) for lender in self.lenders for p in lender.products if p.category == category]


def parse_catalogue(data: dict[str, Any]) -> Catalogue:
    try:
        return Catalogue.model_validate(data)
    except ValidationError as error:
        raise RuleFileError(f"lenders.yaml: {error}") from None


@lru_cache
def load_catalogue() -> Catalogue:
    return parse_catalogue(load_rule_file("lenders"))
