"""Encrypted file storage for documents (photos of estimates, bills, letters).

Files are sealed with the application key ring before they touch disk; the storage key is also the encryption
context, so a file cannot be swapped for another. `LocalObjectStore` writes to a directory; production needs an
India-region object store behind the same interface (spec §11).
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from core.config import get_settings
from core.security.encryption import decrypt, encrypt

_KEY = re.compile(r"^[a-z0-9_-]+(/[a-z0-9_.-]+)+$")


class ObjectStore(Protocol):
    def put(self, key: str, data: bytes) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...


def _context(key: str) -> str:
    if not _KEY.match(key) or ".." in key:
        raise ValueError(f"invalid storage key {key!r}")
    return f"object:{key}"


class LocalObjectStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _path(self, key: str) -> Path:
        _context(key)
        return self._root.joinpath(*key.split("/"))

    def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encrypt(data, context=_context(key)))

    def get(self, key: str) -> bytes:
        return decrypt(self._path(key).read_bytes(), context=_context(key))

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


@lru_cache
def get_object_store() -> ObjectStore:
    return LocalObjectStore(get_settings().object_store_dir)
