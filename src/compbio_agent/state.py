"""Private bounded JSON conversation state, scoped to a host-approved run root."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any


# Canonical domain/engine families and concrete anchor tokens for multi-turn
# retrieval anchoring. Kept compact and strictly public/portable.
ENGINE_HINTS: dict[str, tuple[str, ...]] = {
    "gromacs": ("gromacs", "gmx", "mdrun", "grompp", "convert-tpr", "tpr", "cpt", "xtc", "edr", "lincs"),
    "amber": ("amber", "pmemd", "sander", "cpptraj", "tleap", "mmpbsa", "mmgbsa", "prmtop", "rst7", "ncrst"),
    "openmm": ("openmm", "modeller", "amber14-all", "gbn2"),
    "namd": ("namd", "psf", "dcd", "xsc"),
    "vina": ("vina", "autodock", "meeko", "pdbqt"),
    "haddock3": ("haddock", "haddock3"),
    "alphafold3": ("alphafold3", "af3", "alphafold", "colabfold"),
    "boltz2": ("boltz", "boltz2", "boltz-2"),
    "chai1": ("chai1", "chai-1"),
    "esm": ("esm2", "esm-2", "esm3", "esmfold", "plm"),
    "rfdiffusion": ("rfdiffusion", "ligandmpnn", "proteinmpnn"),
    "rnaseq": ("deseq2", "edger", "rnaseq", "rna-seq", "salmon", "tximport"),
    "scrnaseq": ("scanpy", "seurat", "anndata", "h5ad", "single-cell", "scrna", "soupx"),
    "free-energy": ("fep", "mbar", "pymbar", "wham", "alchemical", "abfe", "rbfe", "pmf", "umbrella", "lomap"),
    "electrostatics": ("delphi", "pydelphi", "propka", "pka", "pqr", "electrostatics"),
    "slurm": ("slurm", "sbatch", "squeue", "sacct", "palmetto", "a100", "h100", "h200"),
}

_PRIMARY_FAMILIES = frozenset(k for k in ENGINE_HINTS if k != "slurm")


def extract_domain_hints(text: str) -> list[str]:
    """Extract canonical engine/workflow anchor terms present in text."""
    if not isinstance(text, str) or not text:
        return []
    lowered = text.lower()
    tokens = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", lowered))
    plain_tokens = set(re.findall(r"[a-z0-9]+", lowered))
    all_tokens = tokens | plain_tokens
    hints: list[str] = []
    for family, triggers in ENGINE_HINTS.items():
        matched = [t for t in triggers if t in all_tokens]
        if matched:
            if family not in hints:
                hints.append(family)
            for term in matched[:2]:
                normalized = term.replace("-", "")
                if term not in hints:
                    hints.append(term)
                elif normalized not in hints:
                    hints.append(normalized)
    return hints[:10]


def hint_families(hints: list[str] | None) -> set[str]:
    """Return canonical primary engine families represented by a hint list."""
    if not hints:
        return set()
    return {h for h in hints if h in _PRIMARY_FAMILIES}


def merge_session_hints(existing: list[str] | None, message: str, turn_kind: str,
                        *, explicit_reset: bool = False) -> list[str]:
    """Update active engine/workflow hints across turns without cross-engine drift."""
    prior = [str(h) for h in (existing or []) if isinstance(h, str) and h]
    fresh = extract_domain_hints(message)
    if explicit_reset:
        return fresh[:10]
    if turn_kind in ("followup", "status"):
        merged = list(prior)
        for item in fresh:
            if item not in merged:
                merged.append(item)
        return merged[:10]
    # On a substantive task turn: if the user named a brand-new primary engine
    # family without mentioning prior families, switch hints cleanly.
    prior_fams = hint_families(prior)
    fresh_fams = hint_families(fresh)
    if fresh_fams and not (fresh_fams & prior_fams):
        return fresh[:10]
    if fresh:
        merged = list(fresh)
        for item in prior:
            if item not in merged:
                merged.append(item)
        return merged[:10]
    return prior[:10]


def update_session_memory(task_state: dict, tool_results: list[dict] | None = None,
                          selected_skills: list[dict] | None = None) -> dict:
    """Maintain compact structured facts (files, plans, jobs, read skills) across turns."""
    existing = task_state.get("session_memory")
    memory = dict(existing) if isinstance(existing, dict) else {}
    inspected = list(memory.get("inspected_files", [])) if isinstance(memory.get("inspected_files"), list) else []
    plans = list(memory.get("prepared_plans", [])) if isinstance(memory.get("prepared_plans"), list) else []
    jobs = list(memory.get("observed_jobs", [])) if isinstance(memory.get("observed_jobs"), list) else []
    read_skills = list(memory.get("read_skills", [])) if isinstance(memory.get("read_skills"), list) else []

    for rec in (tool_results or []):
        if not isinstance(rec, dict) or rec.get("status") != "returned":
            continue
        name = rec.get("name")
        result = rec.get("result")
        if not isinstance(result, dict):
            continue
        if name in ("inspect_artifact", "inspect_structure", "inspect_md_log", "inspect_table", "inspect_fasta") and result.get("path"):
            entry = {"path": str(result["path"]), "sha256": str(result.get("sha256", ""))[:64]}
            if entry not in inspected:
                inspected.append(entry)
        elif name in ("prepare_job", "prepare_recipe") and result.get("plan_id"):
            pid = str(result["plan_id"])
            if pid not in plans:
                plans.append(pid)
        elif name in ("scheduler_status", "read_job_logs", "verify_plan_artifact") and result.get("job_id"):
            jid = str(result["job_id"])
            if jid not in jobs:
                jobs.append(jid)
        elif name == "read_skill" and result.get("id"):
            sid = str(result["id"])
            if sid not in read_skills:
                read_skills.append(sid)

    injected = [str(s["id"]) for s in (selected_skills or []) if isinstance(s, dict) and s.get("id")]
    memory["inspected_files"] = inspected[-8:]
    memory["prepared_plans"] = plans[-8:]
    memory["observed_jobs"] = jobs[-8:]
    memory["read_skills"] = read_skills[-12:]
    if injected:
        memory["last_injected_skills"] = injected[:8]
    hints = task_state.get("active_hints")
    if isinstance(hints, list):
        memory["active_hints"] = [str(h) for h in hints[:10]]
    return memory


_PDB_ID_RE = re.compile(r"\b([0-9][A-Za-z0-9]{3})\b")
_MUTATION_RE = re.compile(r"\b([ACDEFGHIKLMNPQRSTVWY][1-9][0-9]{0,4}[ACDEFGHIKLMNPQRSTVWY])\b")
_MEASUREMENT_RE = re.compile(
    r"(?:^|[\s(,;:])([+-]?\d+(?:\.\d+)?\s*(?:kJ/mol|kcal/mol|ns/day|ns|ps|fs|Å|A|nm|K|mM|µM|uM|nM|pM|%|atoms|residues|steps))\b",
    re.I,
)
_DECISION_RE = re.compile(
    r"\b(?:use|using|switch(?:ed)? to|select(?:ed)?|choose|chose|decided|keep|set|enable|disable|run with)\b",
    re.I,
)


def default_project_brief() -> dict[str, Any]:
    """Return a clean empty rolling Project Brief structure."""
    return {
        "system_and_target": "",
        "decisions_agreed": [],
        "key_measurements": [],
        "active_artifacts": [],
        "open_questions": [],
    }


def _dedup_append(items: list[str], value: str, *, limit: int, max_chars: int = 180) -> None:
    cleaned = " ".join(str(value).split()).strip()[:max_chars]
    if not cleaned:
        return
    if cleaned not in items:
        items.append(cleaned)
    if len(items) > limit:
        del items[:-limit]


def update_project_brief(
    brief: dict | None,
    *,
    user_message: str = "",
    assistant_message: str = "",
    tool_results: list[dict] | None = None,
    active_hints: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically merge structured scientific context into a rolling Project Brief."""
    base = default_project_brief()
    if isinstance(brief, dict):
        if isinstance(brief.get("system_and_target"), str):
            base["system_and_target"] = brief["system_and_target"][:240]
        for key in ("decisions_agreed", "key_measurements", "active_artifacts", "open_questions"):
            if isinstance(brief.get(key), list):
                base[key] = [str(v)[:180] for v in brief[key] if isinstance(v, str) and v.strip()]

    # 1. System / target cues (PDB IDs, mutations, engine families).
    combined_text = f"{user_message}\n{assistant_message}".strip()
    target_bits: list[str] = []
    if base["system_and_target"]:
        target_bits.append(base["system_and_target"])
    pdb_hits = [m.upper() for m in _PDB_ID_RE.findall(user_message) if any(c.isalpha() for c in m)]
    mut_hits = _MUTATION_RE.findall(user_message)
    for token in pdb_hits[:2] + mut_hits[:2]:
        if token not in " ".join(target_bits):
            target_bits.append(token)
    if active_hints:
        fams = [h for h in active_hints if h in _PRIMARY_FAMILIES]
        for fam in fams[:2]:
            if fam.lower() not in " ".join(target_bits).lower():
                target_bits.append(fam)
    if not target_bits and user_message.strip():
        first_line = " ".join(user_message.strip().splitlines()[:1])[:120]
        target_bits.append(first_line)
    base["system_and_target"] = "; ".join(b for b in target_bits if b)[:240]

    # 2. Agreed decisions from concise user constraints / directives.
    if user_message.strip():
        for clause in re.split(r"(?<=[.!?])\s+|\n", user_message.strip()):
            clause_s = clause.strip()
            if 10 <= len(clause_s) <= 160 and _DECISION_RE.search(clause_s) and not clause_s.endswith("?"):
                _dedup_append(base["decisions_agreed"], clause_s, limit=8)

    # 3. Structured facts & measurements from host tool results (authoritative).
    for rec in (tool_results or []):
        if not isinstance(rec, dict) or rec.get("status") != "returned":
            continue
        name = str(rec.get("name") or "")
        result = rec.get("result")
        if not isinstance(result, dict):
            continue
        if result.get("plan_id"):
            job_label = result.get("plan", {}).get("job_name") if isinstance(result.get("plan"), dict) else None
            tag = f"plan:{str(result['plan_id'])[:12]}" + (f" ({job_label})" if job_label else "")
            _dedup_append(base["active_artifacts"], tag, limit=12)
        if result.get("job_id"):
            _dedup_append(base["active_artifacts"], f"job:{result['job_id']}", limit=12)
        if result.get("path"):
            _dedup_append(base["active_artifacts"], f"file:{result['path']}", limit=12)
        if name == "calc" and "value" in result:
            expr = str(result.get("expression", ""))[:60]
            _dedup_append(base["key_measurements"], f"calc({expr}) = {result['value']}", limit=10)
        elif name == "inspect_md_log":
            bits = [f"{k}={result[k]}" for k in ("engine", "lincs_warnings", "nan_count", "ns_per_day") if k in result and result[k] is not None]
            if bits:
                _dedup_append(base["key_measurements"], f"md_log({result.get('path', '')}): " + ", ".join(bits), limit=10)
        elif name == "inspect_structure":
            bits = [f"{k}={result[k]}" for k in ("format", "total_atoms", "water_count") if k in result and result[k] is not None]
            if bits:
                _dedup_append(base["key_measurements"], f"structure({result.get('path', '')}): " + ", ".join(bits), limit=10)
        elif name == "verify_plan_artifact" and result.get("status"):
            _dedup_append(
                base["key_measurements"],
                f"verify(plan:{str(result.get('plan_id', ''))[:12]}): {result['status']}",
                limit=10,
            )

    # 4. Quantitative mentions in user message (e.g. target time/temperature/cutoff).
    for match in _MEASUREMENT_RE.findall(user_message)[:3]:
        _dedup_append(base["key_measurements"], f"user-specified: {match.strip()}", limit=10)

    # 5. Open questions from assistant's trailing clarifying question (if any).
    if assistant_message.strip():
        lines = [ln.strip(" -*\t") for ln in assistant_message.strip().splitlines() if ln.strip()]
        trailing_questions = [ln for ln in lines[-4:] if ln.endswith("?") and 12 <= len(ln) <= 180]
        if trailing_questions:
            for q in trailing_questions[:2]:
                _dedup_append(base["open_questions"], q, limit=6)
        elif user_message.strip() and not user_message.strip().endswith("?") and base["open_questions"]:
            # User replied with an answer; retire the oldest open question.
            base["open_questions"] = base["open_questions"][1:]

    return base


