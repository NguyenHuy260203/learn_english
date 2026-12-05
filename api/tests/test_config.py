import pytest

from app.config import Settings

DEV_KEY = "dev-insecure-change-me"


def test_https_only_with_default_key_refuses_to_start():
    with pytest.raises(ValueError):
        Settings(SESSION_HTTPS_ONLY=True, SECRET_KEY=DEV_KEY)


def test_https_only_with_custom_key_ok():
    s = Settings(SESSION_HTTPS_ONLY=True, SECRET_KEY="something-else")
    assert s.SECRET_KEY == "something-else"


def test_dev_default_key_ok_when_not_https_only():
    s = Settings(SESSION_HTTPS_ONLY=False, SECRET_KEY=DEV_KEY)
    assert s.SECRET_KEY == DEV_KEY
