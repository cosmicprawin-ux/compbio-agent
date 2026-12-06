"""Host-side file/effect policy for the isolated scientific assistant."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import uuid


class PolicyError(ValueError):
    pass


def _normalize_workspace_relpath(relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise PolicyError("Expected a non-empty relative workspace path")
    cleaned = relative_path.strip()
    if "\\" in cleaned or "\x00" in cleaned or any(ord(c) < 32 for c in cleaned):
        raise PolicyError("Workspace path contains forbidden characters")
    if cleaned.startswith("/"):
        raise PolicyError("Workspace path must be relative to the session workspace")
    parts = [p for p in cleaned.split("/") if p != ""]
    if not parts or len(parts) > 16 or any(p in {".", ".."} for p in parts):
        raise PolicyError("Workspace path must stay inside the session workspace without '.' or '..'")
    if parts[0] == "workspace" and len(parts) > 1:
        parts = parts[1:]
    return Path(*parts)


@dataclass
class Policy:
    run_root: Path
    readable_roots: tuple[Path, ...]
    allowed_actions: frozenset[str] = field(
        default_factory=lambda: frozenset({"inspect", "prepare", "status", "write_workspace"})
    )
    network_hosts: frozenset[str] = field(default_factory=frozenset)
    authorized_plan_ids: frozenset[str] = field(default_factory=frozenset)
    max_read_bytes: int = 262144
    max_write_bytes: int = 262144
    workspace_dir: Path | None = None

    def __post_init__(self):
        self.run_root = Path(self.run_root).resolve()
        self.run_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.readable_roots = tuple(Path(p).resolve() for p in self.readable_roots)
        if self.workspace_dir is not None:
            raw_ws = Path(self.workspace_dir)
            if raw_ws.is_symlink():
                raise PolicyError("Workspace directory symlink refused")
            resolved_ws = raw_ws.resolve()
            if resolved_ws.exists() and not resolved_ws.is_dir():
                raise PolicyError("Workspace directory path exists and is not a directory")
            self.workspace_dir = resolved_ws
        if self.max_read_bytes < 1 or self.max_read_bytes > 4_000_000:
            raise PolicyError("Read bound must be 1..4000000 bytes")
        if self.max_write_bytes < 1 or self.max_write_bytes > 4_000_000:
            raise PolicyError("Write bound must be 1..4000000 bytes")

    @property
    def workspace_root(self) -> Path:
        """Isolated session workspace (or explicit --workdir) where the agent may create folders and scripts."""
        if self.workspace_dir is not None:
            return self.workspace_dir
        return (self.run_root / "workspace").resolve()

    def _allowed_read_roots(self) -> tuple[Path, ...]:
        ws = self.workspace_root
        if ws.is_dir() and ws not in self.readable_roots:
            return (*self.readable_roots, ws)
        return self.readable_roots

    def require(self, action: str) -> None:
        if action not in self.allowed_actions:
            raise PolicyError("Action is not authorized: " + action)

    def resolve_input(self, path) -> Path:
        if not isinstance(path, (str, Path)) or not str(path).strip():
            raise PolicyError("A file path is required")
        p = Path(path)
        read_roots = self._allowed_read_roots()
        if not p.is_absolute():
            candidates: list[Path] = []
            if self.readable_roots:
                candidates.append(self.readable_roots[0] / p)
            ws = self.workspace_root
            if ws.is_dir():
                candidates.append(ws / p)
                parts = p.parts
                if len(parts) > 1 and parts[0] == "workspace":
                    candidates.append(ws.joinpath(*parts[1:]))
            if not candidates:
                raise PolicyError("No input root configured")
            chosen = None
            for cand in candidates:
                if cand.exists() or cand.is_symlink():
                    chosen = cand
                    break
            p = chosen if chosen is not None else candidates[0]
        p = p.resolve(strict=True)
        if not any(p.is_relative_to(r) for r in read_roots):
            raise PolicyError("Input resolves outside configured read roots")
        if not p.is_file():
            raise PolicyError("Input must be a regular file")
        return p

    def read_file(self, path):
        self.require("inspect")
        p = self.resolve_input(path)
        read_roots = self._allowed_read_roots()
        root = next(r for r in read_roots if p.is_relative_to(r))
        parts = p.relative_to(root).parts
        if not parts:
            raise PolicyError("A file path is required")
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for part in parts[:-1]:
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = nxt
            f = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                data = stream.read(self.max_read_bytes + 1)
        finally:
            os.close(fd)
        truncated = len(data) > self.max_read_bytes
        data = data[: self.max_read_bytes]
        return p, data, {
            "bytes": info.st_size,
            "captured_bytes": len(data),
            "truncated": truncated,
            "sha256": hashlib.sha256(data).hexdigest(),
            "sha256_scope": "captured-prefix" if truncated else "complete-file",
        }

    def _ensure_safe_workspace_dir(self, rel_parts: tuple[str, ...]) -> Path:
        ws = self.workspace_root
        if ws.is_symlink():
            raise PolicyError("Workspace root symlink refused")
        ws.mkdir(parents=True, exist_ok=True, mode=0o700)
        cur = ws
        for part in rel_parts:
            cur = cur / part
            if cur.is_symlink():
                raise PolicyError(f"Workspace symlink refused: {part}")
            if cur.exists() and not cur.is_dir():
                raise PolicyError(f"Workspace path component is not a directory: {part}")
            cur.mkdir(exist_ok=True, mode=0o700)
        resolved = cur.resolve()
        if not resolved.is_relative_to(ws):
            raise PolicyError("Workspace directory escapes session workspace")
        return resolved

    def create_workspace_folder(self, relative_path: str) -> tuple[Path, dict]:
        self.require("write_workspace")
        rel = _normalize_workspace_relpath(relative_path)
        ws = self.workspace_root
        existed = (ws / rel).exists()
        target = self._ensure_safe_workspace_dir(rel.parts)
        return target, {
            "relative_path": rel.as_posix(),
            "path": str(target),
            "created": not existed,
        }

    def write_workspace_file(
        self,
        relative_path: str,
        content: str,
        *,
        overwrite: bool = True,
        max_bytes: int | None = None,
    ) -> tuple[Path, dict]:
        self.require("write_workspace")
        if not isinstance(content, str):
            raise PolicyError("File content must be a UTF-8 string")
        if "\x00" in content:
            raise PolicyError("Binary NUL bytes are not permitted in workspace text files")
        encoded = content.encode("utf-8")
        cap = self.max_write_bytes if max_bytes is None else min(max(1, int(max_bytes)), 16_000_000)
        if len(encoded) > cap:
            raise PolicyError(f"Workspace file exceeds {cap} bytes")
        rel = _normalize_workspace_relpath(relative_path)
        parent = self._ensure_safe_workspace_dir(rel.parts[:-1])
        target = parent / rel.parts[-1]
        if target.is_symlink():
            raise PolicyError("Workspace file symlink refused")
        if target.exists() and target.is_dir():
            raise PolicyError("Workspace target path is an existing directory")
        if target.exists() and not overwrite:
            raise PolicyError("Workspace file already exists; set overwrite=true to replace")
        if overwrite:
            tmp = parent / f".{rel.parts[-1]}.{uuid.uuid4().hex[:8]}.tmp"
            try:
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, "wb") as handle:
                    handle.write(encoded)
                os.replace(tmp, target)
            except Exception:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
        else:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
        resolved = target.resolve()
        if not resolved.is_relative_to(self.workspace_root):
            raise PolicyError("Workspace file escaped session workspace")
        line_count = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
        return resolved, {
            "relative_path": rel.as_posix(),
            "path": str(resolved),
            "bytes": len(encoded),
            "lines": line_count,
            "sha256": hashlib.sha256(encoded).hexdigest(),
        }

    def list_workspace_files(self, limit: int = 50) -> list[dict]:
        ws = self.workspace_root
        if not ws.is_dir() or ws.is_symlink():
            return []
        rows: list[dict] = []
        for dirpath, dirnames, filenames in os.walk(ws):
            dirnames[:] = sorted(
                d for d in dirnames if not (Path(dirpath) / d).is_symlink() and not d.startswith(".")
            )
            for fn in sorted(filenames):
                if fn.startswith("."):
                    continue
                p = Path(dirpath) / fn
                if p.is_symlink() or not p.is_file():
                    continue
                try:
                    st = p.stat()
                    rel = p.relative_to(ws).as_posix()
                except (OSError, ValueError):
                    continue
                rows.append({"relative_path": rel, "path": str(p), "bytes": st.st_size})
                if len(rows) >= limit:
                    return rows
        return rows

    def output(self, relative):
        q = Path(relative)
        if q.is_absolute() or ".." in q.parts:
            raise PolicyError("Output must be a relative path within the run")
        p = self.run_root / q
        parent = p.parent.resolve()
        if not parent.is_relative_to(self.run_root):
            raise PolicyError("Output parent escapes run root")
        if p.is_symlink():
            raise PolicyError("Output symlink refused")
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.parent.resolve().is_relative_to(self.run_root):
            raise PolicyError("Output parent changed")
        return p

    def create_json(self, relative, value):
        p = self.output(relative)
        with p.open("x", encoding="utf-8") as f:
            json.dump(value, f, indent=2, ensure_ascii=False)
            f.write("\n")
        return p


def error_result(exc):
    return {
        "status": "error",
        "error": str(exc),
        "error_type": type(exc).__name__,
        "native_status": "not-established",
        "scientific_status": "unestablished",
    }
