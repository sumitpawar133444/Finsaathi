from __future__ import annotations

import base64
import os
from typing import Any

from fastapi.testclient import TestClient

from integrations.aa.mock import MockAAProvider


def b64key() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def deliver_webhooks(client: TestClient, provider: MockAAProvider) -> list[dict[str, Any]]:
    """Post every queued mock AA webhook to /aa/webhooks, including ones queued while handling earlier ones."""
    results: list[dict[str, Any]] = []
    while queued := provider.drain_webhooks():
        for webhook in queued:
            response = client.post("/aa/webhooks", content=webhook.body, headers=webhook.headers)
            assert response.status_code == 200, response.text
            results.append(response.json())
    return results
