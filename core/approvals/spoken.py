"""Spoken confirmation, checked by code (plan §5 step 3). No model decides whether the user approved.

A confirmation passes only when the transcript has an approval phrase (config/rules/approvals.yaml) in any of
English, Hinglish, Hindi or Marathi, no negation, and exactly the plan's amounts: each one heard, nothing else heard.
Amounts are read from digits ("1,10,000", "110000", "1.1 lakh", Devanagari digits) and from number words with Indian
scales in English ("one lakh ten thousand"), Hinglish ("ek lakh das hazaar"), Hindi (1-99 and सौ/हज़ार/लाख/करोड़,
डेढ़/ढाई/सवा/साढ़े) and Marathi (common forms and शंभर/हजार/लाख/कोटी, दीड/अडीच). Anything it cannot read counts as not
heard, so the user is asked again; it never guesses.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from typing import Literal

from core.approvals.intents import rules

Reason = Literal["ok", "no_approval_phrase", "negated", "amount_missing", "amount_extra"]

_DEVANAGARI_DIGITS = str.maketrans("".join(chr(0x0966 + n) for n in range(10)), "0123456789")
_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?|[a-z']+|[\u0900-\u0963\u0966-\u097f]+")
_CURRENCY = re.compile(
    r"₹|\brs\.?|\binr\b|\brupees?\b|\brupaye\b|\brupaiye\b|\brupay\b|रुपये|रुपए|रुपया|रुपयांचा|रुपयांची|रुपयांचे|रुपयांना"
)


def normalise(text: str) -> str:
    """Lower case, NFC, Devanagari digits as ASCII, nukta dropped and chandrabindu as anusvara (spelling variants
    of the same word compare equal), currency words and symbols removed, hyphens split."""
    text = unicodedata.normalize("NFC", text).lower().translate(_DEVANAGARI_DIGITS)
    text = text.replace("\u093c", "").replace("\u0901", "\u0902")
    text = _CURRENCY.sub(" ", text)
    text = re.sub(r"(\d)\s*k\b", r"\1 thousand", text)
    return text.replace("-", " ").replace("\u2019", "'")


def _words(spec: str) -> dict[str, int]:
    found: dict[str, int] = {}
    for item in spec.split():
        word, value = item.split("=")
        found[normalise(word)] = int(value)
    return found


_EN = _words(
    "zero=0 one=1 two=2 three=3 four=4 five=5 six=6 seven=7 eight=8 nine=9 ten=10 eleven=11 twelve=12 thirteen=13 "
    "fourteen=14 fifteen=15 sixteen=16 seventeen=17 eighteen=18 nineteen=19 twenty=20 thirty=30 forty=40 fifty=50 "
    "sixty=60 seventy=70 eighty=80 ninety=90"
)
_HINGLISH = _words(
    "ek=1 teen=3 char=4 chaar=4 paanch=5 panch=5 chhe=6 chhah=6 chah=6 saat=7 aath=8 nau=9 das=10 dus=10 gyarah=11 "
    "gyara=11 barah=12 bara=12 terah=13 tera=13 chaudah=14 chauda=14 pandrah=15 pandra=15 solah=16 sola=16 satrah=17 "
    "satra=17 atharah=18 athara=18 unnis=19 bees=20 bis=20 pachees=25 pachis=25 tees=30 paintees=35 chalis=40 "
    "chaalis=40 chalees=40 paintalis=45 pachas=50 pachaas=50 sattar=70 pachattar=75 pachhattar=75 assi=80 "
    "pachasi=85 pachaasi=85 nabbe=90"
)
_HI = _words(
    "एक=1 दो=2 तीन=3 चार=4 पाँच=5 पांच=5 छह=6 छः=6 छे=6 सात=7 आठ=8 नौ=9 दस=10 ग्यारह=11 बारह=12 तेरह=13 चौदह=14 "
    "पंद्रह=15 पन्द्रह=15 सोलह=16 सत्रह=17 अठारह=18 उन्नीस=19 बीस=20 इक्कीस=21 बाईस=22 तेईस=23 चौबीस=24 पच्चीस=25 "
    "छब्बीस=26 सत्ताईस=27 अट्ठाईस=28 उनतीस=29 तीस=30 इकतीस=31 बत्तीस=32 तैंतीस=33 चौंतीस=34 पैंतीस=35 छत्तीस=36 "
    "सैंतीस=37 अड़तीस=38 उनतालीस=39 चालीस=40 इकतालीस=41 बयालीस=42 तैंतालीस=43 चवालीस=44 पैंतालीस=45 छियालीस=46 "
    "सैंतालीस=47 अड़तालीस=48 उनचास=49 पचास=50 इक्यावन=51 बावन=52 तिरपन=53 चौवन=54 पचपन=55 छप्पन=56 सत्तावन=57 "
    "अट्ठावन=58 उनसठ=59 साठ=60 इकसठ=61 बासठ=62 तिरसठ=63 चौंसठ=64 पैंसठ=65 छियासठ=66 सड़सठ=67 अड़सठ=68 उनहत्तर=69 "
    "सत्तर=70 इकहत्तर=71 बहत्तर=72 तिहत्तर=73 चौहत्तर=74 पचहत्तर=75 छिहत्तर=76 सतहत्तर=77 अठहत्तर=78 उन्यासी=79 "
    "अस्सी=80 इक्यासी=81 बयासी=82 तिरासी=83 चौरासी=84 पचासी=85 छियासी=86 सत्तासी=87 अट्ठासी=88 नवासी=89 नब्बे=90 "
    "इक्यानवे=91 बानवे=92 तिरानवे=93 चौरानवे=94 पचानवे=95 छियानवे=96 सत्तानवे=97 अट्ठानवे=98 निन्यानवे=99"
)
_MR = _words(
    "दोन=2 पाच=5 सहा=6 नऊ=9 दहा=10 अकरा=11 बारा=12 तेरा=13 चौदा=14 पंधरा=15 सोळा=16 सतरा=17 अठरा=18 एकोणीस=19 "
    "वीस=20 पंचवीस=25 पस्तीस=35 चाळीस=40 पंचेचाळीस=45 पन्नास=50 पासष्ट=65 पंचाहत्तर=75 ऐंशी=80 पंच्याऐंशी=85 "
    "नव्वद=90 पंच्याण्णव=95"
)
SMALL: dict[str, Decimal] = {w: Decimal(v) for table in (_EN, _HINGLISH, _HI, _MR) for w, v in table.items()}
SCALES: dict[str, Decimal] = {
    normalise(w): Decimal(v)
    for w, v in (
        ("hundred", 100), ("sau", 100), ("सौ", 100), ("शंभर", 100), ("शे", 100),
        ("thousand", 1000), ("thousands", 1000), ("hazaar", 1000), ("hazar", 1000), ("hajar", 1000),
        ("हज़ार", 1000), ("हजार", 1000),
        ("million", 1_000_000),
        ("lakh", 100_000), ("lakhs", 100_000), ("lac", 100_000), ("lacs", 100_000), ("लाख", 100_000),
        ("crore", 10_000_000), ("crores", 10_000_000), ("karod", 10_000_000), ("karor", 10_000_000),
        ("करोड़", 10_000_000), ("करोड", 10_000_000), ("कोटी", 10_000_000), ("कोटि", 10_000_000),
    )
}  # fmt: skip
# Multipliers that stand for a number on their own ("dedh lakh" = 1.5 lakh) and "and a half" before the next number.
FRACTIONS: dict[str, Decimal] = {
    normalise(w): Decimal(v)
    for w, v in (
        ("dedh", "1.5"), ("dhai", "2.5"), ("sava", "1.25"), ("डेढ़", "1.5"), ("डेढ", "1.5"), ("ढाई", "2.5"),
        ("सवा", "1.25"), ("दीड", "1.5"), ("अडीच", "2.5"), ("सव्वा", "1.25"),
    )
}  # fmt: skip
HALF_MORE = {normalise(w) for w in ("sadhe", "saadhe", "साढ़े", "साढे", "साडे")}
# Numbers only when a scale follows: Hinglish "do lakh" is 2 lakh, but "kar do" is "do it".
BEFORE_SCALE: dict[str, Decimal] = {"do": Decimal(2)}
# Marathi and Hindi inflect scale words ("दोन लाखांचं", "वीस हजारांचा"); the stem decides.
_SCALE_STEMS = tuple((stem, value) for stem, value in SCALES.items() if stem[0] >= "\u0900" and len(stem) >= 3)


def _scale(token: str) -> Decimal | None:
    if (found := SCALES.get(token)) is not None:
        return found
    return next((value for stem, value in _SCALE_STEMS if token.startswith(stem)), None)


CONNECTORS = {normalise(w) for w in ("and", "aur", "और", "आणि", "व", "va")}


@dataclass(frozen=True)
class SpokenCheck:
    ok: bool
    reason: Reason
    heard: tuple[Decimal, ...] = ()
    missing: tuple[Decimal, ...] = ()
    extra: tuple[Decimal, ...] = ()
    phrase: str | None = None
    details: dict[str, str] = field(default_factory=dict)


@lru_cache
def _phrases(kind: str) -> tuple[str, ...]:
    table = rules()[kind]
    found = {" ".join(_TOKEN.findall(normalise(str(p)))) for phrases in table.values() for p in phrases}
    # Longest first, so "haan ji" is consumed before "haan".
    return tuple(sorted((p for p in found if p), key=len, reverse=True))


def _value(token: str) -> Decimal | None:
    if token[0].isdigit():
        digits = token.replace(",", "")
        try:
            return Decimal(digits)
        except ArithmeticError:
            return None
    return SMALL.get(token) or FRACTIONS.get(token)


def amounts_in(tokens: list[str]) -> list[Decimal]:
    """Every amount in a token stream, Indian scales applied ("ek lakh das hazaar" -> 110000). A new amount starts
    at "and"/"aur", when a scale is not smaller than the last one in the current amount, or when two plain numbers
    meet."""
    found: list[Decimal] = []
    total = Decimal(0)
    current: Decimal | None = None
    last_scale: Decimal | None = None
    previous = ""
    half = False

    def close() -> None:
        nonlocal total, current, last_scale
        amount = total + (current or 0)
        if amount > 0:
            found.append(amount)
        total, current, last_scale = Decimal(0), None, None

    for index, token in enumerate(tokens):
        if token in BEFORE_SCALE and index + 1 < len(tokens) and _scale(tokens[index + 1]) is not None:
            token = str(BEFORE_SCALE[token])
        if token in CONNECTORS:
            # "and"/"aur" separates amounts, as the read-back says them ("₹1,10,000 aur ₹30,000").
            close()
            previous = ""
            continue
        value = _value(token)
        if value is not None:
            if half:
                value, half = value + Decimal("0.5"), False
            word = not token[0].isdigit()
            if current is not None:
                tens = current % 100
                compound = (previous == "hundred" and value < 100) or (
                    previous == "word" and word and tens % 10 == 0 and 20 <= tens < 100 and value < 10
                )
                if compound:
                    current += value
                else:
                    close()
                    current = value
            elif last_scale is not None and value >= last_scale:
                close()
                current = value
            else:
                current = value
            previous = "word" if word else "digit"
            continue
        if token in HALF_MORE:
            half = True
            continue
        scale = _scale(token)
        if scale is None:
            close()
            previous = ""
            continue
        if scale == 100:
            current = (current if current is not None else Decimal(1)) * 100
            previous = "hundred"
            continue
        if last_scale is not None and scale >= last_scale:
            pending, current = current, None
            close()
            current = pending
        total += (current if current is not None else Decimal(1)) * scale
        current, last_scale, previous = None, scale, "scale"
    close()
    return [amount.quantize(Decimal("0.01")) for amount in found]


def check_confirmation(transcript: str, amounts: list[Decimal]) -> SpokenCheck:
    text = f" {' '.join(_TOKEN.findall(normalise(transcript)))} "
    negation = next((p for p in _phrases("negations") if f" {p} " in text), None)
    if negation:
        return SpokenCheck(False, "negated", details={"negation": negation})
    phrase = next((p for p in _phrases("approval_phrases") if f" {p} " in text), None)
    if phrase is None:
        return SpokenCheck(False, "no_approval_phrase")
    for approval in _phrases("approval_phrases"):
        text = text.replace(f" {approval} ", " ")
    heard = amounts_in(text.split())
    wanted = Counter(a.quantize(Decimal("0.01")) for a in amounts)
    got = Counter(heard)
    missing = tuple(sorted((wanted - got).elements()))
    extra = tuple(sorted((got - wanted).elements()))
    if missing:
        return SpokenCheck(False, "amount_missing", tuple(heard), missing, extra, phrase)
    if extra:
        return SpokenCheck(False, "amount_extra", tuple(heard), missing, extra, phrase)
    return SpokenCheck(True, "ok", tuple(heard), phrase=phrase)
