"""Did the gateway hear the key details, and did the agent read them back? Deterministic and lexical.

- amount: every amount in the text is read with the spoken-confirmation parser (core/approvals/spoken.py), so
  "1,10,000", "ek lakh das hazaar" and "एक लाख दस हज़ार" all count.
- relation, hospital, intent: any alias from bench.yaml, after the same normalisation. Devanagari aliases also
  match inflected words (आईला, हॉस्पिटलमध्ये); Latin aliases match whole words.
- read-back is correct when the reply states the expected details (all of amount, relation and hospital, or only
  the corrected ones for a barge-in) and names no other amount or hospital (a correction read back with the
  superseded value fails).

Lexical scoring cannot judge meaning: a reply that names the right hospital while asking about something else still
scores as a read-back of it. The report says so.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from core.approvals.spoken import amounts_in, normalise
from voice_bench.dataset import Expect, Settings

_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?|[a-z']+|[\u0900-\u0963\u0966-\u097f]+")


def words(text: str) -> list[str]:
    """Normalised words, possessives folded ("mother's" -> "mother")."""
    return [t.removesuffix("'s").strip("'") for t in _TOKEN.findall(normalise(text)) if t.strip("'")]


@lru_cache(maxsize=4096)
def _pattern(alias: str) -> re.Pattern[str]:
    tokens = words(alias)
    body = r"\s+".join(re.escape(t) for t in tokens)
    devanagari = bool(tokens) and tokens[-1][0] >= "\u0900"
    end = "" if devanagari else r"(?![a-z0-9'])"
    return re.compile(rf"(?<![a-z0-9'\u0900-\u097f]){body}{end}")


def mentions(text: str, aliases: tuple[str, ...]) -> bool:
    joined = " ".join(words(text))
    return any(_pattern(alias).search(joined) for alias in aliases if words(alias))


def amounts(text: str) -> list[Decimal]:
    return amounts_in(words(text))


@dataclass(frozen=True)
class Details:
    amount: bool | None
    relation: bool | None
    hospital: bool | None
    intent: bool | None


def details(text: str, expect: Expect, settings: Settings, *, with_intent: bool) -> Details:
    heard = amounts(text)
    return Details(
        amount=None if expect.amount is None else expect.amount.quantize(Decimal("0.01")) in heard,
        relation=None if expect.relation is None else mentions(text, settings.relations[expect.relation]),
        hospital=None if expect.hospital is None else mentions(text, settings.hospitals[expect.hospital]),
        intent=mentions(text, settings.intents[expect.intent]) if with_intent else None,
    )


def readback_correct(
    reply: str, expect: Expect, settings: Settings, required: tuple[str, ...] = ("amount", "relation", "hospital")
) -> tuple[bool, list[str]]:
    """(correct, what else it stated). Correct needs the required details, and no other amount or hospital: a
    correction read back with the superseded value fails."""
    found = details(reply, expect, settings, with_intent=False)
    wanted = expect.amount.quantize(Decimal("0.01")) if expect.amount is not None else None
    others = [str(a) for a in amounts(reply) if a != wanted]
    others += [
        name for name, aliases in settings.hospitals.items() if name != expect.hospital and mentions(reply, aliases)
    ]
    present = {"amount": found.amount, "relation": found.relation, "hospital": found.hospital}
    ok = all(present[detail] is not False for detail in required) and not others
    return ok, others
