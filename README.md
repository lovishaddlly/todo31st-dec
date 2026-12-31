# Personal To-Do & Deadline Alert Web App

A personal task and deadline-alert web application built with React, TypeScript, Vite, FastAPI, SQLAlchemy, Alembic, `pwdlib[argon2]`, and PyJWT.

## Configuration

Required environment variables:

- `AIAE_DATA_DIR`: Directory path where SQLite database `app.db` is stored (required, no fallback).
- `JWT_SECRET`: Signing key for PyJWT HS256 session tokens (required, fail-closed if unset or empty).

Optional environment variables:

- `SESSION_TTL_SECONDS`: Session lifetime in seconds (default `3600`).
- `DEADLINE_EVALUATOR_INTERVAL_SECONDS`: Background evaluator interval in seconds (default `1.0`).

## Setup & Local Run

1. Create Python virtual environment and install backend dependencies:

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install -r backend/requirements.txt
   ```

2. Install frontend dependencies and build:

   ```bash
   cd frontend
   npm ci
   npm run build
   cd ..
   ```

3. Start the application:

   ```bash
   export AIAE_DATA_DIR=/tmp/todo-data
   export JWT_SECRET=replace-with-a-long-random-secret
   .venv/bin/uvicorn backend.fastapi_application:create_application --factory --host 127.0.0.1 --port 8000
   ```

4. Verify health:

   ```bash
   curl http://127.0.0.1:8000/api/health
   ```

## Developer Tests

Run backend tests:

```bash
.venv/bin/python -m pytest backend/tests -q
```

Run frontend tests:

```bash
cd frontend && npx vitest run
```
