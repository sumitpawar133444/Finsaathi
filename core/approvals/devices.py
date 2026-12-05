"""Device keys that sign approvals (plan §5 step 4) and checking what they sign.

- Android: an EC P-256 key in the Android Keystore, created with user authentication required and unlocked only by
  BiometricPrompt with BIOMETRIC_STRONG for each signature (SHA256withECDSA, DER signature).
- iOS: an EC P-256 key in the Secure Enclave with .biometryCurrentSet and .privateKeyUsage, unlocked by Face ID or
  Touch ID (ecdsaSignatureMessageX962SHA256, DER signature).
- Web: a WebAuthn passkey, created and used with userVerification "required".

Registration proves the key: the device signs "saathi-device-v1\\n<challenge>" with the new key (which itself needs
the biometric), or completes a WebAuthn registration ceremony. Only the public key is stored.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import secrets
import uuid
from datetime import timedelta
from typing import Any

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select
from sqlalchemy.orm import Session
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from core.approvals.intents import registration_payload, rules
from core.clock import utcnow
from core.config import get_settings
from core.gateway.audit import append_audit
from db.models import ApprovalChallenge, ApprovalDevice, User

MOBILE = ("android", "ios")


class DeviceError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def _b64(data: str) -> bytes:
    """Standard or URL-safe base64, padding optional."""
    text = data.strip().replace("-", "+").replace("_", "/")
    try:
        return base64.b64decode(text + "=" * (-len(text) % 4), validate=True)
    except (binascii.Error, ValueError):
        raise DeviceError("not valid base64") from None


def load_mobile_key(public_key: str) -> ec.EllipticCurvePublicKey:
    """An EC P-256 public key as base64 SPKI DER (Android getEncoded()), a base64 65-byte X9.63 point (iOS
    SecKeyCopyExternalRepresentation), or PEM."""
    try:
        if "BEGIN PUBLIC KEY" in public_key:
            key = serialization.load_pem_public_key(public_key.encode())
        else:
            raw = _b64(public_key)
            if len(raw) == 65 and raw[0] == 4:
                key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)
            else:
                key = serialization.load_der_public_key(raw)
    except ValueError:
        raise DeviceError("not a public key") from None
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        raise DeviceError("approval keys must be EC P-256 (Keystore or Secure Enclave)")
    return key


def _spki_pem(key: ec.EllipticCurvePublicKey) -> str:
    return key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()


def _new_challenge(session: Session, user: User, purpose: str, **extra: Any) -> ApprovalChallenge:
    row = ApprovalChallenge(
        id=uuid.uuid4(),
        user_id=user.id,
        purpose=purpose,
        challenge=bytes_to_base64url(secrets.token_bytes(32)),
        expires_at=utcnow() + timedelta(seconds=int(rules()["challenge_ttl_seconds"])),
        **extra,
    )
    session.add(row)
    session.flush()
    return row


def take_challenge(session: Session, user: User, challenge: str, purpose: str) -> ApprovalChallenge:
    """Mark a challenge used, once, if it is this user's, for this purpose and still fresh."""
    row = session.execute(
        select(ApprovalChallenge).where(ApprovalChallenge.challenge == challenge)
    ).scalar_one_or_none()
    if row is None or row.user_id != user.id or row.purpose != purpose:
        raise DeviceError("Unknown challenge.", 400)
    if row.used_at is not None:
        raise DeviceError("This challenge was already used. Ask for a new one.", 409)
    if row.expires_at <= utcnow():
        raise DeviceError("This challenge has expired. Ask for a new one.", 410)
    row.used_at = utcnow()
    return row


def begin_registration(session: Session, user: User, platform: str) -> dict[str, Any]:
    if platform not in (*MOBILE, "web"):
        raise DeviceError("platform must be android, ios or web")
    row = _new_challenge(session, user, "register", platform=platform)
    if platform in MOBILE:
        payload = registration_payload(row.challenge)
        return {"challenge": row.challenge, "payload": base64.b64encode(payload).decode(), "expires_at": row.expires_at}
    settings = get_settings()
    existing = session.execute(
        select(ApprovalDevice).where(ApprovalDevice.user_id == user.id, ApprovalDevice.platform == "web")
    ).scalars()
    options = generate_registration_options(
        rp_id=settings.webauthn_rp_id,
        rp_name=settings.webauthn_rp_name,
        user_id=user.id.bytes,
        user_name=f"saathi-{user.id.hex[:12]}",
        user_display_name=user.name,
        challenge=base64url_to_bytes(row.challenge),
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(d.credential_id)) for d in existing],
    )
    return {"challenge": row.challenge, "webauthn": json.loads(options_to_json(options)), "expires_at": row.expires_at}


