from dataclasses import dataclass
from datetime import datetime, timezone
from threading import RLock
from typing import Optional

from .settings import settings


@dataclass(frozen=True)
class SecurityModeState:
    enabled: bool
    updated_at: datetime
    updated_by: Optional[str]


class SecurityModeManager:
    def __init__(self, default_enabled: bool = True):
        self._lock = RLock()
        self._state = SecurityModeState(
            enabled=default_enabled,
            updated_at=datetime.now(timezone.utc),
            updated_by="system",
        )

    def is_enabled(self) -> bool:
        with self._lock:
            return self._state.enabled

    def get_state(self) -> SecurityModeState:
        with self._lock:
            return self._state

    def set_enabled(self, enabled: bool, updated_by: Optional[str] = None) -> SecurityModeState:
        with self._lock:
            self._state = SecurityModeState(
                enabled=enabled,
                updated_at=datetime.now(timezone.utc),
                updated_by=updated_by or self._state.updated_by,
            )
            return self._state


security_mode = SecurityModeManager(settings.security_mode_default)
