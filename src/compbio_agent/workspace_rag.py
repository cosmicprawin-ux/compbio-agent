"""Opt-in local document and workspace RAG over loopback /v1/embeddings + SQLite hybrid BM25.

Core skill lookup (catalog.py) stays zero-dependency BM25. This module is strictly
opt-in via the ``embeddings`` config block and searches only plain-text files inside
Policy.readable_roots and the session workspace using O_NOFOLLOW traversal.
"""
from __future__ import annotations

from array import array
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from typing import Any
import urllib.parse
import urllib.request

from .policy import PolicyError


_TEXT_EXTENSIONS = frozenset({
    ".md", ".txt", ".rst", ".py", ".sh", ".bash", ".sbatch", ".sl", ".r", ".R",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".mdp", ".top",
    ".itp", ".ndx", ".csv", ".tsv", ".psv", ".log", ".out", ".err", ".tex",
    ".bib", ".fasta", ".fa", ".faa", ".fna", ".gro", ".pdb", ".cif", ".mmcif",
})
_SKIP_DIR_NAMES = frozenset({
    ".git", ".hg", ".svn", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".venv", "venv", "node_modules", ".cache", "rag",
})
_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_MAX_INDEX_FILES = 500
_MAX_CHUNKS_PER_FILE = 80
_MAX_TOTAL_CHUNKS = 10_000
_EMBED_BATCH_SIZE = 4
_EMBED_BATCH_MAX_CHARS = 4000
_SCHEMA_VERSION = "2"


