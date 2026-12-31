from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


class ConfigurationError(RuntimeError):
    """Raised when required runtime configuration is missing or invalid."""


@dataclass(frozen=True, slots=True)
class Settings:
    data_dir: Path
    jwt_secret: str
    session_ttl_seconds: int
    deadline_evaluator_interval_seconds: float
    isolated_acceptance: bool
    acceptance_clock_file: Path | None
    acceptance_session_clock_file: Path | None

    @property
    def db_path(self) -> Path:
        return self.data_dir / "app.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path}"


def load_settings() -> Settings:
    raw_data_dir = os.environ.get("AIAE_DATA_DIR", "").strip()
    if not raw_data_dir:
        raise ConfigurationError("AIAE_DATA_DIR environment variable is required")

    jwt_secret = os.environ.get("JWT_SECRET", "")
    if not jwt_secret.strip():
        raise ConfigurationError("JWT_SECRET environment variable is required")

    raw_ttl = os.environ.get("SESSION_TTL_SECONDS", "3600").strip()
    try:
        session_ttl_seconds = int(raw_ttl)
    except ValueError as exc:
        raise ConfigurationError("SESSION_TTL_SECONDS must be an integer") from exc
    if session_ttl_seconds <= 0:
        raise ConfigurationError("SESSION_TTL_SECONDS must be positive")

    raw_interval = os.environ.get("DEADLINE_EVALUATOR_INTERVAL_SECONDS", "1.0").strip()
    try:
        interval = float(raw_interval)
    except ValueError as exc:
        raise ConfigurationError(
            "DEADLINE_EVALUATOR_INTERVAL_SECONDS must be a number"
        ) from exc
    if interval <= 0:
        raise ConfigurationError("DEADLINE_EVALUATOR_INTERVAL_SECONDS must be positive")

    isolated_acceptance = os.environ.get("AIAE_ISOLATED_ACCEPTANCE", "") == "1"

    raw_clock_file = os.environ.get("AIAE_ACCEPTANCE_CLOCK_FILE", "").strip()
    acceptance_clock_file = Path(raw_clock_file) if raw_clock_file else None

    raw_session_clock_file = os.environ.get(
        "AIAE_ACCEPTANCE_SESSION_CLOCK_FILE", ""
    ).strip()
    acceptance_session_clock_file = (
        Path(raw_session_clock_file) if raw_session_clock_file else None
    )

    return Settings(
        data_dir=Path(raw_data_dir),
        jwt_secret=jwt_secret,
        session_ttl_seconds=session_ttl_seconds,
        deadline_evaluator_interval_seconds=interval,
        isolated_acceptance=isolated_acceptance,
        acceptance_clock_file=acceptance_clock_file,
        acceptance_session_clock_file=acceptance_session_clock_file,
    )
