"""Column types shared by the models and the migrations.

Postgres is the target; SQLite variants keep unit tests and Docker-less local runs working.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Final

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, DateTime, Dialect, LargeBinary, Numeric, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.types import TypeDecorator, TypeEngine

from core.security.encryption import decrypt_json, decrypt_text, encrypt_json, encrypt_text

# TODO(verify): set to the output size of the embedding model chosen for policy-clause RAG.
EMBEDDING_DIM: Final = 1536

JSONType: TypeEngine[Any] = JSON().with_variant(JSONB(), "postgresql")
StringList: TypeEngine[Any] = JSON().with_variant(ARRAY(String()), "postgresql")
EmbeddingType: TypeEngine[Any] = JSON().with_variant(Vector(EMBEDDING_DIM), "postgresql")


def Money() -> Numeric[Any]:
    """Rupee amounts: exact decimals, never floats."""
    return Numeric(14, 2, asdecimal=True)


class UTCDateTime(TypeDecorator[datetime]):
    """Timezone-aware UTC on every dialect (SQLite drops offsets, which would break audit hashes)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetimes are not allowed; use core.clock.utcnow()")
        value = value.astimezone(UTC)
        return value.replace(tzinfo=None) if dialect.name == "sqlite" else value

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class EncryptedString(TypeDecorator[str]):
    """Text sealed with envelope encryption; `context` (table.column) is bound as associated data."""

    impl = LargeBinary
    cache_ok = True

    def __init__(self, context: str) -> None:
        super().__init__()
        self.context = context

    def process_bind_param(self, value: str | None, dialect: Dialect) -> bytes | None:
        return None if value is None else encrypt_text(value, context=self.context)

    def process_result_value(self, value: bytes | None, dialect: Dialect) -> str | None:
        return None if value is None else decrypt_text(bytes(value), context=self.context)


class EncryptedDate(TypeDecorator[date]):
    impl = LargeBinary
    cache_ok = True

    def __init__(self, context: str) -> None:
        super().__init__()
        self.context = context

    def process_bind_param(self, value: date | None, dialect: Dialect) -> bytes | None:
        return None if value is None else encrypt_text(value.isoformat(), context=self.context)

    def process_result_value(self, value: bytes | None, dialect: Dialect) -> date | None:
        return None if value is None else date.fromisoformat(decrypt_text(bytes(value), context=self.context))


class EncryptedJSON(TypeDecorator[Any]):
    impl = LargeBinary
    cache_ok = True

    def __init__(self, context: str) -> None:
        super().__init__()
        self.context = context

    def process_bind_param(self, value: Any, dialect: Dialect) -> bytes | None:
        return None if value is None else encrypt_json(value, context=self.context)

    def process_result_value(self, value: bytes | None, dialect: Dialect) -> Any:
        return None if value is None else decrypt_json(bytes(value), context=self.context)
