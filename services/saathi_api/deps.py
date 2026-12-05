from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import Session

from db.session import session_scope


def get_session() -> Iterator[Session]:
    """One session per request: committed when the request succeeds, rolled back on any error."""
    with session_scope() as session:
        yield session
