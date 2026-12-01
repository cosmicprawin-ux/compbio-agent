"""Private bounded JSON conversation state, scoped to a host-approved run root."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any


def bounded(value: Any, depth: int = 0) -> Any:
    """JSON-safe bounds; preserve exact IDs and hashes while clipping large prose."""
    if depth > 10:
        return "[depth limit]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:12_000]
    if isinstance(value, (list, tuple)):
        return [bounded(v, depth + 1) for v in value[:64]]
    if isinstance(value, dict):
        return {str(k)[:200]: bounded(v, depth + 1) for k, v in list(value.items())[:100]}
    return str(value)[:1000]


class StateStore:
    def __init__(self, root: str | Path, session_id: str):
        if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", session_id):
            raise ValueError("session_id must be 1–80 letters, digits, hyphens or underscores")
        requested = Path(root).expanduser()
        if requested.is_symlink():
            raise ValueError("State run root cannot be a symlink")
        requested.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.root = requested.resolve(strict=True)
        self.session_id = session_id
        self.path = self.root / f"{session_id}.json"
        self._check_path()

    def _check_path(self) -> None:
        if self.path.is_symlink() or self.path.resolve().parent != self.root:
            raise ValueError("State path escapes approved run root")

    def load(self) -> dict:
        self._check_path()
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {}
        with os.fdopen(fd, "rb") as stream:
            if os.fstat(stream.fileno()).st_size > 512_000:
                raise ValueError("Stored session exceeds state limit")
            data = json.loads(stream.read(512_001))
        if not isinstance(data, dict) or data.get("schema_version") != 1:
            raise ValueError("Unsupported stored state schema")
        if data.get("session_id") != self.session_id:
            raise ValueError("Stored session identity mismatch")
        state = data.get("state")
        if not isinstance(state, dict):
            raise ValueError("Stored state must be an object")
        return state

    def save(self, state: dict) -> None:
        if not isinstance(state, dict):
            raise TypeError("state must be an object")
        self._check_path()
        clean = bounded(state)
        if isinstance(clean.get("messages"), list):
            clean["messages"] = bounded(state["messages"][-32:])
        payload = json.dumps({"schema_version": 1, "session_id": self.session_id,
                              "state": clean}, ensure_ascii=False, allow_nan=False).encode()
        if len(payload) > 512_000:
            raise ValueError("Session state exceeds 512 KB; reduce retained context")
        fd, temporary = tempfile.mkstemp(prefix=f".{self.session_id}-", suffix=".tmp", dir=self.root)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            self._check_path()
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


AgentStateStore = StateStore
