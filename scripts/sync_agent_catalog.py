#!/usr/bin/env python3
"""Synchronize CompBio Agent operational catalog SHA-256 digests, counts, and CLI pin."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


def sync_catalog(repo_root: Path, *, check_only: bool = False) -> tuple[str, int, dict[str, int]]:
    skills_root = repo_root / "skills"
    catalog_path = skills_root / "catalog.json"
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    entries = data["entries"]
    updated_entries = []
    for entry in sorted(entries, key=lambda r: r["id"]):
        skill_file = skills_root / entry["path"]
        if not skill_file.is_file():
            raise FileNotFoundError(f"Missing skill file: {skill_file}")
        digest = hashlib.sha256(skill_file.read_bytes()).hexdigest()
        row = dict(entry)
        row["sha256"] = digest
        updated_entries.append(row)

    layer_counts = dict(sorted(Counter(r["layer"] for r in updated_entries).items()))
    data["entries"] = updated_entries
    data["counts"] = {"entries": len(updated_entries), "layers": layer_counts}
    rendered = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    new_pin = hashlib.sha256(rendered.encode("utf-8")).hexdigest()

    cli_path = repo_root / "src" / "compbio_agent" / "cli.py"
    cli_text = cli_path.read_text(encoding="utf-8")
    pin_re = re.compile(r'^(PACKAGED_AGENT_CATALOG_SHA256\s*=\s*")([0-9a-f]{64})(")$', re.M)
    match = pin_re.search(cli_text)
    if not match:
        raise ValueError("Could not locate PACKAGED_AGENT_CATALOG_SHA256 in src/compbio_agent/cli.py")

    docs_skills_path = repo_root / "docs" / "skills.md"
    docs_pin_re = re.compile(r"(The bundled operational catalog has SHA-256 `)([0-9a-f]{64})(`)")
    docs_text = docs_skills_path.read_text(encoding="utf-8") if docs_skills_path.is_file() else None
    docs_match = docs_pin_re.search(docs_text) if docs_text is not None else None
    if docs_text is not None and not docs_match:
        raise ValueError("Could not locate bundled operational catalog SHA-256 in docs/skills.md")

    if check_only:
        cur_bytes = catalog_path.read_bytes()
        cur_pin = hashlib.sha256(cur_bytes).hexdigest()
        docs_pin = docs_match.group(2) if docs_match else cur_pin
        if cur_bytes.decode("utf-8") != rendered or match.group(2) != cur_pin or docs_pin != cur_pin:
            raise SystemExit(
                f"Operational catalog, CLI pin, or docs/skills.md pin is out of sync "
                f"(catalog={cur_pin}, expected={new_pin}, cli={match.group(2)}, docs={docs_pin}). "
                "Run scripts/sync_agent_catalog.py."
            )
        return cur_pin, len(updated_entries), layer_counts

    catalog_path.write_text(rendered, encoding="utf-8")
    new_cli = pin_re.sub(rf"\g<1>{new_pin}\g<3>", cli_text, count=1)
    cli_path.write_text(new_cli, encoding="utf-8")
    if docs_text is not None:
        new_docs = docs_pin_re.sub(rf"\g<1>{new_pin}\g<3>", docs_text, count=1)
        docs_skills_path.write_text(new_docs, encoding="utf-8")
    return new_pin, len(updated_entries), layer_counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify sync without modifying files")
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    pin, count, layers = sync_catalog(repo_root, check_only=args.check)
    print(f"Operational catalog synced: {count} entries ({layers}), SHA-256={pin}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
