# Auth Service

A REST authentication service built with FastAPI. It handles user registration,
login with short-lived JWT access tokens and rotating refresh tokens, per-session
logout, and role-based authorization. It runs on PostgreSQL with Alembic
migrations, ships with a Docker Compose setup, and has an automated test suite.

## Features

- User registration with bcrypt-hashed passwords
- Login that issues a JWT access token (30 minutes) and an opaque refresh token (7 days)
- Refresh token rotation: every refresh revokes the old token and issues a new one
- Per-session logout: only the refresh token that is presented is revoked, so
  other devices stay logged in
- Protected routes validated through a reusable FastAPI dependency
- Role-based authorization (`user` / `admin`), with the role read from the
  database on every request
- Refresh tokens stored only as SHA-256 hashes
- Input validation with Pydantic (valid email, password length 8 to 32 characters)
- Schema migrations with Alembic
- Configuration through environment variables
- Automated tests with pytest

## Tech Stack

| Tool | Purpose |
|------|---------|
| **FastAPI** | Web framework for building the REST API |
| **Uvicorn** | ASGI server that runs the application |
| **PostgreSQL** | Relational database |
| **SQLAlchemy** | ORM for database access |
| **Alembic** | Database schema migrations |
| **Pydantic** | Request/response validation and serialization |
| **Passlib (bcrypt)** | Password hashing |
| **python-jose** | JWT creation and verification |
| **python-dotenv** | Loading configuration from a `.env` file |
| **pytest + httpx** | Automated tests |
| **Docker / Docker Compose** | Containerized runtime |

## Project Structure

```
auth-service/
├── app/
│   ├── main.py          # FastAPI app and router registration
│   ├── config.py        # environment configuration
│   ├── database.py      # engine, session factory, get_db dependency
│   ├── models.py        # SQLAlchemy models (User, RefreshToken)
│   ├── schemas.py       # Pydantic request/response schemas
│   ├── security.py      # hashing, token creation, auth dependencies
│   └── routes/
│       └── auth.py      # API endpoints
├── alembic/             # database migrations
├── tests/               # pytest suite
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── requirements.txt
└── .env.example
```

## Configuration

The application reads its settings from environment variables. For local use,
copy the example file and fill in the values:

```bash
cp .env.example .env
```

| Variable | Used for |
|----------|----------|
| `SECRET_KEY` | Signing JWT access tokens |
| `DATABASE_URL` | Database connection when running outside Docker, for example `postgresql+psycopg://user:password@localhost:5433/dbname` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Used by Docker Compose to create the database. Compose builds the API container's own `DATABASE_URL` from these values |

Generate a secret key with:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

The `.env` file is git-ignored and is never copied into the Docker image.

## Running with Docker (recommended)

```bash
git clone https://github.com/WZERO07/auth-service.git
cd auth-service
cp .env.example .env        # then edit the values
docker compose up --build
```

On startup the API container applies the database migrations and then starts the
server. The interactive documentation is at `http://127.0.0.1:8000/docs`.

- `docker compose down` stops the stack and keeps the database data.
- `docker compose down -v` also deletes the database volume.
- PostgreSQL is published only on `127.0.0.1:5433`, for tools like `psql`.

Depending on your Docker setup, the commands may need `sudo`.

## Local development

Requires Python 3.10 or higher (the Docker image uses Python 3.13).

