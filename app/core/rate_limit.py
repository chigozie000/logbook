"""
Rate limiting configuration (slowapi / limits, keyed by client IP).

Applied to the endpoints most attractive to abuse:

- Login endpoints (student & institution) — brute-force / credential
  stuffing protection.
- ``/auth/student/verify-reg-number`` — this endpoint essentially
  checks whether a given identity exists; without a limit it could be
  used to enumerate valid students.
- ``/verify/{token}`` — public and unauthenticated by design, so it is
  the easiest target for scripted token-guessing, even though tokens
  are long enough to make guessing computationally infeasible.

Limits are intentionally generous enough not to annoy a genuine user
who mistypes a password a couple of times, but tight enough to make
scripted abuse impractical.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

LOGIN_RATE_LIMIT = "5/minute"
REG_NUMBER_CHECK_RATE_LIMIT = "10/minute"
VERIFY_TOKEN_RATE_LIMIT = "20/minute"