def register_mobile(
    session: Session,
    user: User,
    *,
    platform: str,
    challenge: str,
    public_key: str,
    proof: str,
    label: str,
    attestation: list[str] | None = None,
) -> ApprovalDevice:
    if platform not in MOBILE:
        raise DeviceError("platform must be android or ios")
    row = take_challenge(session, user, challenge, "register")
    if row.platform != platform:
        raise DeviceError("This challenge was issued for another platform.")
    key = load_mobile_key(public_key)
    try:
        key.verify(_b64(proof), registration_payload(challenge), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise DeviceError("The key did not sign the registration challenge.", 401) from None
    spki = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    chain = attestation or []
    return _store(
        session,
        user,
        platform=platform,
        label=label,
        credential_id=hashlib.sha256(spki).hexdigest(),
        public_key=_spki_pem(key),
        attestation=_attestation_summary(chain, spki),
    )


def _attestation_summary(chain: list[str], spki: bytes) -> dict[str, Any]:
    """What the device's key attestation says, as far as checked here: that its leaf certificate is for this key.
    TODO(verify): validate Android Key Attestation chains to Google's root (and the KeyDescription: hardware-backed,
    biometric-only user auth, our challenge) and iOS App Attest; until then attestation is recorded, not trusted."""
    if not chain:
        return {"provided": False}
    try:
        leaf = x509.load_der_x509_certificate(_b64(chain[0]))
    except ValueError:
        return {"provided": True, "leaf_matches_key": False, "verified": False}
    leaf_spki = leaf.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return {"provided": True, "certificates": len(chain), "leaf_matches_key": leaf_spki == spki, "verified": False}


def register_web(
    session: Session, user: User, *, challenge: str, credential: dict[str, Any], label: str
) -> ApprovalDevice:
    take_challenge(session, user, challenge, "register")
    settings = get_settings()
    try:
        verified = verify_registration_response(
            credential=credential,
            expected_challenge=base64url_to_bytes(challenge),
            expected_rp_id=settings.webauthn_rp_id,
            expected_origin=list(settings.web_origin_list),
            require_user_verification=True,
        )
    except WebAuthnException as error:
        raise DeviceError(f"The passkey registration did not verify: {error}", 401) from None
    return _store(
        session,
        user,
        platform="web",
        label=label,
        credential_id=bytes_to_base64url(verified.credential_id),
        public_key=bytes_to_base64url(verified.credential_public_key),
        sign_count=verified.sign_count,
        attestation={
            "fmt": str(verified.fmt.value if hasattr(verified.fmt, "value") else verified.fmt),
            "aaguid": verified.aaguid,
            "device_type": str(getattr(verified.credential_device_type, "value", verified.credential_device_type)),
            "backed_up": verified.credential_backed_up,
        },
    )


def _store(
    session: Session,
    user: User,
    *,
    platform: str,
    label: str,
    credential_id: str,
    public_key: str,
    attestation: dict[str, Any],
    sign_count: int = 0,
) -> ApprovalDevice:
    if session.execute(select(ApprovalDevice.id).where(ApprovalDevice.credential_id == credential_id)).first():
        raise DeviceError("This key is already registered.", 409)
    device = ApprovalDevice(
        id=uuid.uuid4(),
        user_id=user.id,
        platform=platform,
        label=label.strip()[:80] or platform,
        credential_id=credential_id,
        public_key=public_key,
        sign_count=sign_count,
        attestation=attestation,
        status="active",
    )
    session.add(device)
    session.flush()
    append_audit(
        session,
        action="approval.device_registered",
        actor_user_id=user.id,
        payload={"device_id": device.id, "platform": platform, "credential_id": credential_id},
    )
    return device


def revoke(session: Session, user: User, device_id: uuid.UUID) -> ApprovalDevice:
    device = session.get(ApprovalDevice, device_id)
    if device is None or device.user_id != user.id:
        raise DeviceError("Device not found.", 404)
    device.status = "revoked"
    append_audit(session, action="approval.device_revoked", actor_user_id=user.id, payload={"device_id": device.id})
    return device


def sign_options(device: ApprovalDevice, payload: bytes) -> dict[str, Any] | None:
    """WebAuthn request options for a passkey: the challenge is SHA-256 of the signing payload."""
    if device.platform != "web":
        return None
    options = generate_authentication_options(
        rp_id=get_settings().webauthn_rp_id,
        challenge=hashlib.sha256(payload).digest(),
        allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(device.credential_id))],
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    parsed: dict[str, Any] = json.loads(options_to_json(options))
    return parsed


def verify(
    device: ApprovalDevice, payload: bytes, *, signature: str | None, credential: dict[str, Any] | None
) -> bytes:
    """Check the device signed `payload`; returns the raw signature (its hash goes in the audit log)."""
    if device.platform in MOBILE:
        if not signature:
            raise DeviceError("A signature is required.")
        raw = _b64(signature)
        key = load_mobile_key(device.public_key)
        try:
            key.verify(raw, payload, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            raise DeviceError("The signature does not match this approval.", 401) from None
        return raw
    if not credential:
        raise DeviceError("A passkey assertion is required.")
    if str(credential.get("id") or credential.get("rawId") or "") != device.credential_id:
        raise DeviceError("This passkey is not the device being used for this approval.", 401)
    settings = get_settings()
    try:
        verified = verify_authentication_response(
            credential=credential,
            expected_challenge=hashlib.sha256(payload).digest(),
            expected_rp_id=settings.webauthn_rp_id,
            expected_origin=list(settings.web_origin_list),
            credential_public_key=base64url_to_bytes(device.public_key),
            credential_current_sign_count=device.sign_count,
            require_user_verification=True,
        )
    except WebAuthnException as error:
        raise DeviceError(f"The passkey assertion did not verify: {error}", 401) from None
    device.sign_count = verified.new_sign_count
    response = credential.get("response") or {}
    return base64url_to_bytes(str(response.get("signature", "")))
