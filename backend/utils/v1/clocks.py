from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

BUSINESS_EPOCH_UTC = datetime(2026, 12, 28, 9, 0, 0, tzinfo=UTC)


def format_utc_iso(dt: datetime) -> str:
    utc_dt = dt.astimezone(UTC)
    return utc_dt.isoformat().replace("+00:00", "Z")


def parse_utc_iso(value: str) -> datetime:
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


class AuthClock:
    """Controllable UTC clock for session creation and expiration evaluation."""

    def __init__(
        self,
        *,
        isolated_acceptance: bool = False,
        session_clock_file: Path | None = None,
    ) -> None:
        self._isolated_acceptance = isolated_acceptance
        self._session_clock_file = session_clock_file

    def now(self) -> datetime:
        if (
            self._isolated_acceptance
            and self._session_clock_file is not None
            and self._session_clock_file.exists()
        ):
            raw = self._session_clock_file.read_text(encoding="utf-8").strip()
            if raw:
                return datetime.fromtimestamp(int(raw), tz=UTC)
        return datetime.now(UTC)

    def now_iso(self) -> str:
        return format_utc_iso(self.now())


class BusinessClock:
    """Controllable UTC clock for business deadlines and health timestamps."""

    def __init__(
        self,
        *,
        isolated_acceptance: bool = False,
        clock_file: Path | None = None,
    ) -> None:
        self._isolated_acceptance = isolated_acceptance
        self._clock_file = clock_file

    def now(self) -> datetime:
        if self._isolated_acceptance:
            offset_seconds = 0
            if self._clock_file is not None and self._clock_file.exists():
                raw = self._clock_file.read_text(encoding="utf-8").strip()
                if raw:
                    offset_seconds = int(raw)
            return BUSINESS_EPOCH_UTC + timedelta(seconds=offset_seconds)
        return datetime.now(UTC)

    def now_iso(self) -> str:
        return format_utc_iso(self.now())