def format_project_brief_markdown(brief: dict | None) -> str:
    """Format a rolling Project Brief as concise Markdown bullets."""
    if not isinstance(brief, dict):
        return ""
    lines: list[str] = []
    target = str(brief.get("system_and_target") or "").strip()
    if target:
        lines.append(f"- **System / Target:** {target}")
    for label, key in (
        ("Decisions", "decisions_agreed"),
        ("Key Measurements", "key_measurements"),
        ("Active Artifacts", "active_artifacts"),
        ("Open Questions", "open_questions"),
    ):
        vals = brief.get(key)
        if isinstance(vals, list) and vals:
            lines.append(f"- **{label}:** " + "; ".join(str(v) for v in vals[:6]))
    return "\n".join(lines)


def compact_history(session: dict, keep_recent: int = 6) -> dict:
    """Distill older conversation turns into task_state.project_brief without losing audit data.

    Preserves plan_ids, last_tool_results, pending_proposals, session_memory, and active_hints.
    """
    if not isinstance(session, dict):
        raise TypeError("session must be a dict")
    keep = max(2, int(keep_recent))
    result = json.loads(json.dumps(session, ensure_ascii=False))
    messages = result.get("messages", [])
    if not isinstance(messages, list) or len(messages) <= keep:
        return result
    evicted = messages[:-keep]
    retained = messages[-keep:]
    task = result.get("task_state")
    if not isinstance(task, dict):
        task = {}
    brief = task.get("project_brief")
    hints = task.get("active_hints") if isinstance(task.get("active_hints"), list) else []

    idx = 0
    while idx < len(evicted):
        msg = evicted[idx] if isinstance(evicted[idx], dict) else {}
        role = msg.get("role")
        content = msg.get("content", "") if isinstance(msg.get("content"), str) else ""
        if role == "user":
            assistant_text = ""
            if idx + 1 < len(evicted) and isinstance(evicted[idx + 1], dict) and evicted[idx + 1].get("role") == "assistant":
                nxt = evicted[idx + 1].get("content", "")
                assistant_text = nxt if isinstance(nxt, str) else ""
                idx += 1
            brief = update_project_brief(
                brief,
                user_message=content,
                assistant_message=assistant_text,
                active_hints=hints,
            )
        elif role == "assistant":
            brief = update_project_brief(brief, assistant_message=content, active_hints=hints)
        idx += 1

    # Always preserve existing plan_ids/jobs/files from session_memory and last_tool_results.
    brief = update_project_brief(
        brief,
        tool_results=task.get("last_tool_results") if isinstance(task.get("last_tool_results"), list) else None,
        active_hints=hints,
    )
    mem = task.get("session_memory")
    if isinstance(mem, dict):
        for pid in mem.get("prepared_plans", []) if isinstance(mem.get("prepared_plans"), list) else []:
            _dedup_append(brief["active_artifacts"], f"plan:{str(pid)[:12]}", limit=12)
        for jid in mem.get("observed_jobs", []) if isinstance(mem.get("observed_jobs"), list) else []:
            _dedup_append(brief["active_artifacts"], f"job:{jid}", limit=12)

    task["project_brief"] = brief
    task["compaction_count"] = int(task.get("compaction_count", 0)) + 1
    task["compacted_messages_count"] = int(task.get("compacted_messages_count", 0)) + len(evicted)
    result["task_state"] = task
    result["messages"] = retained
    return result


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
