from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from core.clock import get_clock, utcnow
from core.config import Settings
from core.identity import otp
from core.security.lookups import phone_lookup
from db.models import OtpChallenge, User


@pytest.fixture
def user(session: Session) -> User:
    person = User(phone="+910000000777", phone_lookup=phone_lookup("+910000000777"), name="Test Person")
    session.add(person)
    session.flush()
    return person


def test_dev_code_verifies_once(session: Session, user: User) -> None:
    subject = uuid.uuid4()
    challenge = otp.issue(session, user, purpose="test", subject_id=subject)
    assert challenge.code_hash and "123456" not in challenge.code_hash
    assert otp.verify(session, purpose="test", subject_id=subject, code="123456").id == challenge.id
    with pytest.raises(otp.OtpError, match="No code is waiting"):
        otp.verify(session, purpose="test", subject_id=subject, code="123456")


def test_wrong_codes_count_towards_the_limit(session: Session, user: User) -> None:
    subject = uuid.uuid4()
    otp.issue(session, user, purpose="test", subject_id=subject)
    for _ in range(5):
        with pytest.raises(otp.OtpError, match="not right"):
            otp.verify(session, purpose="test", subject_id=subject, code="000000")
    with pytest.raises(otp.OtpError, match="Too many"):
        otp.verify(session, purpose="test", subject_id=subject, code="123456")


def test_codes_expire(session: Session, user: User) -> None:
    subject = uuid.uuid4()
    otp.issue(session, user, purpose="test", subject_id=subject)
    get_clock().travel_to(utcnow() + timedelta(minutes=11), freeze=True)
    with pytest.raises(otp.OtpError, match="expired"):
        otp.verify(session, purpose="test", subject_id=subject, code="123456")


def test_a_new_code_replaces_the_old_one(session: Session, user: User) -> None:
    subject = uuid.uuid4()
    first = otp.issue(session, user, purpose="test", subject_id=subject)
    second = otp.issue(session, user, purpose="test", subject_id=subject)
    assert first.consumed_at is not None and second.consumed_at is None
    assert session.get(OtpChallenge, second.id) is not None


def test_production_refuses_to_pretend_it_sent_a_code(
    session: Session, user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(otp, "get_settings", lambda: Settings.model_validate({"SAATHI_ENV": "production"}))
    with pytest.raises(otp.OtpError, match="cannot be sent"):
        otp.issue(session, user, purpose="test", subject_id=uuid.uuid4())
