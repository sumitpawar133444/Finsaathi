"""The monthly review as one self-contained HTML page for printing or "Save as PDF" (C9).

No scripts, fonts, images or links to anything outside the page; one inline style block, allowed by its SHA-256 in
the page's own Content-Security-Policy (`csp`). Every value is HTML-escaped. Amounts come from the composed review.
"""

from __future__ import annotations

import base64
import hashlib
from decimal import Decimal
from html import escape
from typing import Any, Final

from core.money import format_inr
from core.review.monthly import LANGUAGES, review_text

STYLE: Final = (
    "body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Noto Sans','Noto Sans Devanagari',sans-serif;"
    "color:#0b1b33;margin:24px auto;max-width:760px;padding:0 16px;line-height:1.45}"
    "h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:22px 0 8px;border-bottom:1px solid #d6dde8;"
    "padding-bottom:4px}p{margin:6px 0}.muted{color:#5b6b82;font-size:12px}"
    "table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:5px 6px;"
    "border-bottom:1px solid #eef1f6}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}"
    ".over{color:#a4262c}.under{color:#1b7a3d}.box{background:#f4f7fb;border-radius:8px;padding:10px 12px}"
    ".hint{border:1px dashed #9fb0c8;border-radius:8px;padding:8px 12px;font-size:12px;color:#5b6b82}"
    "@media print{.hint{display:none}body{margin:0 auto}h2{break-after:avoid}tr{break-inside:avoid}}"
)


def csp() -> str:
    digest = base64.b64encode(hashlib.sha256(STYLE.encode("utf-8")).digest()).decode("ascii")
    return (
        f"default-src 'none'; style-src 'sha256-{digest}'; img-src 'none'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'self'"
    )


def _inr(value: str | None) -> str:
    return "" if value is None else escape(format_inr(Decimal(value)))


def _signed(value: str | None) -> tuple[str, str]:
    if value is None:
        return "", ""
    amount = Decimal(value)
    if amount > 0:
        return "+" + escape(format_inr(amount)), "over"
    if amount < 0:
        return "&minus;" + escape(format_inr(-amount)), "under"
    return escape(format_inr(amount)), ""


