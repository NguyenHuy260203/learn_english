from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, VerificationError, InvalidHashError

_ph = PasswordHasher()


def hash_password(plain: str) -> str:
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, plain)
    except (VerificationError, InvalidHashError, Argon2Error):
        return False