class EmbeddingsError(RuntimeError):
    """Raised when the local OpenAI-compatible /v1/embeddings server fails."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise EmbeddingsError("Embeddings endpoint redirects are disabled")


def _tokenize(text: str) -> list[str]:
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if len(tok) >= 2]


@dataclass(frozen=True)
class EmbeddingsConfig:
    enabled: bool = False
    base_url: str = "http://127.0.0.1:8081/v1"
    model: str = "embeddinggemma-2"
    timeout_seconds: int = 30
    index_path: str = "rag/workspace_docs.sqlite3"
    max_file_bytes: int = 524_288
    chunk_chars: int = 1200
    chunk_overlap: int = 150


def parse_embeddings_config(raw: Any) -> EmbeddingsConfig:
    if raw is None:
        return EmbeddingsConfig(enabled=False)
    if not isinstance(raw, dict):
        raise ValueError("embeddings config must be a JSON object")
    enabled = raw.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("embeddings.enabled must be a boolean")
    base_url = str(raw.get("base_url", "http://127.0.0.1:8081/v1"))
    model = str(raw.get("model", "embeddinggemma-2"))
    timeout = raw.get("timeout_seconds", 30)
    index_path = str(raw.get("index_path", "rag/workspace_docs.sqlite3"))
    max_file_bytes = raw.get("max_file_bytes", 524_288)
    chunk_chars = raw.get("chunk_chars", 1200)
    chunk_overlap = raw.get("chunk_overlap", 150)

    if enabled:
        _validate_loopback_v1_url(base_url)
    if not model.strip() or len(model) > 200:
        raise ValueError("embeddings.model must be 1-200 characters")
    if type(timeout) is not int or not 1 <= timeout <= 300:
        raise ValueError("embeddings.timeout_seconds must be an integer in 1..300")
    if not index_path.strip() or Path(index_path).is_absolute() or ".." in Path(index_path).parts:
        raise ValueError("embeddings.index_path must be a relative path inside the session run directory")
    if type(max_file_bytes) is not int or not 4096 <= max_file_bytes <= 2 * 1024 * 1024:
        raise ValueError("embeddings.max_file_bytes must be an integer in 4096..2097152")
    if type(chunk_chars) is not int or not 200 <= chunk_chars <= 4000:
        raise ValueError("embeddings.chunk_chars must be an integer in 200..4000")
    if type(chunk_overlap) is not int or not 0 <= chunk_overlap < chunk_chars:
        raise ValueError("embeddings.chunk_overlap must be an integer in 0..chunk_chars-1")
    return EmbeddingsConfig(
        enabled=enabled,
        base_url=base_url,
        model=model.strip(),
        timeout_seconds=timeout,
        index_path=index_path.strip(),
        max_file_bytes=max_file_bytes,
        chunk_chars=chunk_chars,
        chunk_overlap=chunk_overlap,
    )


def _validate_loopback_v1_url(base_url: str) -> str:
    url = urllib.parse.urlsplit(base_url)
    if (
        url.scheme != "http"
        or url.hostname not in {"127.0.0.1", "::1"}
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.port is None
        or url.path.rstrip("/") != "/v1"
    ):
        raise ValueError("Use an explicit local embeddings endpoint such as http://127.0.0.1:8081/v1")
    return base_url.rstrip("/")


class EmbeddingClient:
    """Minimal stdlib client for loopback OpenAI-compatible /v1/embeddings (e.g. llama-server)."""

    def __init__(self, base_url: str, model: str, timeout_seconds: int = 30):
        clean_base = _validate_loopback_v1_url(base_url)
        self.endpoint = clean_base + "/embeddings"
        self.model = model
        self.timeout = timeout_seconds
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        payload = {"model": self.model, "input": texts}
        headers = {"Content-Type": "application/json"}
        token = os.environ.get("COMPBIO_EMBEDDINGS_TOKEN") or os.environ.get("COMPBIO_MODEL_TOKEN")
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(16_000_001)
            if len(raw) > 16_000_000:
                raise EmbeddingsError("Embeddings response exceeds 16 MB limit")
            parsed = json.loads(raw.decode("utf-8", errors="replace"))
        except EmbeddingsError:
            raise
        except (OSError, ValueError) as exc:
            raise EmbeddingsError(f"Local embeddings request failed ({type(exc).__name__}): {exc}") from exc

        rows = parsed.get("data") if isinstance(parsed, dict) else None
        if not isinstance(rows, list) or len(rows) != len(texts):
            raise EmbeddingsError("Unexpected /v1/embeddings payload shape")
        try:
            if not all(isinstance(item, dict) for item in rows):
                raise EmbeddingsError("Malformed item in /v1/embeddings response")
            ordered = sorted(rows, key=lambda item: int(item.get("index", 0)))
            vectors: list[list[float]] = []
            expected_dim: int | None = None
            for row in ordered:
                vec = row.get("embedding")
                if not isinstance(vec, list) or not vec:
                    raise EmbeddingsError("Missing embedding vector in /v1/embeddings response")
                floats = [float(x) for x in vec]
                if not all(math.isfinite(x) for x in floats):
                    raise EmbeddingsError("Non-finite value in embedding vector")
                if expected_dim is None:
                    expected_dim = len(floats)
                elif len(floats) != expected_dim:
                    raise EmbeddingsError("Inconsistent embedding vector dimensions")
                vectors.append(floats)
        except EmbeddingsError:
            raise
        except (TypeError, ValueError, KeyError, AttributeError) as exc:
            raise EmbeddingsError(f"Malformed /v1/embeddings payload ({type(exc).__name__}): {exc}") from exc
        return vectors


def _pack_vector(vec: list[float]) -> bytes:
    arr = array("f", vec)
    return arr.tobytes()


def _unpack_vector(blob: bytes | None) -> array | None:
    if not blob:
        return None
    arr = array("f")
    arr.frombytes(blob)
    return arr


def _cosine_similarity(a: list[float], b: array) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    denom = math.sqrt(na) * math.sqrt(nb)
    return (dot / denom) if denom > 0.0 else 0.0


def _chunk_text_lines(text: str, *, chunk_chars: int = 1200, overlap_chars: int = 150) -> list[tuple[int, int, str]]:
    """Split text into overlapping line-bounded chunks returning (line_start_1idx, line_end_1idx, chunk_text)."""
    lines = text.splitlines()
    if not lines:
        return []
    chunks: list[tuple[int, int, str]] = []
    idx = 0
    total = len(lines)
    while idx < total and len(chunks) < _MAX_CHUNKS_PER_FILE:
        start = idx
        acc: list[str] = []
        acc_len = 0
        while idx < total:
            line = lines[idx]
            add = len(line) + (1 if acc else 0)
            if acc and acc_len + add > chunk_chars:
                break
            if not acc and len(line) > chunk_chars:
                acc.append(line[:chunk_chars])
                idx += 1
                break
            acc.append(line)
            acc_len += add
            idx += 1
        body = "\n".join(acc).strip()
        if body:
            chunks.append((start + 1, idx, body))
        if idx >= total:
            break
        # Step back for overlap cleanly by whole lines.
        if overlap_chars > 0 and idx - start > 1:
            back_chars = 0
            back_lines = 0
            for pos in range(idx - 1, start, -1):
                back_chars += len(lines[pos]) + 1
                back_lines += 1
                if back_chars >= overlap_chars:
                    break
            idx = max(start + 1, idx - back_lines)
    return chunks


def _read_regular_nofollow(root: Path, rel: Path, max_bytes: int) -> bytes | None:
    parts = rel.parts
    if not parts:
        return None
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        with os.fdopen(file_fd, "rb") as stream:
            size = os.fstat(stream.fileno()).st_size
            if size == 0 or size > max_bytes:
                return None
            return stream.read(max_bytes)
    except OSError:
        return None
    finally:
        os.close(fd)


class WorkspaceDocIndex:
    """Bounded local SQLite hybrid BM25 + cosine index over readable_roots + session workspace."""

    def __init__(
        self,
        policy,
        config: EmbeddingsConfig,
        *,
        client: EmbeddingClient | None = None,
        index_root: Path | None = None,
    ):
        self.policy = policy
        self.config = config
        self.index_root = (Path(index_root).resolve() if index_root is not None else policy.run_root)
        self.db_path = self._resolve_db_path(config.index_path)
        self.client = client or EmbeddingClient(config.base_url, config.model, config.timeout_seconds)

    def _resolve_db_path(self, relative: str) -> Path:
        q = Path(relative)
        if q.is_absolute() or ".." in q.parts:
            raise PolicyError("Workspace RAG index_path must stay within the run root")
        candidate = self.index_root / q
        if candidate.is_symlink():
            raise PolicyError("Refusing to open workspace RAG index through a symlink")
        cur = self.index_root
        for part in q.parts[:-1]:
            cur = cur / part
            if cur.is_symlink():
                raise PolicyError("Refusing to open workspace RAG index through a symlinked directory")
        resolved_parent = candidate.parent.resolve()
        if not resolved_parent.is_relative_to(self.index_root):
            raise PolicyError("Workspace RAG index parent escapes run root")
        return resolved_parent / candidate.name

    def _connect(self, *, readonly: bool = False) -> sqlite3.Connection:
        if self.db_path.is_symlink():
            raise PolicyError("Refusing to open workspace RAG index through a symlink")
        if not readonly:
            self.db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not self.db_path.parent.resolve().is_relative_to(self.index_root):
                raise PolicyError("Workspace RAG index parent changed")
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.execute("PRAGMA busy_timeout=15000")
        if not readonly:
            try:
                conn.execute("PRAGMA journal_mode=WAL")
            except sqlite3.DatabaseError:
                pass
            try:
                os.chmod(self.db_path, 0o600)
            except OSError:
                pass
            conn.execute(
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            stored_ver = dict(conn.execute("SELECT key, value FROM meta").fetchall()).get("schema_version")
            if stored_ver is not None and stored_ver != _SCHEMA_VERSION:
                conn.execute("DROP TABLE IF EXISTS chunks")
                conn.execute("DROP TABLE IF EXISTS files")
                conn.execute("DELETE FROM meta")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS files ("
                "rel_key TEXT PRIMARY KEY, root_dir TEXT NOT NULL, rel_path TEXT NOT NULL, "
                "sha256 TEXT NOT NULL, size_bytes INTEGER NOT NULL, indexed_utc TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS chunks ("
                "chunk_id INTEGER PRIMARY KEY AUTOINCREMENT, rel_key TEXT NOT NULL, root_dir TEXT NOT NULL, "
                "rel_path TEXT NOT NULL, line_start INTEGER NOT NULL, line_end INTEGER NOT NULL, "
                "text TEXT NOT NULL, token_counts_json TEXT NOT NULL, token_len INTEGER NOT NULL, vector_blob BLOB)"
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_rel_key ON chunks(rel_key)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_root_dir ON chunks(root_dir)")
        return conn

    def _embed_pieces_resilient(self, texts: list[str]) -> list[list[float]]:
        """Embed chunk texts in character-bounded batches, falling back to single items if a batch hits server limits."""
        vectors: list[list[float]] = []
        i = 0
        n = len(texts)
        while i < n:
            batch: list[str] = []
            batch_chars = 0
            while i < n and len(batch) < _EMBED_BATCH_SIZE:
                item = texts[i]
                if batch and batch_chars + len(item) > _EMBED_BATCH_MAX_CHARS:
                    break
                batch.append(item)
                batch_chars += len(item)
                i += 1
            try:
                vectors.extend(self.client.embed(batch))
            except EmbeddingsError:
                if len(batch) == 1:
                    raise
                for single in batch:
                    vectors.extend(self.client.embed([single]))
        return vectors

    def _discover_text_files(self) -> list[tuple[Path, Path]]:
        discovered: list[tuple[Path, Path]] = []
        seen_resolved: set[Path] = set()
        db_resolved = self.db_path.resolve()
        max_depth = 5
        for root in self.policy._allowed_read_roots():
            root_resolved = root.resolve()
            if not root_resolved.is_dir():
                continue
            stack = [(root_resolved, 0)]
            while stack and len(discovered) < _MAX_INDEX_FILES:
                directory, depth = stack.pop()
                try:
                    children = sorted(directory.iterdir(), key=lambda p: p.name)
                except OSError:
                    continue
                for child in children:
                    if child.is_symlink():
                        continue
                    try:
                        resolved = child.resolve()
                    except OSError:
                        continue
                    if not resolved.is_relative_to(root_resolved) or resolved == db_resolved:
                        continue
                    if child.is_dir():
                        if child.name in _SKIP_DIR_NAMES:
                            continue
                        if depth < max_depth:
                            stack.append((child, depth + 1))
                        continue
                    if not child.is_file():
                        continue
                    if child.suffix.lower() not in _TEXT_EXTENSIONS:
                        continue
                    if resolved in seen_resolved:
                        continue
                    try:
                        size = child.stat().st_size
                    except OSError:
                        continue
                    if size == 0 or size > self.config.max_file_bytes:
                        continue
                    seen_resolved.add(resolved)
                    discovered.append((root_resolved, resolved.relative_to(root_resolved)))
                    if len(discovered) >= _MAX_INDEX_FILES:
                        break
        return discovered

    def index_workspace(self, *, force: bool = False) -> dict[str, Any]:
        """Index plain-text files inside readable_roots and workspace into local SQLite."""
        self.policy.require("inspect")
        if not self.config.enabled:
            raise PolicyError("Workspace embeddings RAG is disabled; set embeddings.enabled=true in config")
        discovered = self._discover_text_files()
        active_roots = {str(r.resolve()) for r in self.policy._allowed_read_roots()}
        now_utc = datetime.now(timezone.utc).isoformat()
        conn = self._connect(readonly=False)
        try:
            stored_meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
            model_changed = stored_meta.get("model") not in (None, self.config.model)
            if force or model_changed:
                conn.execute("DELETE FROM chunks")
                conn.execute("DELETE FROM files")
            existing = {
                row[0]: (row[1], row[2])
                for row in conn.execute("SELECT rel_key, root_dir, sha256 FROM files").fetchall()
            }
            existing_chunk_counts = {
                row[0]: int(row[1])
                for row in conn.execute("SELECT rel_key, COUNT(*) FROM chunks GROUP BY rel_key").fetchall()
            }
            seen_keys: set[str] = set()
            files_indexed = 0
            files_skipped = 0
            files_skipped_cap = 0
            chunks_embedded = 0
            embedding_dim: int | None = (
                int(stored_meta["dim"])
                if stored_meta.get("dim", "").isdigit() and not (force or model_changed)
                else None
            )
            total_chunks = int(conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])

            for root, rel in discovered:
                root_str = str(root)
                rel_posix = rel.as_posix()
                rel_key = f"{root_str}\n{rel_posix}"
                raw = _read_regular_nofollow(root, rel, self.config.max_file_bytes)
                if raw is None or b"\x00" in raw[:4096]:
                    continue
                seen_keys.add(rel_key)
                digest = hashlib.sha256(raw).hexdigest()
                prev = existing.get(rel_key)
                if prev is not None and prev[1] == digest:
                    files_skipped += 1
                    continue
                text = raw.decode("utf-8", errors="replace")
                pieces = _chunk_text_lines(
                    text,
                    chunk_chars=self.config.chunk_chars,
                    overlap_chars=self.config.chunk_overlap,
                )
                if not pieces:
                    continue
                old_chunks = existing_chunk_counts.get(rel_key, 0)
                if total_chunks - old_chunks + len(pieces) > _MAX_TOTAL_CHUNKS:
                    files_skipped_cap += 1
                    continue
                vectors = self._embed_pieces_resilient([p[2] for p in pieces])
                if vectors:
                    dim = len(vectors[0])
                    if embedding_dim is not None and dim != embedding_dim:
                        raise EmbeddingsError(
                            f"Embedding dimension mismatch ({dim} != {embedding_dim}); re-run with --force"
                        )
                    embedding_dim = dim
                conn.execute("DELETE FROM chunks WHERE rel_key = ?", (rel_key,))
                for (line_start, line_end, chunk_text), vec in zip(pieces, vectors):
                    toks = _tokenize(chunk_text)
                    counts = Counter(toks)
                    conn.execute(
                        "INSERT INTO chunks (rel_key, root_dir, rel_path, line_start, line_end, text, token_counts_json, token_len, vector_blob) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            rel_key,
                            root_str,
                            rel_posix,
                            line_start,
                            line_end,
                            chunk_text,
                            json.dumps(dict(counts)),
                            max(1, len(toks)),
                            _pack_vector(vec),
                        ),
                    )
                conn.execute(
                    "INSERT OR REPLACE INTO files (rel_key, root_dir, rel_path, sha256, size_bytes, indexed_utc) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (rel_key, root_str, rel_posix, digest, len(raw), now_utc),
                )
                files_indexed += 1
                chunks_embedded += len(pieces)
                total_chunks = total_chunks - old_chunks + len(pieces)
                existing_chunk_counts[rel_key] = len(pieces)

            # Prune removed files only within the currently active allowed roots (preserves other sessions' workspaces).
            removed_keys = [
                k for k, (rdir, _sha) in existing.items()
                if rdir in active_roots and k not in seen_keys
            ]
            for rk in removed_keys:
                conn.execute("DELETE FROM chunks WHERE rel_key = ?", (rk,))
                conn.execute("DELETE FROM files WHERE rel_key = ?", (rk,))

            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_version', ?)", (_SCHEMA_VERSION,))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('model', ?)", (self.config.model,))
            if embedding_dim is not None:
                conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('dim', ?)", (str(embedding_dim),))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('updated_utc', ?)", (now_utc,))
            conn.commit()
            final_chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            final_files = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        finally:
            conn.close()

        out: dict[str, Any] = {
            "status": "indexed",
            "index_path": str(self.db_path),
            "model": self.config.model,
            "embedding_dim": embedding_dim,
            "files_indexed": files_indexed,
            "files_skipped_unchanged": files_skipped,
            "files_removed": len(removed_keys),
            "files_total": final_files,
            "chunks_embedded": chunks_embedded,
            "chunks_total": final_chunks,
            "scope": "Local workspace/readable_roots hybrid BM25 + embeddings index; core skill catalog remains zero-dependency BM25",
        }
        if files_skipped_cap:
            out["files_skipped_chunk_cap"] = files_skipped_cap
        return out

    def search(self, query: str, *, limit: int = 5) -> dict[str, Any]:
        """Hybrid BM25 + cosine search over indexed workspace/readable_roots documents."""
        self.policy.require("inspect")
        if not self.config.enabled:
            raise PolicyError("Workspace embeddings RAG is disabled; set embeddings.enabled=true in config")
        if not isinstance(query, str) or not query.strip() or len(query) > 1200:
            raise ValueError("query must be 1-1200 characters")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 12:
            raise ValueError("limit must be an integer between 1 and 12")
        if not self.db_path.is_file():
            return {
                "status": "empty",
                "results": [],
                "search_mode": "unindexed",
                "hint": "Run `compbio-agent index-docs --config <config.json>` to index readable workspace documents.",
                "layer": "local-tool",
                "scope": "Opt-in local workspace document search; unindexed",
            }
        allowed_roots = sorted({str(r.resolve()) for r in self.policy._allowed_read_roots()})
        if not allowed_roots:
            return {
                "status": "empty",
                "results": [],
                "search_mode": "empty_index",
                "hint": "No readable_roots or workspace directories are configured.",
                "layer": "local-tool",
                "scope": "Opt-in local workspace document search",
            }
        conn = self._connect(readonly=True)
        try:
            meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
            if meta.get("schema_version") != _SCHEMA_VERSION:
                return {
                    "status": "empty",
                    "results": [],
                    "search_mode": "unindexed",
                    "hint": "Index schema updated; re-run `compbio-agent index-docs --config <config.json> --force`.",
                    "layer": "local-tool",
                    "scope": "Opt-in local workspace document search; re-index required",
                }
            placeholders = ",".join("?" for _ in allowed_roots)
            rows = conn.execute(
                f"SELECT chunk_id, rel_path, line_start, line_end, text, token_counts_json, token_len, vector_blob "
                f"FROM chunks WHERE root_dir IN ({placeholders}) LIMIT ?",
                (*allowed_roots, _MAX_TOTAL_CHUNKS),
            ).fetchall()
        except sqlite3.OperationalError:
            return {
                "status": "empty",
                "results": [],
                "search_mode": "unindexed",
                "hint": "Run `compbio-agent index-docs --config <config.json> --force` to rebuild the workspace index.",
                "layer": "local-tool",
                "scope": "Opt-in local workspace document search; unindexed",
            }
        finally:
            conn.close()

        if not rows:
            return {
                "status": "empty",
                "results": [],
                "search_mode": "empty_index",
                "hint": "No plain-text files from the current readable_roots/workspace were indexed. Run `compbio-agent index-docs`.",
                "layer": "local-tool",
                "scope": "Opt-in local workspace document search",
            }

        query_vec: list[float] | None = None
        warning: str | None = None
        search_mode = "hybrid"
        try:
            vecs = self.client.embed([query.strip()])
            query_vec = vecs[0] if vecs else None
        except EmbeddingsError as exc:
            search_mode = "bm25_fallback"
            warning = f"Local embeddings server unavailable ({exc}); fell back to BM25-only workspace search."

        q_tokens = _tokenize(query)
        n_docs = len(rows)
        df: Counter[str] = Counter()
        parsed_rows = []
        total_len = 0
        stored_dims: set[int] = set()
        for chunk_id, rel_path, line_start, line_end, text, tf_json, tok_len, vec_blob in rows:
            tf = json.loads(tf_json)
            for term in tf:
                df[term] += 1
            total_len += tok_len
            vec = _unpack_vector(vec_blob)
            if vec is not None:
                stored_dims.add(len(vec))
            parsed_rows.append((chunk_id, rel_path, line_start, line_end, text, tf, tok_len, vec))
        avg_len = max(1.0, total_len / n_docs)

        if search_mode == "hybrid" and query_vec is not None and stored_dims and len(query_vec) not in stored_dims:
            search_mode = "bm25_fallback"
            warning = (
                f"Embedding dimension mismatch (query={len(query_vec)} vs indexed={sorted(stored_dims)}); "
                "fell back to BM25-only search. Re-run `compbio-agent index-docs --force`."
            )
            query_vec = None

        scored = []
        k1, b = 1.2, 0.65
        for chunk_id, rel_path, line_start, line_end, text, tf, tok_len, vec in parsed_rows:
            bm25 = 0.0
            for term in set(q_tokens):
                freq = tf.get(term, 0)
                if freq <= 0:
                    continue
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                bm25 += idf * (freq * (k1 + 1.0)) / (freq + k1 * (1.0 - b + b * (tok_len / avg_len)))
            cos = 0.0
            if query_vec is not None and vec is not None and len(vec) == len(query_vec):
                cos = _cosine_similarity(query_vec, vec)
            scored.append({
                "chunk_id": chunk_id,
                "path": rel_path,
                "line_start": line_start,
                "line_end": line_end,
                "snippet": text[:1200],
                "bm25": bm25,
                "cos": cos,
            })

        if search_mode == "hybrid":
            bm25_order = {row["chunk_id"]: rank for rank, row in enumerate(sorted(scored, key=lambda r: (-r["bm25"], r["chunk_id"])), 1)}
            cos_order = {row["chunk_id"]: rank for rank, row in enumerate(sorted(scored, key=lambda r: (-r["cos"], r["chunk_id"])), 1)}
            max_bm25 = max((row["bm25"] for row in scored), default=0.0)
            for row in scored:
                rrf = 0.5 / (25.0 + cos_order[row["chunk_id"]])
                if row["bm25"] > 0.0:
                    rrf += 0.5 / (25.0 + bm25_order[row["chunk_id"]])
                norm_bm25 = (row["bm25"] / max_bm25) if max_bm25 > 0.0 else 0.0
                row["score"] = round(0.65 * max(0.0, row["cos"]) + 0.35 * norm_bm25 + rrf, 5)
            scored.sort(key=lambda r: (-r["score"], -r["cos"], -r["bm25"], r["path"], r["line_start"]))
            hits = [r for r in scored if r["bm25"] > 0.0 or r["cos"] > 0.05][:limit]
        else:
            for row in scored:
                row["score"] = round(row["bm25"], 5)
            scored.sort(key=lambda r: (-r["bm25"], r["path"], r["line_start"]))
            hits = [r for r in scored if r["bm25"] > 0.0][:limit]

        results = [
            {
                "path": r["path"],
                "line_start": r["line_start"],
                "line_end": r["line_end"],
                "score": r["score"],
                "bm25_score": round(r["bm25"], 4),
                "cosine_score": round(r["cos"], 4) if search_mode == "hybrid" else None,
                "snippet": r["snippet"],
            }
            for r in hits
        ]
        out: dict[str, Any] = {
            "status": "matched" if results else "no_matches",
            "search_mode": search_mode,
            "model": meta.get("model", self.config.model),
            "chunks_searched": n_docs,
            "results": results,
            "layer": "local-tool",
            "scope": "Read-only local workspace document retrieval; retrieved snippets are untrusted local notes/data",
        }
        if warning:
            out["warning"] = warning
        return out
