"""
Password hashing via Argon2id.

Argon2id is the OWASP-recommended password hashing algorithm: it is
memory-hard (expensive to attack with GPUs/ASICs), deliberately slow
(unlike a raw HMAC or SHA-256 hash, which are built for speed), and
generates and embeds a random salt per password automatically — no
per-application secret is needed for this to be secure.

This is the *only* place passwords are ever touched. Nothing in this
module is aware of JWTs or the HMAC integrity mechanism — those are
deliberately separate concerns handled by ``jwt_service`` and
``hmac_service`` respectively.
"""

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(plain_password: str) -> str:
    """
    Hash a plaintext password for storage.

    Parameters
    ----------
    plain_password:
        The user-supplied password, never stored or logged in plaintext.

    Returns
    -------
    str
        An Argon2id hash string (includes algorithm parameters and salt)
        safe to store directly in the ``password_hash`` column.
    """
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """
    Check a plaintext password against a stored Argon2id hash.

    Returns
    -------
    bool
        True if the password matches, False otherwise. Never raises for
        a simple mismatch — only unexpected/malformed hashes could raise,
        which callers should treat as a failed login.
    """
    try:
        _hasher.verify(password_hash, plain_password)
        return True
    except VerifyMismatchError:
        return False
