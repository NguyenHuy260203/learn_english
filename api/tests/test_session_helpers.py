import types
import uuid

import pytest
from pydantic import ValidationError

from app.api.session import clear_session, session_user_id, set_session
from app.schemas.auth import LoginIn, RegisterIn, UserOut


def _req(session=None):
    return types.SimpleNamespace(session={} if session is None else session)


def test_userout_excludes_secret():
    assert "password_hash" not in UserOut.model_fields
    assert "password" not in UserOut.model_fields


def test_register_in_min_password():
    with pytest.raises(ValidationError):
        RegisterIn(email="a@b.com", password="short12")
    assert RegisterIn(email="a@b.com", password="longenough").password == "longenough"
    assert LoginIn(email="a@b.com", password="x").email == "a@b.com"


def test_set_then_read_session():
    req = _req()
    uid = uuid.uuid4()
    set_session(req, uid)
    assert req.session["user_id"] == str(uid)
    assert session_user_id(req) == uid


def test_clear_session():
    req = _req()
    set_session(req, uuid.uuid4())
    clear_session(req)
    assert session_user_id(req) is None
    clear_session(req)  # idempotent, no KeyError
    assert session_user_id(_req()) is None


def test_session_user_id_garbage_returns_none():
    assert session_user_id(_req({"user_id": "not-a-uuid"})) is None
    assert session_user_id(_req({"user_id": 123})) is None
