from __future__ import annotations

import secrets
from contextlib import contextmanager
from contextvars import ContextVar
from collections.abc import Iterator


_PROCESS_BOOT_ID = secrets.token_urlsafe(32)
_BOOT_ID_OVERRIDE: ContextVar[str | None] = ContextVar(
    "server_boot_id_override",
    default=None,
)


def get_server_boot_id() -> str:
    """Return the one boot ID generated for this application process."""
    return _BOOT_ID_OVERRIDE.get() or _PROCESS_BOOT_ID


@contextmanager
def override_server_boot_id(boot_id: str) -> Iterator[None]:
    """Temporarily override the boot ID for isolated tests."""
    if not isinstance(boot_id, str) or not boot_id:
        raise ValueError("boot_id must be a non-empty string")

    reset_token = _BOOT_ID_OVERRIDE.set(boot_id)
    try:
        yield
    finally:
        _BOOT_ID_OVERRIDE.reset(reset_token)
