"""
Centralized application configuration.

All secrets and environment-specific values are read from environment
variables (typically via a ``.env`` file in development) rather than
hard-coded, so the same codebase can move between local, staging, and
production without code changes.

Three distinct secrets are intentionally kept separate:

- ``jwt_secret``  -> signs/verifies login & refresh JWTs only.
- ``hmac_secret`` -> signs/verifies the logbook ``integrity_hash`` only.
- Argon2 password hashes carry their own randomly generated salt
  internally and need no application-level secret at all.

Mixing these up (e.g. reusing the JWT secret for HMAC) would mean a
leak of one purpose compromises the other — keeping them separate
limits the blast radius of any single leaked secret.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Base(BaseSettings):
  """Typed application settings, populated from environment variables."""

  model_config = SettingsConfigDict(env_file=".env", extra="ignore")

  # --- Database ---
  database_url: str
  redis_url: str

  # --- Secrets ---
  jwt_secret: str
  hmac_secret: str

  # --- Token lifetimes ---
  access_token_expire_minutes: int = 45
  refresh_token_expire_days: int = 7

  # --- Verification links ---
  verification_link_expire_days: int = 30

  # --- Email ---
  smtp_host: str = "localhost"
  smtp_port: int = 587
  smtp_username: str = ""
  smtp_password: str = ""
  email_from: str = "Digital Logbook <no-reply@example.com>"




class Production(Base):
  """application settings unique to production environment"""
  debug: bool=False
  cookie_secure:bool =True



class Development(Base):
  """application settings unique to development/production environment"""
  debug: bool=True
  cookie_secure:bool =False


class Enviroment(BaseSettings):
  """application settings unique to getting environment"""
  ENVIRONMENT: str
  model_config = SettingsConfigDict(env_file=".env", extra="ignore")




@lru_cache
def get_settings():
    """
    Return a cached ``Settings`` instance.

    check environment and determine settings to use

    ``lru_cache`` ensures the environment is only parsed once per
    process; FastAPI dependencies can call this cheaply on every request.
    """
    env= Enviroment()
    if env.ENVIRONMENT=="development":
        return Development()
    return Production()
