"""Bounded, hash-checked retrieval from a local, explicitly supplied skill catalog.

Each skill resolves within its owning catalog. Skill passages are procedural
guidance; they do not establish the validity of a scientific result or paper.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


_STOP_WORDS = frozenset("a an and are as at be by can for from how i in is it my of on or should so that the their this to use was what when where which who will with would you your".split())


# Map well-established method terminology that is absent from catalog titles.
_METHOD_ALIASES = {"mbar": "free-energy-bar-audit", "pymbar": "free-energy-bar-audit"}


def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", value.lower())) - _STOP_WORDS


@dataclass(frozen=True)
class CatalogRoot:
    """Local ownership for an independently versioned catalog."""

    name: str
    path: Path
    sha256: str


def _relative_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("Catalog paths must be nonempty relative paths")
    if ".." in Path(relative).parts:
        raise ValueError("Catalog path traversal is forbidden")
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError("Catalog path escapes skills root")
    return candidate


class SkillCatalog:
    """Unified lookup while keeping file resolution and pin checks local to each owner."""

    def __init__(self, root: str | Path, include_palmetto: bool = False, expected: str | None = None,
                 *, agent_root: str | Path | None = None, agent_expected: str | None = None):
        self.include_palmetto = include_palmetto
        self.entries: dict[str, dict[str, Any]] = {}
        self._owners: dict[str, CatalogRoot] = {}
        self.catalogs: dict[str, CatalogRoot] = {}
        self._add_catalog("scientific", root, expected, {"scientific"} if agent_root is not None else None)
        if agent_root is not None:
            agent_dir = Path(agent_root).expanduser().resolve(strict=True)
            science_dir = self.catalogs["scientific"].path
            if agent_dir.is_relative_to(science_dir) or science_dir.is_relative_to(agent_dir):
                raise ValueError("Scientific and Agent catalogs must have separate, non-overlapping roots")
            self._add_catalog("agent", agent_root, agent_expected, {"execution", "palmetto"})

    def _add_catalog(self, name: str, root: str | Path, expected: str | None, layers: set[str] | None) -> None:
        directory = Path(root).expanduser().resolve(strict=True)
        index = _relative_path(directory, "catalog.json")
        if not index.is_file() or index.stat().st_size > 8_000_000:
            raise ValueError(f"Missing or oversized {name} catalog")
        with index.open("rb") as stream:
            raw_catalog = stream.read(8_000_001)
        if len(raw_catalog) > 8_000_000:
            raise ValueError(f"Oversized {name} catalog")
        pin = hashlib.sha256(raw_catalog).hexdigest()
        if expected is not None and pin != expected:
            raise ValueError(f"Pinned skills catalog hash mismatch ({name}); adopt a new release explicitly")
        data = json.loads(raw_catalog)
        if not isinstance(data, dict) or data.get("schema_version", data.get("schema")) != 1:
            raise ValueError(f"Expected skill catalog schema 1 ({name})")
        entries = data.get("entries")
        if not isinstance(entries, list) or len(entries) > 20_000:
            raise ValueError(f"Invalid or oversized catalog entries ({name})")
        owner = CatalogRoot(name, directory, pin)
        for item in entries:
            if not isinstance(item, dict):
                raise ValueError("Catalog entry must be an object")
            item = dict(item, catalog=name)
            skill_id = item.get("id")
            if not isinstance(skill_id, str) or not skill_id or len(skill_id) > 200:
                raise ValueError("Invalid skill ID")
            if skill_id in self.entries:
                raise ValueError(f"Duplicate skill ID: {skill_id}")
            if layers is not None and item.get("layer") not in layers:
                raise ValueError(f"Skill {skill_id} has a layer outside the {name} catalog")
            _relative_path(directory, item.get("path", ""))
            if not re.fullmatch(r"[0-9a-fA-F]{64}", str(item.get("sha256", ""))):
                raise ValueError(f"Missing SHA-256: {skill_id}")
            item["sha256"] = item["sha256"].lower()
            self.entries[skill_id] = item
            self._owners[skill_id] = owner
        self.catalogs[name] = owner

    def search(self, query: str, layer: str | None = None, limit: int = 8) -> list[dict]:
        if not isinstance(query, str):
            raise TypeError("query must be text")
        query = query[:16_000]
        terms = _tokens(query)
        aliases = {_METHOD_ALIASES[term] for term in terms if term in _METHOD_ALIASES}
        limit = max(0, min(int(limit), 32))
        if not terms or not limit:
            return []
        ranked = []
        for item in self.entries.values():
            if item.get("layer") == "palmetto" and not self.include_palmetto:
                continue
            if layer is not None and item.get("layer") != layer:
                continue
            title = _tokens(" ".join(str(item.get(k, "")) for k in ("id", "name", "topic", "family")))
            body = _tokens(" ".join(str(item.get(k, "")) for k in ("description", "subject", "keywords")))
            exact = item["id"].lower() in query.lower().split() or item["id"].lower() == query.strip().lower()
            score = 100 * exact + 50 * (item["id"] in aliases) + 4 * len(terms & title) + len(terms & body)
            if score:
                ranked.append((score, item["id"], item))
        ranked.sort(key=lambda row: (-row[0], row[1]))
        return [dict(item, retrieval_score=score) for score, _, item in ranked[:limit]]

    def load(self, skill_id: str) -> dict:
        if skill_id not in self.entries:
            raise KeyError(f"Unknown skill ID: {skill_id}")
        item = self.entries[skill_id]
        path = _relative_path(self._owners[skill_id].path, item["path"])
        if not path.is_file() or path.stat().st_size > 512_000:
            raise ValueError(f"Missing or oversized skill file: {skill_id}")
        with path.open("rb") as stream:
            raw = stream.read(512_001)
        if len(raw) > 512_000:
            raise ValueError(f"Oversized skill file: {skill_id}")
        digest = hashlib.sha256(raw).hexdigest()
        if digest != item["sha256"]:
            raise ValueError(f"Skill integrity mismatch: {skill_id}")
        return dict(item, text=raw.decode("utf-8"), sha256=digest, source_path=item["path"])

    def evidence(self, query: str, limit: int = 4) -> list[dict]:
        """Return actual matched file passages, never inferred scientific support."""
        terms = _tokens(query[:16_000])
        limit = max(0, min(int(limit), 12))
        passages = []
        for item in self.search(query, limit=min(12, max(limit * 2, 1))):
            loaded = self.load(item["id"])
            lines = loaded["text"].splitlines()
            # Fixed windows preserve exact, reproducible source line locators.
            for start in range(0, len(lines), 12):
                chunk = "\n".join(lines[start:start + 12])
                score = len(terms & _tokens(chunk))
                if score:
                    # Bound passage text without inventing an end-of-line locator.
                    chunk = chunk[:2400]
                    passages.append((score, item["id"], start, {
                        "skill_id": item["id"], "layer": item.get("layer"), "catalog": item["catalog"],
                        "source_path": loaded["source_path"], "sha256": loaded["sha256"],
                        "locator": {"line_start": start + 1, "line_end": min(start + 12, len(lines)),
                                    "max_characters": 2400},
                        "text": chunk,
                        "passage_sha256": hashlib.sha256(chunk.encode()).hexdigest(),
                        "evidence_kind": "skill_guidance",
                        "qualification": item.get("qualification"),
                    }))
        passages.sort(key=lambda row: (-row[0], row[1], row[2]))
        # Prefer breadth over several near-duplicate windows from one skill.
        result, seen = [], set()
        for _, skill_id, _, passage in passages:
            if skill_id not in seen:
                seen.add(skill_id)
                result.append(passage)
                if len(result) >= limit:
                    break
        return result if limit else []

    def verify(self) -> dict:
        failures = []
        catalogs = {name: {"sha256": owner.sha256, "total": 0, "verified": 0} for name, owner in self.catalogs.items()}
        for skill_id in sorted(self.entries):
            name = self._owners[skill_id].name
            catalogs[name]["total"] += 1
            try:
                self.load(skill_id)
            except (OSError, ValueError, UnicodeError) as exc:
                failures.append({"id": skill_id, "catalog": name, "error": str(exc)[:400]})
            else:
                catalogs[name]["verified"] += 1
        return {"schema_version": 1, "total": len(self.entries),
                "verified": len(self.entries) - len(failures), "ok": not failures,
                "catalogs": catalogs, "failures": failures}
