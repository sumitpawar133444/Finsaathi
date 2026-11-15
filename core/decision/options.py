"""Option scoring (ported from v1's rankOptions). Cost, risk, time and effort only.

`OptionMetrics` forbids any other field, so commission, payout or margin cannot reach the scorer even by accident
(AGENTS rule 3). Weights: config/rules/option_scoring.yaml.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from core.rules import load_rule_file

Risk = Literal["low", "medium", "high"]


class OptionMetrics(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    extra_cost: Decimal = Field(ge=0, description="What this option costs on top of the bill (interest, fees)")
    risk: Risk
    time_to_funds_days: int = Field(ge=0)
    effort_steps: int = Field(ge=0)


@dataclass(frozen=True)
class Guardrail:
    rule: str
    passed: bool
    detail: str
    blocking: bool = True


@dataclass(frozen=True)
class OptionDraft:
    key: str
    label: str
    summary: str
    metrics: OptionMetrics
    guardrails: tuple[Guardrail, ...] = ()
    writes: tuple[str, ...] = ()
    data: dict[str, Any] = field(default_factory=dict)
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScoredOption:
    draft: OptionDraft
    components: dict[str, Decimal]
    total: Decimal
    feasible: bool
    recommended: bool


@dataclass(frozen=True)
class ScoringRules:
    weights: dict[str, Decimal]
    risk_points: dict[str, Decimal]
    time_points_per_day: Decimal
    effort_points_per_step: Decimal


@lru_cache
def scoring_rules() -> ScoringRules:
    data = load_rule_file("option_scoring")
    return ScoringRules(
        weights={key: Decimal(str(value)) for key, value in data["weights"].items()},
        risk_points={key: Decimal(str(value)) for key, value in data["risk_points"].items()},
        time_points_per_day=Decimal(str(data["time_points_per_day"])),
        effort_points_per_step=Decimal(str(data["effort_points_per_step"])),
    )


def _clamp(value: Decimal) -> Decimal:
    return min(Decimal(100), max(Decimal(0), value))


def score_options(drafts: list[OptionDraft], rules: ScoringRules | None = None) -> list[ScoredOption]:
    config = rules or scoring_rules()
    max_cost = max((draft.metrics.extra_cost for draft in drafts), default=Decimal(0))
    scored = []
    for draft in drafts:
        metrics = draft.metrics
        components = {
            "cost": Decimal(100) if max_cost == 0 else _clamp(100 * (1 - metrics.extra_cost / max_cost)),
            "risk": config.risk_points[metrics.risk],
            "time": _clamp(100 - metrics.time_to_funds_days * config.time_points_per_day),
            "effort": _clamp(100 - metrics.effort_steps * config.effort_points_per_step),
        }
        total = sum((components[key] * config.weights[key] for key in components), Decimal(0))
        feasible = all(guardrail.passed or not guardrail.blocking for guardrail in draft.guardrails)
        rounded = {key: value.quantize(Decimal("0.1")) for key, value in components.items()}
        scored.append(ScoredOption(draft, rounded, total.quantize(Decimal("0.1")), feasible, False))
    scored.sort(key=lambda option: (not option.feasible, -option.total, option.draft.key))
    if scored and scored[0].feasible:
        best = scored[0]
        scored[0] = ScoredOption(best.draft, best.components, best.total, True, True)
    return scored
