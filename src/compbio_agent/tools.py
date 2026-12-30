"""Typed, scoped tools the host may supply to the model."""
from __future__ import annotations

from datetime import datetime, timezone
import fnmatch
import json
from pathlib import Path
import re

from . import bio_tools
from .onboarding import query_environments
from .policy import PolicyError, error_result
from .recipes import RecipeRegistry


def _annotate(fn, *, params: dict | None = None, error_hint: str | None = None,
              description: str | None = None, layer: str = "local-tool"):
    meta = {"layer": layer}
    if description:
        meta["description"] = description
    if params:
        meta["params"] = params
    if error_hint:
        meta["error_hint"] = error_hint
    fn._tool_meta = meta
    return fn


def _safe_subdir(subdir: str) -> Path:
    if not isinstance(subdir, str) or "\x00" in subdir or "\\" in subdir or any(ord(c) < 32 for c in subdir):
        raise ValueError("subdir must be a clean relative path without control characters")
    if not subdir:
        return Path(".")
    path = Path(subdir)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("subdir must stay within configured readable_roots")
    return path


def _parse_optional_dict(value, label: str) -> dict | None:
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        if len(value) > 32_000:
            raise ValueError(f"{label} exceeds 32,000 characters")
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{label} is not valid JSON: {exc.msg}") from exc
        if not isinstance(parsed, dict):
            raise ValueError(f"{label} must be a JSON object")
        return parsed
    raise ValueError(f"{label} must be a JSON object")


