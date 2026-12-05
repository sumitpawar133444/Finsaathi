"""A software device key for tests, scripts and the scripted demo run: it registers and signs over the HTTP API the
way the apps do (EC P-256, SHA256withECDSA, DER), without a biometric. Real approvals use the Android Keystore, the
iOS Secure Enclave or a passkey; nothing on the server treats this key differently, which is why it lives only in
callers that already act as the user.
"""

from __future__ import annotations

import base64
from decimal import Decimal
from typing import Any, Protocol

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


class _Response(Protocol):
    status_code: int
    text: str

    def json(self) -> Any: ...


class _Client(Protocol):
    def post(self, url: str, *, json: Any = ..., headers: Any = ...) -> _Response: ...


def spoken_amount(amount: str) -> str:
    """An amount as a person would say it in digits: 110000.00 -> "1,10,000"."""
    value = Decimal(amount)
    whole = int(value)
    digits = str(whole)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    paise = value - whole
    return digits if paise == 0 else f"{digits}.{str(paise.quantize(Decimal('0.01')))[2:]}"


def confirmation(approval: dict[str, Any]) -> str:
    amounts = [spoken_amount(a) for a in approval["amounts"]]
    return "haan, approve " + " aur ".join(amounts) if amounts else "haan, approve"


class SoftDevice:
    def __init__(self, client: _Client, headers: dict[str, str], platform: str = "android") -> None:
        self.client = client
        self.headers = headers
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id = self._register(platform)

    def _post(self, url: str, body: dict[str, Any], expect: int = 200) -> Any:
        response = self.client.post(url, json=body, headers=self.headers)
        if response.status_code != expect:
            raise AssertionError(f"POST {url} -> {response.status_code}: {response.text}")
        return response.json()

    def sign(self, payload_b64: str) -> str:
        signature = self.key.sign(base64.b64decode(payload_b64), ec.ECDSA(hashes.SHA256()))
        return base64.b64encode(signature).decode()

    def _register(self, platform: str) -> str:
        started = self._post("/approvals/devices/challenge", {"platform": platform})
        spki = self.key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        device = self._post(
            "/approvals/devices",
            {
                "platform": platform,
                "challenge": started["challenge"],
                "label": "Software key (tests and scripts)",
                "public_key": base64.b64encode(spki).decode(),
                "proof": self.sign(started["payload"]),
            },
            expect=201,
        )
        return str(device["id"])

    def confirm(self, approval: dict[str, Any], transcript: str | None = None) -> dict[str, Any]:
        """Acknowledge the KFS if there is one and say the confirmation; returns the spoken check."""
        if approval.get("needs_kfs") and not approval.get("kfs_acknowledged"):
            self._post(f"/approvals/{approval['id']}/kfs", {})
        result: dict[str, Any] = self._post(
            f"/approvals/{approval['id']}/spoken", {"transcript": transcript or confirmation(approval)}
        )
        return result

    def challenge(self, approval_id: str) -> dict[str, Any]:
        result: dict[str, Any] = self._post(f"/approvals/{approval_id}/challenge", {"device_id": self.id})
        return result

    def signature(self, approval_id: str, started: dict[str, Any], expect: int = 200) -> Any:
        return self._post(
            f"/approvals/{approval_id}/signature",
            {"device_id": self.id, "challenge": started["challenge"], "signature": self.sign(started["payload"])},
            expect=expect,
        )

    def approve(self, approval: dict[str, Any], transcript: str | None = None) -> dict[str, Any]:
        """The whole protocol: KFS, spoken confirmation, challenge, signature. Returns the signature answer, whose
        `result` is what the journey's old one-step endpoint used to return."""
        spoken = self.confirm(approval, transcript)
        if not spoken["matched"]:
            raise AssertionError(f"spoken confirmation refused: {spoken}")
        result: dict[str, Any] = self.signature(str(approval["id"]), self.challenge(str(approval["id"])))
        return result