1. Create and activate a virtual environment, then install the dependencies:

   ```bash
   python3 -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Start a database. The simplest way is the Compose database service:

   ```bash
   docker compose up -d db
   ```

   Then set `DATABASE_URL` in `.env` to point at it (port `5433`) using the
   `POSTGRES_*` values.

3. Apply the migrations and start the server:

   ```bash
   alembic upgrade head
   uvicorn app.main:app --reload
   ```

If the Compose `api` service is running, stop it first, since both use port 8000.

## Database migrations

The schema is managed with Alembic. The application does not create tables on its own.

```bash
alembic upgrade head                                   # apply all migrations
alembic revision --autogenerate -m "describe change"   # create a migration from model changes
alembic downgrade -1                                   # revert the last migration
```

Always read a generated migration before applying it.

## Running the tests

```bash
python -m pytest
```

The tests use a temporary SQLite database and set their own configuration, so they
need no running services and no `.env` file.

## API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/register` | none | Create a user |
| POST | `/login` | none | Get an access token and a refresh token |
| GET | `/me` | Bearer token | Current user |
| POST | `/refresh` | refresh token in body | Rotate tokens |
| POST | `/logout` | refresh token in body | End one session |
| GET | `/admin/users` | Bearer token (admin) | List all users |

### `POST /register`

Request:
```json
{ "email": "user@example.com", "password": "yourpassword" }
```

Response `201 Created`:
```json
{ "id": 1, "email": "user@example.com" }
```

Returns `409` if the email is already registered and `422` for invalid input
(malformed email, or a password outside 8 to 32 characters). A role cannot be
chosen at registration; every new user starts as `user`.

### `POST /login`

Request:
```json
{ "email": "user@example.com", "password": "yourpassword" }
```

Response `200 OK`:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6...",
  "refresh_token": "a6AAajgHlnVyR1OHWdHSUygF...",
  "token_type": "bearer"
}
```

Unknown email and wrong password return the same `401` response.

### `GET /me`

Send the access token in the `Authorization` header:

```bash
curl http://127.0.0.1:8000/me -H "Authorization: Bearer <access_token>"
```

Response `200 OK`:
```json
{ "id": 1, "email": "user@example.com" }
```

A missing, invalid, or expired token returns `401`.

### `POST /refresh`

Request:
```json
{ "refresh_token": "a6AAajgHlnVyR1OHWdHSUygF..." }
```

Response `200 OK`: a new `access_token` and a new `refresh_token`, in the same shape
as `/login`. The refresh token that was sent is revoked and cannot be used again.
An unknown, revoked, or expired token returns `401`.

### `POST /logout`

Request:
```json
{ "refresh_token": "a6AAajgHlnVyR1OHWdHSUygF..." }
```

Revokes that refresh token only. The response is always the same `200` message, whether
the token was valid, already revoked, or unknown, so the endpoint reveals nothing about
token validity.

### `GET /admin/users`

Requires an access token that belongs to an admin. Returns the list of registered users.
A missing or invalid token returns `401`, and a valid token from a non-admin user returns `403`.

### Creating an admin

There is no API for promoting a user, by design. Promote one directly in the database:

```bash
docker compose exec db psql -U <POSTGRES_USER> -d <POSTGRES_DB> \
  -c "UPDATE users SET role = 'admin' WHERE email = 'you@example.com';"
```

The change takes effect immediately, without logging in again.

### A note on Swagger UI

The `Authorize` button in `/docs` expects the OAuth2 form-based login flow, while this
API logs in with a JSON body. To call protected routes, use `curl` or any HTTP client
and send the `Authorization: Bearer <token>` header yourself.

## Security notes

- Passwords are stored as bcrypt hashes and never returned by the API.
- Refresh tokens are random 256-bit values stored only as SHA-256 hashes, so a database
  leak does not expose usable tokens. They rotate on every use.
- Access tokens are stateless and short-lived. After a logout, an already-issued access
  token remains valid until it expires (up to 30 minutes), but no new tokens can be obtained.
- A user's role is read from the database on every request, so promotions and demotions
  apply immediately.
- Secrets come from environment variables, `.env` is excluded from git and from the Docker
  image, and the database port is bound to localhost only.

## Roadmap

- [x] Registration and login with JWT
- [x] Protected routes with token validation
- [x] Refresh tokens and logout
- [x] Role-based authorization
- [x] PostgreSQL, migrations, and containerization