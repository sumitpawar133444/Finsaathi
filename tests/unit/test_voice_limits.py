"""Voice session limits (G7): billed tokens from usage reports, the per-session meter and its caps, and the prices in
config/rules/voice_session.yaml. The gateway's use of them is in test_voice_gateway.py."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from google.genai import types

from voice_gateway.limits import SessionMeter, billed_tokens, session_rules

AUDIO, TEXT = types.MediaModality.AUDIO, types.MediaModality.TEXT


def detail(modality: types.MediaModality, count: int) -> types.ModalityTokenCount:
    return types.ModalityTokenCount(modality=modality, token_count=count)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_prices_are_googles_gemini_3_8_live_rates() -> None:
    rules = session_rules()
    assert rules.model == "gemini-3.8-live" and rules.audio_tokens_per_second == 25
    assert {k: str(v) for k, v in rules.prices.items()} == {
        "input_text": "0.75",
        "input_audio": "3.0",
        "input_video": "1.0",
        "output_text": "4.5",
        "output_audio": "12.0",
    }


def test_adk_and_live_usage_shapes_are_both_billed_by_modality() -> None:
    adk = types.GenerateContentResponseUsageMetadata(
        prompt_token_count=742,
        prompt_tokens_details=[detail(AUDIO, 139), detail(TEXT, 603)],
        candidates_token_count=373,
        candidates_tokens_details=[detail(AUDIO, 238), detail(TEXT, 135)],
    )
    assert billed_tokens(adk) == {"input_audio": 139, "input_text": 603, "output_audio": 238, "output_text": 135}
    live = types.UsageMetadata(
        prompt_token_count=100, response_token_count=50, response_tokens_details=[detail(TEXT, 50)]
    )
    # A total with no breakdown is counted at the dearer audio rate, so the meter never under-counts.
    assert billed_tokens(live) == {"input_audio": 100, "output_text": 50}
    thinking = types.GenerateContentResponseUsageMetadata(prompt_token_count=10, thoughts_token_count=7)
    assert billed_tokens(thinking) == {"input_audio": 10, "output_text": 7}


def test_each_turns_usage_is_priced_and_added_up() -> None:
    meter = SessionMeter(session_rules())
    usage = types.GenerateContentResponseUsageMetadata(
        prompt_token_count=1000,
        prompt_tokens_details=[detail(AUDIO, 400), detail(TEXT, 600)],
        candidates_token_count=300,
        candidates_tokens_details=[detail(AUDIO, 300)],
    )
    meter.usage(usage)
    meter.turn_complete()
    # 400 x $3 + 600 x $0.75 + 300 x $12 per million = $0.00525
    assert meter.cost == Decimal("0.0052") and meter.cost_basis == "usage" and meter.turns == 1
    meter.usage(usage)
    meter.turn_complete()
    assert meter.cost == Decimal("0.0105")


def test_a_turn_without_usage_is_estimated_from_measured_audio_with_its_context() -> None:
    meter = SessionMeter(session_rules())
    meter.audio_in(32_000 * 4)  # 4 s of 16 kHz 16-bit input
    meter.audio_out(48_000 * 2, 24_000)  # 2 s of 24 kHz output
    meter.turn_complete()
    assert meter.tokens == {"input_audio": 100, "output_audio": 50}
    meter.audio_out(48_000, 24_000)  # 1 s more: the context is now 4 s in + 2 s out
    meter.turn_complete()
    assert meter.tokens == {"input_audio": 250, "output_audio": 75}
    assert meter.cost_basis == "estimate"
    meter.usage(types.GenerateContentResponseUsageMetadata(prompt_token_count=10))
    meter.turn_complete()
    assert meter.cost_basis == "mixed"


def test_caps_end_the_session_in_order_and_warn_once() -> None:
    rules = session_rules()
    small = replace(
        rules,
        caps=replace(
            rules.caps, max_cost_usd=Decimal("0.01"), max_session_seconds=60, max_input_audio_seconds=10, max_turns=3
        ),
    )
    clock = Clock()
    meter = SessionMeter(small, clock=clock)
    assert meter.exceeded() is None and not meter.warning_due()
    clock.now = 50  # past 80% of the minute
    assert meter.warning_due() and not meter.warning_due()
    clock.now = 61
    assert meter.exceeded() == "duration_cap"
    meter = SessionMeter(small, clock=Clock())
    meter.audio_in(32_000 * 10)
    assert meter.exceeded() == "input_audio_cap"
    meter = SessionMeter(small, clock=Clock())
    for _ in range(3):
        meter.usage(types.GenerateContentResponseUsageMetadata(prompt_token_count=1))
        meter.turn_complete()
    assert meter.exceeded() == "turns_cap"
    meter.usage(types.GenerateContentResponseUsageMetadata(candidates_token_count=1000))
    assert meter.exceeded() == "cost_cap"