def make_tools(policy, catalog, scheduler=None, docs=None, *,
               recipes_dir=None, bio_api_enabled: bool = False,
               allow_job_prep: bool = True, env_inventory: dict | None = None,
               doc_index=None):
    def find_skills(query: str, layer: str = "") -> dict:
        """Search the local skill catalog by keywords and optional skill layer."""
        policy.require("inspect")
        if not isinstance(query, str) or not query.strip() or len(query) > 1200:
            raise ValueError("Skill queries must contain 1–1200 characters")
        if layer not in {"", "scientific", "execution", "palmetto"}:
            raise ValueError("Unknown skill layer; use '', 'scientific', 'execution', or 'palmetto'")
        return {"status": "matched", "results": [
            {key: row[key] for key in ("id", "name", "description", "layer", "catalog", "path", "sha256", "retrieval_score") if key in row}
            for row in catalog.search(query, layer or None, limit=5)], "scope": "Catalog discovery"}

    _annotate(
        find_skills,
        layer="workflow",
        params={
            "query": {"description": "Keywords, method name, tool name, or scientific question (1-1200 chars)."},
            "layer": {
                "description": "Optional catalog layer filter; leave empty to search all enabled layers.",
                "enum": ["", "scientific", "execution", "palmetto"],
            },
        },
        error_hint="Pass non-empty query (1-1200 chars) and layer in ['', 'scientific', 'execution', 'palmetto'].",
    )

    def read_skill(skill_id: str) -> dict:
        """Read the hash-verified procedural guidance for a known skill ID."""
        policy.require("inspect")
        if not isinstance(skill_id, str) or not skill_id.strip():
            raise ValueError("skill_id must be a non-empty stable catalog ID")
        if not catalog.include_palmetto and catalog.entries.get(skill_id, {}).get("layer") == "palmetto":
            raise ValueError("This skill requires the opt-in Palmetto profile")
        item = catalog.load(skill_id)
        body = item["text"]
        return {"status": "read", "id": skill_id, "path": item["path"], "catalog": item["catalog"], "sha256": item["sha256"],
                "text": body[:8000], "truncated": len(body) > 8000,
                "scope": "Procedural guidance; scientific validity is unestablished"}

    _annotate(
        read_skill,
        layer="workflow",
        params={"skill_id": {"description": "Exact stable skill ID returned by find_skills or listed in selected_skill_excerpts."}},
        error_hint="Call find_skills first to obtain an exact valid skill_id.",
    )

    def find_workflows(query: str, limit: int = 5) -> dict:
        """Search curated multi-skill workflow routes linking scientific, execution, and site skills."""
        policy.require("inspect")
        if not isinstance(query, str) or not query.strip() or len(query) > 1200:
            raise ValueError("Workflow queries must contain 1–1200 characters")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 12:
            raise ValueError("limit must be an integer between 1 and 12")
        finder = getattr(catalog, "find_workflows", None)
        if not callable(finder):
            return {"status": "unavailable", "workflows": [], "scope": "Workflow navigation unavailable on this catalog"}
        rows = finder(query, limit=limit)
        return {"status": "matched", "workflows": rows, "scope": "Curated workflow navigation; not execution authority"}

    _annotate(
        find_workflows,
        layer="workflow",
        params={
            "query": {"description": "Task or pipeline description (e.g. 'GROMACS checkpoint continuation', 'docking')."},
            "limit": {"description": "Maximum workflow routes to return (1-12, default 5)."},
        },
        error_hint="Provide non-empty query (1-1200 chars) and integer limit between 1 and 12.",
    )

    def calc(expression: str, variables: dict = None) -> dict:
        """Evaluate a deterministic scientific calculation or unit conversion in a strict AST sandbox."""
        policy.require("inspect")
        parsed_vars = _parse_optional_dict(variables, "variables")
        return bio_tools.calc(expression, parsed_vars)

    _annotate(
        calc,
        layer="local-tool",
        params={
            "expression": {
                "description": (
                    "Safe math expression using arithmetic, comparisons, lists, constants (pi, e, R_KJ, R_KCAL, T_STD), "
                    "and functions: sqrt, exp, log, ln, log10, ceil, floor, abs, round, min, max, sum, mean, std, median, "
                    "percentile, kj_to_kcal, kcal_to_kj, nm_to_angstrom, angstrom_to_nm, kbt_kj, kbt_kcal, "
                    "boltzmann_ratio, conformal_quantile_index, pearson_r, rmse."
                )
            },
            "variables": {"description": "Optional JSON object mapping variable names to finite numbers, booleans, or numeric lists."},
        },
        error_hint="Use pure arithmetic and whitelisted math/biophysics functions only; no attributes, lambdas, or imports.",
    )

    def list_readable_files(subdir: str = "", pattern: str = "*", limit: int = 50) -> dict:
        """List regular files within configured readable_roots without reading file contents."""
        policy.require("inspect")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        if not isinstance(pattern, str) or not pattern or len(pattern) > 200 or "\x00" in pattern:
            raise ValueError("pattern must be a non-empty glob string up to 200 characters")
        rel_sub = _safe_subdir(subdir)
        entries = []
        scanned = 0
        truncated = False
        max_scan = 2000
        max_depth = 4
        for root_idx, root in enumerate(policy._allowed_read_roots()):
            base = (root / rel_sub).resolve() if rel_sub != Path(".") else root
            if not base.is_relative_to(root) or not base.is_dir():
                continue
            stack = [(base, 0)]
            while stack:
                directory, depth = stack.pop()
                try:
                    children = sorted(directory.iterdir(), key=lambda p: p.name)
                except OSError:
                    continue
                for child in children:
                    scanned += 1
                    if scanned > max_scan:
                        truncated = True
                        break
                    if child.is_symlink():
                        continue
                    try:
                        resolved = child.resolve()
                    except OSError:
                        continue
                    if not resolved.is_relative_to(root):
                        continue
                    if child.is_dir():
                        if depth < max_depth:
                            stack.append((child, depth + 1))
                        continue
                    if not child.is_file():
                        continue
                    rel_posix = resolved.relative_to(root).as_posix()
                    if fnmatch.fnmatch(child.name, pattern) or fnmatch.fnmatch(rel_posix, pattern):
                        try:
                            size = child.stat().st_size
                        except OSError:
                            continue
                        entries.append({"path": rel_posix, "bytes": size, "root_index": root_idx})
                        if len(entries) >= limit:
                            truncated = True
                            break
                if truncated:
                    break
            if truncated:
                break
        return {
            "status": "listed",
            "files": entries,
            "count": len(entries),
            "truncated": truncated,
            "workspace_root": str(policy.workspace_root),
            "scope": "Read-only directory listing within configured readable_roots and the session workspace",
        }

    _annotate(
        list_readable_files,
        layer="local-tool",
        params={
            "subdir": {"description": "Optional relative subdirectory under readable_roots (no '..' or absolute paths)."},
            "pattern": {"description": "Optional glob pattern matching file name or relative path (default '*')."},
            "limit": {"description": "Maximum files to return (1-100, default 50)."},
        },
        error_hint="Provide relative subdir (optional), glob pattern (e.g. '*.log', '*.json'), and integer limit 1-100.",
    )

    def inspect_artifact(path: str) -> dict:
        """Read a bounded synthetic or user-approved plain-text artifact from a configured root or session workspace."""
        resolved, data, meta = policy.read_file(path)
        root = next(root for root in policy._allowed_read_roots() if resolved.is_relative_to(root))
        result = {"path": resolved.relative_to(root).as_posix(), **meta, "scientific_status": "unestablished"}
        if b"\x00" in data or data.startswith(b"%PDF"):
            return {**result, "status": "metadata-only"}
        text = data.decode("utf-8", errors="replace")
        return {**result, "status": "read", "text": text[:15000], "text_truncated": len(text) > 15000}

    _annotate(
        inspect_artifact,
        layer="local-tool",
        params={"path": {"description": "Relative or absolute path to a regular file inside configured readable_roots or the session workspace."}},
        error_hint="Use list_readable_files to discover valid file paths inside readable_roots or the session workspace.",
    )

    def create_workspace_folder(relative_path: str) -> dict:
        """Create a folder (including nested subfolders) inside the session's isolated workspace directory."""
        _, meta = policy.create_workspace_folder(relative_path)
        return {
            "status": "created" if meta["created"] else "exists",
            **meta,
            "scope": "Session workspace folder; isolated inside the current session run directory",
        }

    _annotate(
        create_workspace_folder,
        layer="local-tool",
        params={"relative_path": {"description": "Relative folder path inside the session workspace (e.g. 'dhfr-1u72/scripts'). No '..' or leading '/'."}},
        error_hint="Provide a clean relative folder path without '..' or leading '/'.",
    )

    def write_workspace_file(relative_path: str, content: str, overwrite: bool = True) -> dict:
        """Write a UTF-8 text file (Python/shell/R script, MDP/config, notes) into the session's isolated workspace, creating parent folders automatically."""
        if not isinstance(overwrite, bool):
            raise ValueError("overwrite must be a boolean")
        _, meta = policy.write_workspace_file(relative_path, content, overwrite=overwrite)
        return {
            "status": "written",
            **meta,
            "scope": "Session workspace file; scripts never execute until staged in a sealed plan and approved by the host",
        }

    _annotate(
        write_workspace_file,
        layer="local-tool",
        params={
            "relative_path": {"description": "Relative file path inside the session workspace (e.g. 'scripts/prep_and_min.py' or 'mdp/minim.mdp'). Parent folders are created automatically."},
            "content": {"description": "Full UTF-8 text content of the file (up to 256 KiB)."},
            "overwrite": {"description": "Replace existing file if true (default true)."},
        },
        error_hint="Provide relative_path (no '..' or leading '/'), UTF-8 text content (<= 256 KiB), and optional boolean overwrite.",
    )

    def inspect_structure(path: str) -> dict:
        """Inspect a PDB or mmCIF structure file inside readable_roots into a compact QC summary."""
        return bio_tools.inspect_structure(policy, path)

    _annotate(
        inspect_structure,
        layer="local-tool",
        params={"path": {"description": "Path to a .pdb, .ent, .cif, or .mmcif file inside configured readable_roots."}},
        error_hint="Use list_readable_files to locate a valid .pdb or .cif/.mmcif file inside readable_roots.",
    )

    def inspect_md_log(path: str) -> dict:
        """Inspect a GROMACS .log, Amber .out/.mdout, or OpenMM log/CSV for steps, GPU offload, warnings, and energies."""
        return bio_tools.inspect_md_log(policy, path)

    _annotate(
        inspect_md_log,
        layer="local-tool",
        params={"path": {"description": "Path to a GROMACS .log, Amber .out/.mdout, or OpenMM state log/CSV inside readable_roots."}},
        error_hint="Use list_readable_files to locate a plain-text MD log inside readable_roots.",
    )

    def inspect_table(path: str, max_rows: int = 5) -> dict:
        """Inspect a CSV, TSV, or PSV table inside readable_roots (columns, row count, NaN/Inf counts, numeric summaries, head)."""
        return bio_tools.inspect_table(policy, path, max_rows=max_rows)

    _annotate(
        inspect_table,
        layer="local-tool",
        params={
            "path": {"description": "Path to a .csv, .tsv, or .psv file inside configured readable_roots."},
            "max_rows": {"description": "Number of sample head rows to return (1-20, default 5)."},
        },
        error_hint="Supply a tabular text file inside readable_roots and integer max_rows in 1..20.",
    )

    def inspect_fasta(path: str) -> dict:
        """Inspect a FASTA or MSA (.fasta/.fa/.faa/.a3m) file inside readable_roots."""
        return bio_tools.inspect_fasta(policy, path)

    _annotate(
        inspect_fasta,
        layer="local-tool",
        params={"path": {"description": "Path to a .fasta, .fa, .faa, .fna, or .a3m file inside configured readable_roots."}},
        error_hint="Use list_readable_files to locate a plain-text FASTA/MSA file inside readable_roots.",
    )

    def check_cluster_resources(partition: str = "", gpu_type: str = "") -> dict:
        """Check read-only Slurm partition/GPU availability, account access, and pending queue depth."""
        return bio_tools.check_cluster_resources(
            scheduler,
            partition=partition or None,
            gpu_type=gpu_type or None,
        )

    _annotate(
        check_cluster_resources,
        layer="local-tool",
        params={
            "partition": {"description": "Optional Slurm partition name (defaults to configured site partition)."},
            "gpu_type": {"description": "Optional GPU type filter (e.g. 'a100', 'h100', 'h200')."},
        },
        error_hint="Pass valid alphanumeric/underscore/hyphen Slurm partition and optional gpu_type tokens.",
    )

    def scheduler_status(job_id: str) -> dict:
        """Read scheduler bookkeeping for an explicit numeric job ID."""
        return scheduler.status(job_id)

    _annotate(
        scheduler_status,
        layer="execution",
        params={"job_id": {"description": "Explicit numeric Slurm job or array task ID (e.g. '12345' or '12345_0')."}},
        error_hint="job_id must match numeric Slurm format like '12345' or '12345_0'.",
    )

    def list_plans(limit: int = 20) -> dict:
        """List sealed plans in the current session, newest first, with submission status."""
        policy.require("inspect")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise ValueError("limit must be an integer between 1 and 50")
        plans_dir = policy.run_root / "plans"
        receipts_dir = policy.run_root / "submissions"
        if not plans_dir.is_dir():
            return {"status": "listed", "plans": [], "count": 0, "scope": "Session plan inventory"}
        candidates = []
        for plan_file in plans_dir.glob("*.json"):
            if plan_file.is_symlink() or not plan_file.is_file():
                continue
            try:
                mtime = plan_file.stat().st_mtime
            except OSError:
                continue
            candidates.append((mtime, plan_file))
        candidates.sort(key=lambda row: (-row[0], row[1].stem))
        rows = []
        for mtime, plan_file in candidates:
            plan_id = plan_file.stem
            try:
                payload = scheduler._plan(plan_id)
            except (OSError, ValueError, KeyError, AttributeError):
                continue
            receipt_path = receipts_dir / f"{plan_id}.json"
            submission_status = "not-submitted"
            job_id = None
            if receipt_path.is_file() and not receipt_path.is_symlink():
                try:
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                    submission_status = str(receipt.get("status", "unknown"))
                    job_id = receipt.get("job_id")
                except (OSError, ValueError):
                    submission_status = "unreadable-receipt"
            rows.append({
                "plan_id": plan_id,
                "job_name": payload.get("job_name"),
                "task_kind": payload.get("task_kind"),
                "scheduler": payload.get("scheduler"),
                "submission_status": submission_status,
                "job_id": job_id,
                "after_plan_id": payload.get("after_plan_id"),
                "mtime_utc": datetime.fromtimestamp(mtime, timezone.utc).isoformat(),
            })
            if len(rows) >= limit:
                break
        return {"status": "listed", "plans": rows, "count": len(rows), "scope": "Session plan inventory"}

    _annotate(
        list_plans,
        layer="execution",
        params={"limit": {"description": "Maximum sealed plans to return (1-50, default 20), ordered newest first."}},
        error_hint="Provide integer limit between 1 and 50.",
    )

    def inspect_plan(plan_id: str) -> dict:
        """Inspect a verified content-addressed plan and its submission receipt if any."""
        policy.require("inspect")
        if not isinstance(plan_id, str) or not re.fullmatch(r"[a-f0-9]{64}", plan_id):
            raise ValueError("plan_id must be a 64-character lowercase SHA-256 hex digest")
        payload = scheduler._plan(plan_id)
        receipt_path = policy.run_root / "submissions" / f"{plan_id}.json"
        submission = None
        if receipt_path.is_file() and not receipt_path.is_symlink():
            try:
                receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                submission = {k: receipt[k] for k in ("status", "job_id", "created_utc", "scheduler") if k in receipt}
            except (OSError, ValueError):
                submission = {"status": "unreadable-receipt"}
        return {
            "status": "inspected",
            "plan_id": plan_id,
            "plan": payload,
            "submission": submission or {"status": "not-submitted"},
            "scope": "Read-only sealed plan inspection; approval requires the separate CLI command",
        }

    _annotate(
        inspect_plan,
        layer="execution",
        params={"plan_id": {"description": "Full 64-character lowercase SHA-256 hex plan ID from list_plans or prepare_job."}},
        error_hint="Call list_plans to obtain an exact 64-character hex plan_id.",
    )

    def prepare_job(job_name: str = "compbio-science", spec_path: str = "", spec_json: str = "") -> dict:
        """Stage an existing scientific script using spec_json or a readable spec_path; requires separate exact-plan approval."""
        if bool(spec_path) == bool(spec_json):
            raise ValueError("Provide exactly one of spec_path or spec_json")
        if spec_json:
            if not isinstance(spec_json, str) or len(spec_json) > 32000:
                raise ValueError("Inline job specification exceeds 32,000 characters")
            try:
                spec = json.loads(spec_json)
            except json.JSONDecodeError as exc:
                raise ValueError(f"spec_json is not valid JSON: {exc.msg}") from exc
        else:
            _, data, meta = policy.read_file(spec_path)
            if meta["truncated"]:
                raise ValueError("Job specification exceeds the configured read limit")
            try:
                spec = json.loads(data)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Specification file is not valid JSON: {exc.msg}") from exc
        if not isinstance(spec, dict):
            raise ValueError("Scientific job specification must be a JSON object")
        spec.setdefault("job_name", job_name)
        return scheduler.prepare_scientific(spec)

    _annotate(
        prepare_job,
        layer="execution",
        description=(
            "Stage a reviewed scientific script into a sealed Slurm plan requiring separate operator approval. "
            "Check list_recipes / prepare_recipe first when a verified site recipe matches the task. "
            "For custom scripts, either write the script with write_workspace_file and reference it via 'script', "
            "or pass the script text directly via 'script_content' (mutually exclusive with 'script'). "
            "If 'interpreter' is omitted, the configured environment Python is used automatically. "
            "Exact schema-1 spec_json template (use exact key names — 'schema':1, NOT schema_version/runtime): "
            '{"schema":1,"job_name":"run1","script":"scripts/run.py","interpreter":"/abs/path/to/python",'
            '"inputs":{"in.pdb":"<readable_file>"},"resources":{"cpus":2,"memory_gb":4,"minutes":15,"gpus":0},'
            '"outputs":[{"path":"result.json","format":"json","checks":[{"field":"ok","op":"eq","value":true}]}]} '
            "Optional keys: script_content, script_name, interpreter, arguments, inputs, inputs_from_plan, after_plan_id, "
            "gpu_type, constraint, prepared_inputs (true if gpus>0), clean_env, dependency_afterok, array_spec, qos, signal, requeue, log_checks."
        ),
        params={
            "job_name": {"description": "Short alphanumeric/hyphen/underscore job name (1-48 chars, default 'compbio-science')."},
            "spec_path": {"description": "Path inside readable_roots or session workspace to a schema-1 JSON job spec file (mutually exclusive with spec_json)."},
            "spec_json": {
                "description": (
                    "Inline JSON object string matching the exact schema-1 template in description (mutually exclusive with spec_path). "
                    "Required keys: schema (1), either script (readable/workspace path) OR script_content (inline script text), "
                    "and outputs ([{path, format?, min_bytes?, checks?}]). Optional keys: script_name, interpreter (defaults to configured Python), "
                    "job_name, arguments, inputs, inputs_from_plan (dict mapping filename -> {plan_id, artifact} ONLY for already-completed plans; never boolean), "
                    "after_plan_id (64-hex prerequisite plan ID for not-yet-run chained jobs; auto-wires --dependency=afterok and COMPBIO_PREV_WORK_DIR on /approve), "
                    "resources ({cpus, memory_gb, minutes, gpus, gpu_type, constraint}), "
                    "prepared_inputs (must be true if gpus>0), clean_env, dependency_afterok, array_spec, qos, signal, requeue, log_checks."
                )
            },
        },
        error_hint=(
            "Provide exactly one of spec_path or spec_json. Exact required keys: schema(1), either script OR script_content, "
            "outputs([{path,format,min_bytes,checks}]). Optional keys: script_name, interpreter (abs path, defaults to site Python), "
            "job_name, arguments, inputs, inputs_from_plan, after_plan_id, resources(cpus,memory_gb,minutes,gpus,gpu_type,constraint), "
            "prepared_inputs, clean_env, dependency_afterok, array_spec, qos, signal, requeue, log_checks."
        ),
    )

    def verify_plan_artifact(plan_id: str) -> dict:
        """Verify a native plan's process receipt, output identity and declared checks."""
        policy.require("inspect")
        try:
            return scheduler.verify(plan_id)
        except (OSError, ValueError, KeyError, AttributeError, PolicyError) as exc:
            return error_result(exc)

    _annotate(
        verify_plan_artifact,
        layer="execution",
        params={"plan_id": {"description": "Full 64-character lowercase SHA-256 hex plan ID to verify."}},
        error_hint="Provide an exact 64-character hex plan_id from list_plans or prepare_job.",
    )

    def read_job_logs(plan_id: str) -> dict:
        """Read bounded output/error log tails for a plan-linked owned submission."""
        return scheduler.logs(plan_id)

    _annotate(
        read_job_logs,
        layer="execution",
        params={"plan_id": {"description": "Full 64-character lowercase SHA-256 hex plan ID with a confirmed job receipt."}},
        error_hint="Provide an exact 64-character hex plan_id that has already been submitted.",
    )

    def list_public_docs() -> dict:
        """List the exact public documentation URLs approved by the operator."""
        policy.require("network")
        return {"status": "listed", "urls": sorted(docs.urls)}

    _annotate(list_public_docs, layer="public-api", params={})

    def read_public_doc(url: str) -> dict:
        """Read an exact URL from the operator-approved public documentation allowlist."""
        policy.require("network")
        return docs.read(url)

    _annotate(
        read_public_doc,
        layer="public-api",
        params={"url": {"description": "Exact HTTPS URL returned by list_public_docs."}},
        error_hint="Call list_public_docs first; only exact allowlisted HTTPS URLs are permitted.",
    )

    def fetch_bio_record(source: str, identifier: str) -> dict:
        """Fetch read-only metadata from an approved public biomedical or literature API."""
        return bio_tools.fetch_bio_record(policy, source, identifier, enabled=bio_api_enabled)

    _annotate(
        fetch_bio_record,
        layer="public-api",
        params={
            "source": {
                "description": "Approved public bio-API source name.",
                "enum": list(bio_tools.BIO_API_SOURCES),
            },
            "identifier": {"description": "Clean record identifier (e.g. PDB '1UBI', UniProt 'P0CG48', AlphaFold Kinome 'O00267:T775' or 'kinase:P50750', PubChem CID '2244', DOI '10.1021/ct100578z')."},
        },
        error_hint=f"source must be one of {list(bio_tools.BIO_API_SOURCES)} and identifier must match its clean ID format.",
    )

    def download_bio_file(source: str, identifier: str, relative_path: str = "", overwrite: bool = True) -> dict:
        """Download a public PDB/mmCIF structure, FASTA sequence, or PubChem SDF directly into the session workspace."""
        if not isinstance(overwrite, bool):
            raise ValueError("overwrite must be a boolean")
        return bio_tools.download_bio_file(
            policy,
            source,
            identifier,
            relative_path,
            overwrite=overwrite,
            enabled=bio_api_enabled,
        )

    _annotate(
        download_bio_file,
        layer="public-api",
        params={
            "source": {
                "description": "Approved public bio file source.",
                "enum": list(bio_tools.BIO_FILE_SOURCES),
            },
            "identifier": {"description": "Clean record identifier (e.g. PDB '1U72', UniProt 'P00374', PubChem CID '126941')."},
            "relative_path": {"description": "Optional relative destination inside the session workspace (e.g. 'inputs/1u72.pdb'); defaults to '<id>.<ext>'."},
            "overwrite": {"description": "Replace existing workspace file if true (default true)."},
        },
        error_hint=f"source must be one of {list(bio_tools.BIO_FILE_SOURCES)} and identifier must match its clean ID format.",
    )

    registry = RecipeRegistry(recipes_dir) if recipes_dir is not None else RecipeRegistry(None)

    def list_recipes(domain: str = "") -> dict:
        """List site-configured typed scientific workflow recipes available for prepare_recipe."""
        policy.require("inspect")
        rows = registry.list_recipes(domain or None)
        return {
            "status": "listed",
            "recipes": rows,
            "count": len(rows),
            "layer": "workflow",
            "scope": "Site-configured typed workflow recipes; preparing a recipe still requires separate operator approval",
        }

    _annotate(
        list_recipes,
        layer="workflow",
        params={"domain": {"description": "Optional scientific domain filter (leave empty to list all recipes)."}},
        error_hint="Provide an optional domain string or leave empty.",
    )

    def prepare_recipe(recipe_id: str, params: dict = None) -> dict:
        """Prepare a sealed scientific job plan from a site-configured typed workflow recipe; requires separate operator approval."""
        parsed_params = _parse_optional_dict(params, "params")
        return registry.prepare_recipe(scheduler, recipe_id, parsed_params)

    _annotate(
        prepare_recipe,
        layer="execution",
        params={
            "recipe_id": {"description": "Exact recipe ID returned by list_recipes."},
            "params": {"description": "JSON object supplying the recipe's required parameters and optional resource overrides."},
        },
        error_hint="Call list_recipes first to inspect recipe_id, required_params, and gpu_tiers.",
    )

    def list_environments(domain: str = "", tool: str = "", limit: int = 15) -> dict:
        """Inspect discovered read-only local/HPC environments, tools, and cache paths from environments_file."""
        policy.require("inspect")
        return query_environments(env_inventory, domain=domain, tool=tool, limit=limit)

    _annotate(
        list_environments,
        layer="local-tool",
        params={
            "domain": {"description": "Optional domain filter (e.g. 'md', 'docking', 'structure', 'transcriptomics', 'ml')."},
            "tool": {"description": "Optional binary or package filter (e.g. 'openmm', 'gmx', 'vina', 'scanpy', 'deseq2')."},
            "limit": {"description": "Maximum environments to return (1-30, default 15)."},
        },
        error_hint="Provide optional short domain/tool filters and integer limit between 1 and 30.",
    )

    def search_workspace_docs(query: str, limit: int = 5) -> dict:
        """Search indexed plain-text workspace and readable_roots documents using hybrid BM25 + local embeddings."""
        return doc_index.search(query, limit=limit)

    _annotate(
        search_workspace_docs,
        layer="local-tool",
        params={
            "query": {"description": "Natural-language or keyword query over indexed local workspace notes, scripts, logs, and docs (1-1200 chars)."},
            "limit": {"description": "Maximum passages to return (1-12, default 5)."},
        },
        error_hint="Provide non-empty query (1-1200 chars) and integer limit between 1 and 12.",
    )

    tools = [find_skills, read_skill, calc]
    if catalog is not None:
        tools.append(find_workflows)
    if env_inventory is not None:
        tools.append(list_environments)
    if doc_index is not None:
        tools.append(search_workspace_docs)
    if docs is not None:
        tools.extend((list_public_docs, read_public_doc))
    if bio_api_enabled:
        tools.append(fetch_bio_record)
        if "write_workspace" in policy.allowed_actions:
            tools.append(download_bio_file)
    if policy.readable_roots or "write_workspace" in policy.allowed_actions:
        tools.extend((list_readable_files, inspect_artifact, inspect_structure, inspect_md_log, inspect_table, inspect_fasta))
    if "write_workspace" in policy.allowed_actions:
        tools.extend((create_workspace_folder, write_workspace_file))
    if scheduler is not None:
        sched_tools = [check_cluster_resources, list_plans, inspect_plan, scheduler_status, verify_plan_artifact, read_job_logs]
        if allow_job_prep:
            sched_tools.insert(4, prepare_job)
        tools.extend(sched_tools)
    if recipes_dir is not None:
        tools.append(list_recipes)
        if scheduler is not None and allow_job_prep:
            tools.append(prepare_recipe)
    return {tool.__name__: tool for tool in tools}


build_tools = make_tools