def render(view: dict[str, Any], language: str) -> str:
    lang = language if language in LANGUAGES else "en"
    words = {key: texts[lang] for key, texts in review_text().labels.items()}

    def label(entry: dict[str, str]) -> str:
        return escape(entry.get(lang) or entry["en"])

    parts = [
        "<!doctype html>",
        f'<html lang="{escape(lang)}"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta http-equiv="Content-Security-Policy" content="{escape(csp())}">',
        f"<title>{escape(words['title'])}: {escape(view['label'][lang])}</title>",
        f"<style>{STYLE}</style></head><body>",
        f"<h1>{escape(words['title'])}: {escape(view['label'][lang])}</h1>",
        f'<p class="muted">{escape(view["from"])} &ndash; {escape(view["to"])}</p>',
        f'<p class="hint">{escape(words["print_hint"])}</p>',
        f"<h2>{escape(words['in_short'])}</h2>",
        f'<div class="box"><p>{escape(view["narration"]["text"])}</p></div>',
    ]
    summary = view["summary"]
    parts += [
        f"<h2>{escape(words['income_spending'])}</h2><table>",
        f'<tr><th>{escape(words["income"])}</th><td class="n">{_inr(summary["income"])}</td></tr>',
        f'<tr><th>{escape(words["spending"])}</th><td class="n">{_inr(summary["spending"])}</td></tr>',
        f'<tr><th>{escape(words["savings"])}</th><td class="n">{_inr(summary["savings"])}</td></tr>',
        "</table>",
        f"<h2>{escape(words['by_category'])}</h2><table>",
        f'<tr><th>{escape(words["category"])}</th><th class="n">{escape(words["spent"])}</th>'
        f'<th class="n">{escape(words["plan"])}</th><th class="n">{escape(words["difference"])}</th></tr>',
    ]
    for row in view["categories"]:
        diff, tone = _signed(row["difference"])
        plan = _inr(row["plan"]) if row["plan"] is not None else escape(words["not_planned"])
        parts.append(
            f'<tr><td>{label(row["label"])}</td><td class="n">{_inr(row["spent"])}</td>'
            f'<td class="n">{plan}</td><td class="n {tone}">{diff}</td></tr>'
        )
    parts.append("</table>")
    changes = view["changes"]["items"]
    parts.append(f"<h2>{escape(words['changes'])}</h2>")
    if changes:
        parts.append(
            f'<table><tr><th>{escape(words["category"])}</th><th class="n">{escape(words["last_month"])}</th>'
            f'<th class="n">{escape(words["spent"])}</th><th class="n">{escape(words["change"])}</th></tr>'
        )
        for item in changes:
            delta, tone = _signed(item["delta"])
            parts.append(
                f'<tr><td>{label(item["label"])}</td><td class="n">{_inr(item["then"])}</td>'
                f'<td class="n">{_inr(item["now"])}</td><td class="n {tone}">{delta}</td></tr>'
            )
        parts.append("</table>")
    else:
        parts.append(f'<p class="muted">{escape(words["nothing"])}</p>')
    subs = view["subscriptions"]
    parts.append(f"<h2>{escape(words['subscriptions'])}</h2>")
    rows = [
        (words[key], item)
        for key, group in (("added", "added"), ("price_changed", "price_changed"), ("unused", "unused"))
        for item in subs[group]
    ]
    if rows:
        parts.append("<table>")
        for what, item in rows:
            parts.append(
                f"<tr><td>{escape(item['merchant'])}</td><td>{escape(what)}</td>"
                f'<td class="n">{_inr(item["amount"])}</td><td class="n">{_inr(item["yearly_cost"])}</td></tr>'
            )
        parts.append("</table>")
    else:
        parts.append(f'<p class="muted">{escape(words["nothing"])}</p>')
    parts.append(f"<h2>{escape(words['goals'])}</h2>")
    if view["goals"]:
        parts.append(
            f'<table><tr><th>{escape(words["goal"])}</th><th class="n">{escape(words["progress"])}</th>'
            f"<th>{escape(words['target_date'])}</th><th>{escape(words['expected'])}</th>"
            f'<th class="n">{escape(words["moved"])}</th></tr>'
        )
        for goal in view["goals"]:
            parts.append(
                f'<tr><td>{escape(goal["name"])}</td><td class="n">{goal["progress_pct"]}%</td>'
                f"<td>{escape(goal['target_date'] or '')}</td><td>{escape(goal['expected_completion'] or '')}</td>"
                f'<td class="n">{int(goal["month_delta_months"]):+d}</td></tr>'
            )
        parts.append("</table>")
    else:
        parts.append(f'<p class="muted">{escape(words["nothing"])}</p>')
    fund, health = view["emergency_fund"], view["health"]
    parts += [
        f"<h2>{escape(words['emergency_fund'])}</h2>",
        f"<p>{escape(fund['months'] or '-')} / {escape(fund['target_months'])}</p>",
        f"<h2>{escape(words['health'])}</h2>",
        f"<p>{health['score']}/{health['max']}"
        + ("" if health["change"] is None else f" ({int(health['change']):+d})")
        + "</p>",
        f"<h2>{escape(words['wins'])}</h2>",
    ]
    if view["wins"]:
        parts.append("<table>")
        for win in view["wins"]:
            parts.append(f'<tr><td>{label(win["label"])}</td><td class="n under">&minus;{_inr(win["under"])}</td></tr>')
        parts.append("</table>")
    else:
        parts.append(f'<p class="muted">{escape(words["nothing"])}</p>')
    parts.append(f"<h2>{escape(words['try_next'])}</h2>")
    scenario = view["suggested_scenario"]
    parts.append(
        f"<p>{escape(scenario['labels'][lang])}</p>" if scenario else f'<p class="muted">{escape(words["nothing"])}</p>'
    )
    parts += [
        f'<p class="muted">{escape(words["sources"])}</p>',
        f'<p class="muted">{escape(view["disclosure"][lang])}</p>',
        "</body></html>",
    ]
    return "\n".join(parts)
