"""Security utilities: Argon2id password hashing."""
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHash
from flask import current_app

_ph = None


def get_hasher():
    global _ph
    if _ph is None:
        _ph = PasswordHasher(
            time_cost=current_app.config["ARGON2_TIME_COST"],
            memory_cost=current_app.config["ARGON2_MEMORY_COST"],
            parallelism=current_app.config["ARGON2_PARALLELISM"],
            hash_len=current_app.config["ARGON2_HASH_LEN"],
            salt_len=current_app.config["ARGON2_SALT_LEN"],
        )
    return _ph


def hash_password(password: str) -> str:
    return get_hasher().hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return get_hasher().verify(hashed, password)
    except (VerifyMismatchError, VerificationError, InvalidHash):
        return False


def needs_rehash(hashed: str) -> bool:
    try:
        return get_hasher().check_needs_rehash(hashed)
    except InvalidHash:
        return True