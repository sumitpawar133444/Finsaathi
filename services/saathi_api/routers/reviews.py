"""The monthly review (FinSaathi Coach C9).

- GET /reviews: the months that can be reviewed (ended, with account data), newest first.
- GET /reviews/{yyyy-mm}?lang=: the review composed from server facts: money in and out, spending against plan by
  category, the top changes on last month, subscriptions, goals and how the month moved them, emergency-fund months,
  the health score and its change, wins and one scenario to try; a narration (an LLM may rephrase it, checked by the
  number guard and the securities filter; else the template), the disclosure, and a fact for every number. 404 for a
  month without a review.
- GET /reviews/{yyyy-mm}/print?lang=: the same review as one self-contained HTML page (no scripts or outside
  assets; its own Content-Security-Policy) for the browser's Print / Save as PDF. Uses the template narration.
The daily job raises "Your <month> review is ready" (`monthly_review_ready`) on the 1st (config/coach/review.yaml).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.review import monthly, printable
from db.models import User
from integrations.llm.provider import LLMProvider, get_llm_provider
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/reviews", tags=["reviews"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
LLMDep = Annotated[LLMProvider, Depends(get_llm_provider)]
Month = Annotated[str, Path(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM")]
Language = Literal["en", "hi", "mr"]


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="No review for that month yet.")


@router.get("")
def list_reviews(session: SessionDep, user: UserDep) -> dict[str, Any]:
    return monthly.list_view(session, user, utcnow())


@router.get("/{month}")
def get_review(
    month: Month, session: SessionDep, user: UserDep, llm: LLMDep, lang: Language | None = None
) -> dict[str, Any]:
    try:
        return monthly.compose(session, user, monthly.parse_month(month), utcnow(), llm=llm, language=lang)
    except monthly.ReviewNotFound:
        raise _not_found() from None


@router.get("/{month}/print", response_class=HTMLResponse)
def print_review(month: Month, session: SessionDep, user: UserDep, lang: Language | None = None) -> HTMLResponse:
    try:
        view = monthly.compose(session, user, monthly.parse_month(month), utcnow(), language=lang)
    except monthly.ReviewNotFound:
        raise _not_found() from None
    language = view["narration"]["language"]
    return HTMLResponse(
        printable.render(view, language),
        headers={
            "Content-Security-Policy": printable.csp(),
            "Content-Disposition": f'inline; filename="finsaathi-review-{month}.html"',
        },
    )
