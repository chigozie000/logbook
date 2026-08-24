# Digital Clinical Logbook System

A FastAPI backend that lets students record clinical training and
professional-practice entries, have those logbooks reviewed and locked
by their training institution, and later share a time-limited link
that lets any authorized third party verify a logbook is genuine and
has not been altered since it was locked.

Stack: **FastAPI · PostgreSQL · SQLAlchemy · PyJWT · Argon2 · HMAC (hashlib/hmac)**

## How it works, briefly

- A student has exactly two logbooks: **school** and **professional**.
- Students register only after matching a registration-number
  whitelist entry their institution added in advance.
- Students freely add/edit/delete entries while a logbook is in
  `draft` or `rejected` status.
- An institution reviews a submitted logbook and either **rejects**
  it (with a reason, emailed to the student) or **approves/locks** it
  — which computes an HMAC `integrity_hash` over the logbook's data.
- Once locked, only the **institution** can edit an entry (which
  re-seals the hash); the student cannot.
- The student can generate a **30-day expiring verification link**
  for a locked logbook. Anyone with that link can open
  `GET /verify/{token}` — no login required — and see whether the
  logbook's current data still matches its stored integrity hash.

See the accompanying design document for the full rationale behind
each of these decisions.

## Project layout

```
app/
├── main.py            FastAPI app instance, router registration
├── config.py           Environment-driven settings
├── database.py          SQLAlchemy engine/session/Base
├── dependencies.py       get_current_student / get_current_institution
├── models/              SQLAlchemy ORM models
├── schemas/             Pydantic request/response models
├── api/                 versioned Route definitions, grouped by resource
├── services/             Business logic (password, JWT, HMAC, email, verification)
├── core/                Rate limiting & role-check helpers
└── utils/               Canonical JSON serialization (used by hmac_service)
alembic/                 Database migrations
tests/                    Test suite
```

## Setup

1. **Create a virtual environment and install dependencies**

   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment variables**

   Copy `.env.example` bellow, create `.env` past it inside it, and fill in real values — in
   particular, generate two long, random, *different* strings for
   `JWT_SECRET` and `HMAC_SECRET`:

    **.env.example**
    ```bash
      database_url: str
      redis_url: str

      jwt_secret: str
      hmac_secret: str

      access_token_expire_minutes: int
      refresh_token_expire_days: int

      verification_link_expire_days: int

      smtp_host: str --- "localhost"
      smtp_port: int  ----use defaut smtp port
      smtp_username: str 
      smtp_password: str 
      email_from: str 
      ENVIRONMENT: str
      ```



3. **Create the PostgreSQL database**

   ```sql
   CREATE USER logbook_user WITH PASSWORD 'logbook_user_password';  ----replace logbook user and logbook user password with  yours
   CREATE DATABASE digital_logbook OWNER logbook_user;
   REVOKE CONNECT ON DATABASE digital_logbook FROM PUBLIC;
   GRANT CONNECT ON DATABASE digital_logbook TO logbook_user;
   GRANT ALL PRIVILEGES ON DATABASE digital_logbook TO logbook_user;
   ```

4. **Run migrations**

   First-time setup — generate the initial migration from the models,
   then apply it:

   ```bash
   alembic revision --autogenerate -m "initial schema"
   alembic upgrade head
   ```

5. **Run the server**

   ```bash
   uvicorn app.main:app --reload
   ```

   Interactive API docs are then available at `http://localhost:8000/docs`.

## The three secrets, and why they're separate

| Secret | Used for | Where |
|---|---|---|
| Argon2 (auto per-password salt) | Password storage | `app/services/password_service.py` |
| `JWT_SECRET` | Signing/verifying login & refresh tokens | `app/services/jwt_service.py` |
| `HMAC_SECRET` | Logbook `integrity_hash` (tamper-evidence) | `app/services/hmac_service.py` |
| `CSRF_SECRET` | authentication  | `app/services/csrf_secret` |

Never reuse one of these for another purpose — a leak of one should
never compromise the others.

## Notes for going to production

- `POST /auth/institution/register` is open in this MVP for easy
  bootstrapping; in production, gate institution account creation
  behind manual vetting, since institutions are the system's trust
  anchor.
- `Base.metadata.create_all()` (in `app/database.py`) is for local
  experimentation/tests only — always use Alembic migrations for any
  real environment.
- See the design document, Section 8, for further hardening items
  (HMAC_SECRET rotation strategy, refresh-token revocation, etc.)
  intentionally deferred past the MVP.
