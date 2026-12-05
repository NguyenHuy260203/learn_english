from app.security import hash_password, verify_password


def test_hash_is_argon2_and_not_plaintext():
    h = hash_password("secret123")
    assert h.startswith("$argon2")
    assert h != "secret123"


def test_verify_true_for_correct():
    plain = "secret123"
    assert verify_password(plain, hash_password(plain)) is True


def test_verify_false_for_wrong():
    assert verify_password("wrong", hash_password("secret123")) is False


def test_verify_false_for_garbage_hash():
    assert verify_password("x", "not-a-hash") is False
