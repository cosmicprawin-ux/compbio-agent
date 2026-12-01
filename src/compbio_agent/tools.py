"""Typed, scoped tools the host may supply to the model."""
from __future__ import annotations

from .policy import error_result


def make_tools(policy, catalog, scheduler=None, docs=None):
    def find_skills(query: str, layer: str = "") -> dict:
        """Search the local catalog by keywords and optional skill layer."""
        policy.require("inspect")
        if not isinstance(query, str) or not query.strip() or len(query) > 1200:
            raise ValueError("Skill queries must contain 1–1200 characters")
        if layer not in {"", "scientific", "execution", "palmetto"}:
            raise ValueError("Unknown skill layer")
        return {"status": "matched", "results": [
            {key: row[key] for key in ("id", "name", "description", "layer", "catalog", "path", "sha256") if key in row}
            for row in catalog.search(query, layer or None, limit=5)], "scope": "Catalog discovery"}

    def read_skill(skill_id: str) -> dict:
        """Read the hash-verified procedural guidance for a known skill ID."""
        policy.require("inspect")
        if not catalog.include_palmetto and catalog.entries.get(skill_id, {}).get("layer") == "palmetto":
            raise ValueError("This skill requires the opt-in Palmetto profile")
        item = catalog.load(skill_id)
        body = item["text"]
        return {"status": "read", "id": skill_id, "path": item["path"], "catalog": item["catalog"], "sha256": item["sha256"],
                "text": body[:8000], "truncated": len(body) > 8000,
                "scope": "Procedural guidance; scientific validity is unestablished"}

    def inspect_artifact(path: str) -> dict:
        """Read a bounded synthetic or user-approved plain-text artifact from a configured root."""
        resolved, data, meta = policy.read_file(path)
        root = next(root for root in policy.readable_roots if resolved.is_relative_to(root))
        result = {"path": resolved.relative_to(root).as_posix(), **meta, "scientific_status": "unestablished"}
        if b"\x00" in data or data.startswith(b"%PDF"):
            return {**result, "status": "metadata-only"}
        text = data.decode("utf-8", errors="replace")
        return {**result, "status": "read", "text": text[:15000], "text_truncated": len(text) > 15000}

    def scheduler_status(job_id: str) -> dict:
        """Read scheduler bookkeeping for an explicit numeric job ID."""
        return scheduler.status(job_id)

    def prepare_job(job_name: str = "compbio-science", spec_path: str = "", spec_json: str = "") -> dict:
        """Stage an existing scientific script using spec_json or a readable spec_path; require separate exact-plan approval."""
        import json
        if bool(spec_path) == bool(spec_json):
            raise ValueError("Provide exactly one of spec_path or spec_json")
        if spec_json:
            if not isinstance(spec_json, str) or len(spec_json) > 32000:
                raise ValueError("Inline job specification exceeds 32,000 characters")
            spec = json.loads(spec_json)
        else:
            _, data, meta = policy.read_file(spec_path)
            if meta['truncated']:
                raise ValueError("Job specification exceeds the configured read limit")
            spec = json.loads(data)
        if not isinstance(spec, dict):
            raise ValueError("Scientific job specification must be an object")
        spec.setdefault('job_name', job_name)
        return scheduler.prepare_scientific(spec)

    def verify_plan_artifact(plan_id: str) -> dict:
        """Verify a native plan's process receipt, output identity and declared checks."""
        policy.require("inspect")
        try:
            return scheduler.verify(plan_id)
        except (OSError, ValueError, KeyError, AttributeError) as exc:
            return error_result(exc)

    def read_job_logs(plan_id: str) -> dict:
        """Read bounded output/error log tails for a plan-linked owned submission."""
        return scheduler.logs(plan_id)

    def list_public_docs() -> dict:
        """List the exact public documentation URLs approved by the operator."""
        policy.require("network")
        return {"status": "listed", "urls": sorted(docs.urls)}

    def read_public_doc(url: str) -> dict:
        """Read an exact URL from the operator-approved public documentation allowlist."""
        policy.require("network")
        return docs.read(url)

    tools = [find_skills, read_skill]
    if docs is not None:
        tools.extend((list_public_docs, read_public_doc))
    if policy.readable_roots:
        tools.append(inspect_artifact)
    if scheduler is not None:
        tools.extend([scheduler_status, prepare_job, verify_plan_artifact, read_job_logs])
    return {tool.__name__: tool for tool in tools}
