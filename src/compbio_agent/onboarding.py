"""Host onboarding helpers: init, doctor, read-only discover-envs, and environment inventory."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys
from typing import Any
import urllib.parse
import urllib.request

from .backends import LocalModel, _NoRedirect

FORBIDDEN_SECRET_KEY_TOKENS: tuple[str, ...] = (
    "license_key",
    "api_key",
    "token",
    "secret",
    "password",
    "key_modeller",
)

ALLOWLISTED_CACHE_ENV_VARS: tuple[str, ...] = (
    "HF_HOME",
    "HUGGINGFACE_HUB_CACHE",
    "TORCH_HOME",
    "XDG_CACHE_HOME",
    "COLABFOLD_DB",
    "ALPHAFOLD_DATA_DIR",
    "OPENMM_PLUGIN_DIR",
    "CONDA_PKGS_DIRS",
    "PIP_CACHE_DIR",
    "UV_CACHE_DIR",
    "APPTAINER_CACHEDIR",
    "SINGULARITY_CACHEDIR",
)

# Curated read-only inventory of scientific & operational CLI binaries and packages.
_CURATED_BINARIES: dict[str, tuple[str, ...]] = {
    "gmx": ("md",),
    "gmx_mpi": ("md",),
    "tleap": ("md",),
    "cpptraj": ("md",),
    "sander": ("md",),
    "pmemd": ("md",),
    "pmemd.cuda": ("md",),
    "MMPBSA.py": ("md",),
    "namd2": ("md",),
    "namd3": ("md",),
    "plumed": ("md",),
    "pdbfixer": ("md", "structure"),
    "vina": ("docking",),
    "smina": ("docking",),
    "gnina": ("docking",),
    "obabel": ("docking",),
    "mk_prepare_ligand.py": ("docking",),
    "mk_prepare_receptor.py": ("docking",),
    "Rscript": ("transcriptomics",),
    "salmon": ("transcriptomics",),
    "fastp": ("transcriptomics",),
    "multiqc": ("transcriptomics",),
    "samtools": ("transcriptomics",),
    "bcftools": ("transcriptomics",),
    "bedtools": ("transcriptomics",),
    "mmseqs": ("structure",),
    "foldseek": ("structure",),
    "hmmsearch": ("structure",),
    "colabfold_batch": ("structure",),
    "boltz": ("structure",),
    "pymol": ("structure",),
    "chimerax": ("structure",),
    "vmd": ("structure",),
    "llama-server": ("serving",),
    "ollama": ("serving",),
    "apptainer": ("packaging",),
    "singularity": ("packaging",),
    "docker": ("packaging",),
    "micromamba": ("packaging",),
    "mamba": ("packaging",),
    "conda": ("packaging",),
    "uv": ("packaging",),
    "spack": ("packaging",),
    "sbatch": ("hpc",),
    "squeue": ("hpc",),
}

_CURATED_PACKAGES: dict[str, tuple[str, ...]] = {
    "openmm": ("md",),
    "pdbfixer": ("md", "structure"),
    "mdtraj": ("md",),
    "mdanalysis": ("md",),
    "pymbar": ("md",),
    "ambertools": ("md",),
    "parmed": ("md",),
    "rdkit": ("docking",),
    "meeko": ("docking",),
    "vina": ("docking",),
    "openbabel": ("docking",),
    "propka": ("docking", "structure"),
    "posebusters": ("docking",),
    "biopython": ("structure",),
    "biotite": ("structure",),
    "gemmi": ("structure",),
    "torch": ("ml",),
    "jax": ("ml",),
    "transformers": ("ml",),
    "fair-esm": ("structure", "ml"),
    "esm": ("structure", "ml"),
    "boltz": ("structure", "ml"),
    "chai-lab": ("structure", "ml"),
    "scanpy": ("transcriptomics",),
    "anndata": ("transcriptomics",),
    "leidenalg": ("transcriptomics",),
    "celltypist": ("transcriptomics",),
    "bioconductor-deseq2": ("transcriptomics",),
    "bioconductor-edger": ("transcriptomics",),
    "bioconductor-tximport": ("transcriptomics",),
    "bioconductor-milor": ("transcriptomics",),
    "r-soupx": ("transcriptomics",),
    "r-base": ("transcriptomics",),
    "langgraph": ("agent",),
    "compbio-agent": ("agent",),
}

_CURATED_MODULE_PREFIXES: tuple[str, ...] = (
    "gromacs",
    "amber",
    "namd",
    "openmm",
    "plumed",
    "cuda",
    "apptainer",
    "singularity",
    "vmd",
    "rosetta",
    "r",
    "python",
    "anaconda",
    "miniforge",
    "micromamba",
    "openmpi",
    "gcc",
    "cmake",
)

_MAX_ENV_FILE_BYTES = 512_000
_MAX_DISCOVERED_ENVS = 40


def is_forbidden_secret_key(key: str) -> bool:
    """Return True if a key name matches a credential or license-key field pattern."""
    normalized = str(key).strip().lower().replace("-", "_")
    if normalized in FORBIDDEN_SECRET_KEY_TOKENS:
        return True
    if any(
        compound in normalized
        for compound in ("license_key", "licensekey", "api_key", "apikey", "key_modeller", "modeller_key")
    ):
        return True
    parts = set(normalized.split("_"))
    return bool(parts & {"token", "secret", "password", "passwd"})


def validate_no_secret_keys(value: Any, *, path: str = "") -> None:
    """Recursively reject credential or license-key field names in structured data."""
    if isinstance(value, dict):
        for k, v in value.items():
            key_str = str(k)
            loc = f"{path}.{key_str}" if path else key_str
            if is_forbidden_secret_key(key_str):
                raise ValueError(
                    f"Forbidden credential or license-key field '{loc}' is not permitted in environments metadata"
                )
            validate_no_secret_keys(v, path=loc)
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            validate_no_secret_keys(item, path=f"{path}[{idx}]")


def validate_environments_payload(data: Any) -> dict:
    """Validate and normalize a schema-1 environments.json payload."""
    if not isinstance(data, dict):
        raise ValueError("environments_file must contain a JSON object")
    validate_no_secret_keys(data)
    schema = data.get("schema_version", data.get("schema"))
    if isinstance(schema, bool) or schema != 1:
        raise ValueError("environments_file requires schema_version 1")
    envs_raw = data.get("environments")
    if not isinstance(envs_raw, list) or len(envs_raw) > 200:
        raise ValueError("environments_file 'environments' must be a list of up to 200 entries")
    normalized_envs: list[dict[str, Any]] = []
    for idx, row in enumerate(envs_raw):
        if not isinstance(row, dict):
            raise ValueError(f"environments[{idx}] must be an object")
        name = str(row.get("name") or "").strip()
        kind = str(row.get("kind") or "").strip()
        if not name or not kind:
            raise ValueError(f"environments[{idx}] requires non-empty 'name' and 'kind'")
        tools_list = [str(t).strip() for t in (row.get("tools") or []) if isinstance(t, str) and t.strip()]
        domains_list = [str(d).strip().lower() for d in (row.get("domains") or []) if isinstance(d, str) and d.strip()]
        entry: dict[str, Any] = {
            "name": name[:120],
            "kind": kind[:40],
            "domains": sorted(set(domains_list))[:12],
            "tools": sorted(set(tools_list))[:40],
            "gpu_status": str(row.get("gpu_status") or "untested-on-compute-node")[:64],
        }
        if isinstance(row.get("path"), str) and row["path"].strip():
            entry["path"] = row["path"].strip()[:400]
        if isinstance(row.get("python"), str) and row["python"].strip():
            entry["python"] = row["python"].strip()[:400]
        normalized_envs.append(entry)

    caches_raw = data.get("caches", {})
    if not isinstance(caches_raw, dict):
        raise ValueError("environments_file 'caches' must be a JSON object")
    caches: dict[str, str] = {}
    for k, v in list(caches_raw.items())[:24]:
        k_str = str(k).strip()
        if is_forbidden_secret_key(k_str):
            raise ValueError(f"Forbidden cache key '{k_str}' in environments_file")
        if isinstance(v, str) and v.strip():
            caches[k_str[:64]] = v.strip()[:400]

    modules_raw = data.get("modules", [])
    if not isinstance(modules_raw, list):
        raise ValueError("environments_file 'modules' must be a list")
    modules = [str(m).strip()[:80] for m in modules_raw if isinstance(m, str) and m.strip()][:40]

    return {
        "schema_version": 1,
        "generated_utc": str(data.get("generated_utc") or ""),
        "platform": str(data.get("platform") or ""),
        "gpu_status": str(data.get("gpu_status") or "untested-on-compute-node")[:64],
        "environments": normalized_envs,
        "caches": caches,
        "modules": modules,
    }


def load_environments_file(path: Path) -> dict:
    """Safely load and validate a read-only environments.json inventory."""
    if path.is_symlink():
        raise ValueError(f"environments_file must not be a symlink: {path}")
    resolved = path.resolve(strict=True)
    if not resolved.is_file():
        raise ValueError(f"environments_file is not a regular file: {path}")
    if resolved.stat().st_size > _MAX_ENV_FILE_BYTES:
        raise ValueError(f"environments_file exceeds {_MAX_ENV_FILE_BYTES} bytes")
    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not parse environments_file: {exc}") from exc
    return validate_environments_payload(raw)


def _scan_env_directory(env_dir: Path, kind: str, gpu_status: str) -> dict[str, Any] | None:
    """Read-only L0/L1 static inspection of a Conda/Mamba or Python venv directory."""
    if not env_dir.is_dir() or env_dir.is_symlink():
        return None
    bin_dir = env_dir / "bin"
    if not bin_dir.is_dir():
        return None
    found_tools: set[str] = set()
    domains: set[str] = set()

    # 1. Curated binaries in bin/
    try:
        for child in bin_dir.iterdir():
            if child.name in _CURATED_BINARIES:
                found_tools.add(child.name)
                domains.update(_CURATED_BINARIES[child.name])
    except OSError:
        pass

    # 2. Static conda-meta filenames (spec: <name>-<version>-<build>.json)
    meta_dir = env_dir / "conda-meta"
    if meta_dir.is_dir():
        try:
            for meta_file in meta_dir.iterdir():
                if not meta_file.name.endswith(".json"):
                    continue
                stem = meta_file.name[:-5]
                parts = stem.rsplit("-", 2)
                pkg_stem = parts[0].lower() if len(parts) == 3 else re.split(r"-\d", stem, maxsplit=1)[0].lower()
                if pkg_stem in _CURATED_PACKAGES:
                    found_tools.add(pkg_stem)
                    domains.update(_CURATED_PACKAGES[pkg_stem])
        except OSError:
            pass

    # 3. Static site-packages/*.dist-info directory names (PEP 376/427: <dist>-<version>.dist-info)
    lib_dir = env_dir / "lib"
    if lib_dir.is_dir():
        try:
            for py_dir in lib_dir.glob("python*"):
                sp = py_dir / "site-packages"
                if not sp.is_dir():
                    continue
                for dist in sp.iterdir():
                    if not dist.name.endswith(".dist-info"):
                        continue
                    dist_stem = dist.name[:-10]
                    pkg_norm = dist_stem.split("-", 1)[0].lower().replace("_", "-")
                    if pkg_norm in _CURATED_PACKAGES:
                        found_tools.add(pkg_norm)
                        domains.update(_CURATED_PACKAGES[pkg_norm])
        except OSError:
            pass

    python_bin = bin_dir / "python"
    if not python_bin.exists():
        python_bin = bin_dir / "python3"
    python_str = str(python_bin) if python_bin.exists() else ""
    if not found_tools and not python_str:
        return None

    return {
        "name": env_dir.name[:120],
        "kind": kind,
        "path": str(env_dir.resolve()),
        "python": python_str,
        "domains": sorted(domains)[:12],
        "tools": sorted(found_tools)[:40],
        "gpu_status": gpu_status,
    }


def _scan_modulepath(env_map: dict[str, str]) -> list[str]:
    """Static read-only scan of MODULEPATH directories for curated scientific modules."""
    raw_mp = env_map.get("MODULEPATH", "")
    if not raw_mp:
        return []
    found: set[str] = set()
    for part in raw_mp.split(os.pathsep)[:12]:
        if not part:
            continue
        p = Path(part)
        if not p.is_dir():
            continue
        try:
            for child in p.iterdir():
                low = child.name.lower()
                if any(low == pref or low.startswith(pref + "-") or low.startswith(pref + "/") for pref in _CURATED_MODULE_PREFIXES):
                    found.add(child.name[:60])
        except OSError:
            continue
        if len(found) >= 32:
            break
    return sorted(found)[:32]


_INVALID_GPU_ENV_VALUES: frozenset[str] = frozenset({
    "",
    "nodevfiles",
    "none",
    "null",
    "false",
    "-1",
})


def _has_valid_slurm_gpu_allocation(env_map: dict[str, str]) -> bool:
    """Return True only when inside a Slurm job with a non-sentinel GPU device assignment."""
    if not str(env_map.get("SLURM_JOB_ID") or "").strip():
        return False
    for var in ("SLURM_JOB_GPUS", "SLURM_STEP_GPUS", "GPU_DEVICE_ORDINAL", "CUDA_VISIBLE_DEVICES"):
        raw = str(env_map.get(var) or "").strip()
        if raw and raw.lower() not in _INVALID_GPU_ENV_VALUES:
            return True
    return False


def _detect_local_nvidia_devices() -> list[str]:
    """Check /dev for NVIDIA GPU character devices without running nvidia-smi."""
    dev_dir = Path("/dev")
    try:
        return sorted(
            str(p)
            for p in dev_dir.glob("nvidia[0-9]*")
            if re.fullmatch(r"nvidia\d+", p.name)
        )
    except OSError:
        return []


def discover_environments(
    *,
    env_roots: list[Path] | None = None,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    home: Path | None = None,
    which_fn=None,
) -> dict:
    """Perform a safe, read-only L0/L1 static scan of local/HPC scientific environments.

    Never executes GPU probes on login nodes, never runs user scripts, and never reads
    credential or license-key environment variables.
    """
    env_map = dict(env) if env is not None else dict(os.environ)
    work_dir = (cwd or Path.cwd()).resolve()
    home_dir = (home or Path.home()).resolve()
    which = which_fn if callable(which_fn) else shutil.which

    in_gpu_alloc = _has_valid_slurm_gpu_allocation(env_map)
    gpu_status = "slurm-gpu-allocation-unprobed" if in_gpu_alloc else "untested-on-compute-node"

    seen_paths: set[str] = set()
    discovered: list[dict[str, Any]] = []

    def _add_env_dir(candidate: Path, kind: str) -> None:
        if len(discovered) >= _MAX_DISCOVERED_ENVS:
            return
        try:
            if not candidate.is_dir() or candidate.is_symlink():
                return
            resolved = str(candidate.resolve())
        except OSError:
            return
        if resolved in seen_paths:
            return
        rec = _scan_env_directory(candidate, kind, gpu_status)
        if rec is not None:
            seen_paths.add(resolved)
            discovered.append(rec)

    # 1. Explicit user-supplied environment roots (scan direct env and immediate subdirs)
    for root in env_roots or []:
        p = Path(root).expanduser()
        if not p.is_dir():
            continue
        if (p / "conda-meta").is_dir():
            _add_env_dir(p, "conda")
        elif (p / "pyvenv.cfg").is_file():
            _add_env_dir(p, "venv")
        else:
            try:
                for child in sorted(p.iterdir(), key=lambda x: x.name):
                    if not child.is_dir() or child.is_symlink():
                        continue
                    if (child / "conda-meta").is_dir():
                        _add_env_dir(child, "conda")
                    elif (child / "pyvenv.cfg").is_file() or (child / "bin" / "python").exists():
                        _add_env_dir(child, "venv")
            except OSError:
                continue

    # 2. Active CONDA_PREFIX and VIRTUAL_ENV
    if env_map.get("CONDA_PREFIX"):
        _add_env_dir(Path(env_map["CONDA_PREFIX"]), "conda")
    if env_map.get("VIRTUAL_ENV"):
        _add_env_dir(Path(env_map["VIRTUAL_ENV"]), "venv")

    # 3. Project-local venvs
    for local_venv in (work_dir / ".venv", work_dir / "venv"):
        if (local_venv / "pyvenv.cfg").is_file() or (local_venv / "bin" / "python").exists():
            _add_env_dir(local_venv, "venv")

    # 4. Standard Conda / Mamba / Micromamba envs directories
    conda_parent_candidates: list[Path] = []
    if env_map.get("MAMBA_ROOT_PREFIX"):
        conda_parent_candidates.append(Path(env_map["MAMBA_ROOT_PREFIX"]) / "envs")
    if env_map.get("CONDA_ENVS_PATH"):
        for part in env_map["CONDA_ENVS_PATH"].split(os.pathsep):
            if part:
                conda_parent_candidates.append(Path(part))
    for rel in (
        "miniforge3/envs",
        "mambaforge/envs",
        "miniconda3/envs",
        "anaconda3/envs",
        "micromamba/envs",
        ".conda/envs",
    ):
        conda_parent_candidates.append(home_dir / rel)

    for parent in conda_parent_candidates:
        if not parent.is_dir() or parent.is_symlink():
            continue
        try:
            for child in sorted(parent.iterdir(), key=lambda x: x.name):
                if child.is_dir() and not child.is_symlink():
                    _add_env_dir(child, "conda")
        except OSError:
            continue

    # 5. Curated binaries on PATH
    path_tools: set[str] = set()
    path_domains: set[str] = set()
    for binary, doms in _CURATED_BINARIES.items():
        if which(binary):
            path_tools.add(binary)
            path_domains.update(doms)
    if path_tools:
        discovered.append({
            "name": "system-path",
            "kind": "path",
            "domains": sorted(path_domains),
            "tools": sorted(path_tools),
            "gpu_status": gpu_status,
        })

    # 6. Allowlisted non-secret cache variables ONLY (never iterate all env vars)
    caches: dict[str, str] = {}
    for var_name in ALLOWLISTED_CACHE_ENV_VARS:
        val = env_map.get(var_name)
        if isinstance(val, str) and val.strip():
            caches[var_name] = val.strip()[:400]

    # 7. Static MODULEPATH scan
    modules = _scan_modulepath(env_map)

    payload = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "platform": f"{sys.platform}-{platform.machine()}",
        "gpu_status": gpu_status,
        "environments": discovered,
        "caches": caches,
        "modules": modules,
    }
    return validate_environments_payload(payload)


def format_env_brief_line(inventory: dict | None) -> str:
    """Build a compact 1-line summary (<= 180 chars) for build_workspace_brief()."""
    if not isinstance(inventory, dict):
        return ""
    envs = inventory.get("environments") or []
    if not envs:
        return "0 environments recorded (call list_environments)"
    prioritized = sorted(envs, key=lambda e: (0 if (e.get("tools") or []) else 1))
    names = [str(e.get("name", "?")) for e in prioritized[:4]]
    name_str = ", ".join(names) + (f" +{len(envs) - 4}" if len(envs) > 4 else "")
    all_domains = sorted({str(d) for e in envs for d in (e.get("domains") or []) if d})
    dom_part = f"; domains={','.join(all_domains[:6])}" if all_domains else ""
    gpu = str(inventory.get("gpu_status") or "untested-on-compute-node")
    line = f"{len(envs)} envs ({name_str}){dom_part}; gpu={gpu} (use list_environments)"
    return line[:180]


def query_environments(
    inventory: dict,
    *,
    domain: str = "",
    tool: str = "",
    limit: int = 15,
    max_chars: int = 2400,
) -> dict:
    """Filter discovered environments and guarantee serialized JSON stays strictly under 2,500 chars."""
    if not isinstance(domain, str) or len(domain) > 80:
        raise ValueError("domain must be a string of up to 80 characters")
    if not isinstance(tool, str) or len(tool) > 80:
        raise ValueError("tool must be a string of up to 80 characters")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 30:
        raise ValueError("limit must be an integer between 1 and 30")

    dom_q = domain.strip().lower()
    tool_q = tool.strip().lower()
    envs = inventory.get("environments") or []

    matched: list[dict[str, Any]] = []
    for row in envs:
        if dom_q:
            domains = [str(d).lower() for d in (row.get("domains") or [])]
            if not any(dom_q in d for d in domains) and dom_q not in str(row.get("name", "")).lower():
                continue
        if tool_q:
            tools_list = [str(t).lower() for t in (row.get("tools") or [])]
            if not any(tool_q in t for t in tools_list) and tool_q not in str(row.get("name", "")).lower():
                continue
        matched.append(row)

    # Prioritize tool-bearing environments ahead of empty Python environments.
    matched.sort(key=lambda r: (0 if (r.get("tools") or []) else 1))

    cap = min(max_chars, 2450)
    base: dict[str, Any] = {
        "status": "listed",
        "gpu_status": inventory.get("gpu_status", "untested-on-compute-node"),
        "total_matched": len(matched),
        "returned": 0,
        "truncated": False,
        "environments": [],
        "caches": {},
        "modules": [],
        "scope": "Read-only static environment inventory; GPU readiness requires a compute-node probe",
    }

    def _compact_env(row: dict[str, Any]) -> dict[str, Any]:
        compact: dict[str, Any] = {
            "name": row.get("name"),
            "kind": row.get("kind"),
            "domains": (row.get("domains") or [])[:6],
            "tools": (row.get("tools") or [])[:10],
            "gpu_status": row.get("gpu_status", "untested-on-compute-node"),
        }
        if row.get("python"):
            compact["python"] = str(row["python"])[:200]
        elif row.get("path"):
            compact["path"] = str(row["path"])[:200]
        return compact

    caches = inventory.get("caches") or {}
    mods = inventory.get("modules") or []
    has_aux = (isinstance(caches, dict) and bool(caches)) or (isinstance(mods, list) and bool(mods))
    # Reserve up to 350 chars for caches/modules only AFTER environments get primary budget.
    primary_env_cap = cap - 350 if has_aux else cap

    kept: list[dict[str, Any]] = []
    remaining: list[dict[str, Any]] = []
    for row in matched[:limit]:
        compact = _compact_env(row)
        trial = dict(base, environments=[*kept, compact], returned=len(kept) + 1)
        trial_len = len(json.dumps(trial, ensure_ascii=False))
        # Always allow at least the first matched env up to full cap so aux fields never starve envs.
        budget = cap if not kept else primary_env_cap
        if trial_len > budget:
            remaining.append(compact)
            continue
        kept.append(compact)

    base["environments"] = kept
    base["returned"] = len(kept)

    if isinstance(caches, dict):
        for k, v in list(caches.items())[:8]:
            v_short = str(v)[:180]
            candidate = dict(base, caches={**base["caches"], k: v_short})
            if len(json.dumps(candidate, ensure_ascii=False)) <= cap:
                base["caches"][k] = v_short

    if isinstance(mods, list) and mods:
        for mod in mods[:12]:
            candidate = dict(base, modules=[*base["modules"], mod])
            if len(json.dumps(candidate, ensure_ascii=False)) <= cap:
                base["modules"].append(mod)

    # Top up with any remaining matched environments if auxiliary metadata used less than reserved.
    for compact in remaining:
        trial = dict(base, environments=[*base["environments"], compact], returned=len(base["environments"]) + 1)
        if len(json.dumps(trial, ensure_ascii=False)) > cap:
            base["truncated"] = True
            break
        base["environments"].append(compact)
        base["returned"] = len(base["environments"])

    if len(matched) > base["returned"]:
        base["truncated"] = True
    return base


def format_env_repl(inventory: dict | None, filter_text: str = "") -> str:
    """Format zero-LLM /env output for interactive REPL sessions."""
    if inventory is None:
        return (
            "No environments_file is configured for this session.\n"
            "Run `compbio-agent discover-envs --output environments.json` on your host and add\n"
            '  "environments_file": "environments.json"\n'
            "to your config file to enable /env and read-only environment lookup."
        )
    filt = filter_text.strip().lower()
    envs = inventory.get("environments") or []
    shown = []
    for row in envs:
        hay = " ".join([
            str(row.get("name", "")),
            str(row.get("kind", "")),
            " ".join(row.get("domains") or []),
            " ".join(row.get("tools") or []),
        ]).lower()
        if filt and filt not in hay:
            continue
        shown.append(row)
    lines = [
        f"Discovered environments ({len(shown)} shown of {len(envs)}; gpu_status={inventory.get('gpu_status', 'untested-on-compute-node')}):"
    ]
    for row in shown[:20]:
        doms = ",".join(row.get("domains") or []) or "-"
        tools_preview = ", ".join((row.get("tools") or [])[:8])
        if len(row.get("tools") or []) > 8:
            tools_preview += f" (+{len(row['tools']) - 8})"
        loc = row.get("python") or row.get("path") or ""
        lines.append(f"  - {row.get('name')} [{row.get('kind')}] domains={doms}")
        if tools_preview:
            lines.append(f"    tools: {tools_preview}")
        if loc:
            lines.append(f"    path:  {loc}")
    if not shown:
        lines.append(f"  (no environments matched '{filter_text}')")
    caches = inventory.get("caches") or {}
    if caches:
        lines.append("Caches: " + ", ".join(f"{k}={v}" for k, v in list(caches.items())[:6]))
    mods = inventory.get("modules") or []
    if mods:
        lines.append("Modules: " + ", ".join(mods[:12]))
    return "\n".join(lines)


def _auto_detect_skills_root(base: Path) -> Path | None:
    for candidate in (base / "compbio-skills", base.parent / "compbio-skills"):
        if (candidate / "catalog.json").is_file():
            return candidate.resolve()
    return None


def run_init(
    *,
    mode: str = "local",
    skills_root: Path | None = None,
    output: Path = Path("compbio.local.json"),
    run_root: Path = Path("./run"),
    model_kind: str = "local",
    model_url: str = "http://127.0.0.1:8080/v1",
    model_name: str = "gemma-4-31b-it",
    send_chat_template_kwargs: bool = True,
    account: str = "REPLACE_WITH_ACCOUNT",
    partition: str = "REPLACE_WITH_PARTITION",
    environments_file: Path | None = None,
    force: bool = False,
    checked_catalog_fn=None,
    scientific_sha: str | None = None,
    python_version: tuple[int, int, int] | None = None,
) -> dict:
    """Create a validated compbio.local.json configuration for local, slurm, or palmetto mode."""
    py_ver = python_version or sys.version_info[:3]
    if py_ver < (3, 11, 0):
        raise ValueError(f"CompBio Agent requires Python >= 3.11 (found {py_ver[0]}.{py_ver[1]}.{py_ver[2]})")
    if mode not in {"local", "slurm", "palmetto"}:
        raise ValueError("mode must be local, slurm, or palmetto")
    if model_kind not in {"local", "none"}:
        raise ValueError("model_kind must be local or none")
    if model_kind == "local":
        # Validate URL and model parameters without making any network connection.
        LocalModel(model_url, model_name, send_chat_template_kwargs=send_chat_template_kwargs)

    raw_out = output.expanduser()
    if raw_out.is_symlink():
        raise ValueError(f"Refusing to write config through a symlink: {raw_out}")
    out_path = raw_out.resolve()
    if out_path.exists() and not force:
        raise ValueError(f"Refusing to overwrite existing config '{out_path}'; pass --force to replace it")

    if skills_root is not None:
        resolved_skills = skills_root.expanduser().resolve(strict=True)
    else:
        detected = _auto_detect_skills_root(Path.cwd())
        if detected is None:
            raise ValueError(
                "Could not auto-detect compbio-skills checkout; pass --skills-root /path/to/compbio-skills"
            )
        resolved_skills = detected

    if checked_catalog_fn is None:
        from .cli import SCIENTIFIC_CATALOG_SHA256, checked_catalog
        checked_catalog_fn = checked_catalog
        if scientific_sha is None:
            scientific_sha = SCIENTIFIC_CATALOG_SHA256

    catalog = checked_catalog_fn(resolved_skills, scientific_sha, include_site=(mode == "palmetto"))
    verification = catalog.verify()
    if not verification.get("ok"):
        raise ValueError("Skill catalog verification failed; inspect --skills-root before initializing")

    env_path_str: str | None = None
    if environments_file is not None:
        env_resolved = environments_file.expanduser().resolve(strict=True)
        load_environments_file(env_resolved)
        env_path_str = str(env_resolved)

    resolved_run_root = run_root.expanduser().resolve()
    if mode == "local":
        site_cfg: dict[str, Any] = {"profile": "none", "scheduler": "disabled"}
    elif mode == "slurm":
        site_cfg = {
            "profile": "slurm",
            "scheduler": "slurm",
            "enable_real_submission": False,
            "account": account,
            "partition": partition,
        }
    else:
        site_cfg = {
            "profile": "palmetto",
            "scheduler": "slurm",
            "enable_real_submission": False,
            "account": account,
            "partition": partition,
        }

    model_cfg: dict[str, Any]
    if model_kind == "none":
        model_cfg = {"kind": "none"}
    else:
        model_cfg = {
            "kind": "local",
            "base_url": model_url,
            "name": model_name,
            "max_tokens": 1536,
            "timeout_seconds": 120,
            "send_chat_template_kwargs": bool(send_chat_template_kwargs),
        }

    config_obj: dict[str, Any] = {
        "skills_root": str(resolved_skills),
        "skills_catalog_sha256": verification["catalogs"]["scientific"]["sha256"],
        "run_root": str(resolved_run_root),
        "readable_roots": [],
        "model": model_cfg,
        "site": site_cfg,
        "bio_api": {"enabled": False},
        "public_docs": {"enabled": False, "urls": []},
    }
    if env_path_str is not None:
        config_obj["environments_file"] = env_path_str

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(config_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        os.chmod(out_path, 0o600)
    except OSError:
        pass

    return {
        "status": "initialized",
        "config_path": str(out_path),
        "mode": mode,
        "python": f"{py_ver[0]}.{py_ver[1]}.{py_ver[2]}",
        "skills_root": str(resolved_skills),
        "scientific_skills": verification["catalogs"]["scientific"]["verified"],
        "operational_skills": verification["catalogs"]["agent"]["verified"],
        "next_steps": [
            f"compbio-agent doctor --config {out_path}",
            f"compbio-agent chat --config {out_path} --session my-project",
        ],
    }


def _probe_local_model_server(base_url: str, *, timeout: int = 3, env: dict[str, str] | None = None) -> tuple[str, str]:
    """Check loopback OpenAI-compatible /models endpoint without proxies or redirects."""
    url = urllib.parse.urlsplit(base_url)
    if (
        url.scheme != "http"
        or url.hostname not in {"127.0.0.1", "::1"}
        or url.port is None
        or url.path.rstrip("/") != "/v1"
    ):
        return "fail", f"Invalid loopback model URL: {base_url} (expected http://127.0.0.1:PORT/v1)"
    endpoint = base_url.rstrip("/") + "/models"
    headers = {}
    env_map = env if env is not None else os.environ
    token = env_map.get("COMPBIO_MODEL_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(endpoint, headers=headers, method="GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read(65536)
        payload = json.loads(raw.decode("utf-8", errors="replace"))
        models = [
            str(m.get("id"))
            for m in (payload.get("data") or [])
            if isinstance(m, dict) and m.get("id")
        ]
        if models:
            return "pass", f"Reachable at {base_url} (models: {', '.join(models[:4])})"
        return "pass", f"Reachable at {base_url}"
    except Exception as exc:
        return (
            "warn",
            f"Local model server not reachable at {base_url} ({type(exc).__name__}: {exc}). "
            "Start llama-server (see examples/serving/) or set model.kind='none' for retrieval-only mode.",
        )


def run_doctor(
    *,
    config_path: Path | None = None,
    skills_root: Path | None = None,
    skip_model: bool = False,
    env: dict[str, str] | None = None,
    which_fn=None,
    probe_model_fn=None,
    python_version: tuple[int, int, int] | None = None,
    checked_catalog_fn=None,
) -> dict:
    """Run one-command host health diagnostics across Python, catalogs, LLM server, proxy, GPU/Metal, Slurm, and envs."""
    env_map = dict(env) if env is not None else dict(os.environ)
    which = which_fn if callable(which_fn) else shutil.which
    probe_model = probe_model_fn if callable(probe_model_fn) else _probe_local_model_server
    py_ver = python_version or sys.version_info[:3]

    if checked_catalog_fn is None:
        from .cli import checked_catalog
        checked_catalog_fn = checked_catalog

    checks: list[dict[str, str]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    # 1. Python version
    py_str = f"{py_ver[0]}.{py_ver[1]}.{py_ver[2]}"
    if py_ver >= (3, 11, 0):
        add("python", "pass", f"Python {py_str} (>= 3.11)")
    else:
        add("python", "fail", f"Python {py_str} is below required 3.11")

    # 2. Config loading (if provided)
    config: dict[str, Any] | None = None
    config_base = Path.cwd()
    if config_path is not None:
        try:
            raw_cfg_path = config_path.expanduser()
            if raw_cfg_path.is_symlink():
                raise ValueError(f"Config file must not be a symlink: {raw_cfg_path}")
            resolved_cfg = raw_cfg_path.resolve(strict=True)
            config = json.loads(resolved_cfg.read_text(encoding="utf-8"))
            if not isinstance(config, dict):
                raise ValueError("Config file must contain a JSON object")
            validate_no_secret_keys(config)
            config_base = resolved_cfg.parent
            add("config", "pass", f"Loaded {resolved_cfg}")
        except Exception as exc:
            config = None
            add("config", "fail", f"Could not load config: {exc}")

    # 3. Catalog pins & integrity
    target_skills: Path | None = None
    expected_sha: str | None = None
    include_site = False
    agent_root: Path | None = None
    agent_expected: str | None = None
    site_cfg_raw = config.get("site") if config is not None else None
    site_cfg: dict[str, Any] | None = site_cfg_raw if isinstance(site_cfg_raw, dict) else (None if site_cfg_raw is not None else {})
    if config is not None and site_cfg is None:
        add("site", "fail", "config.site must be a JSON object")
    if config is not None and config.get("skills_root"):
        target_skills = (config_base / Path(str(config["skills_root"])).expanduser()).resolve()
        expected_sha = config.get("skills_catalog_sha256")
        include_site = bool(site_cfg and site_cfg.get("profile") == "palmetto")
        if config.get("agent_skills_root"):
            agent_root = (config_base / Path(str(config["agent_skills_root"])).expanduser()).resolve()
            agent_expected = config.get("agent_skills_catalog_sha256")
    elif skills_root is not None:
        target_skills = skills_root.expanduser().resolve()

    if target_skills is not None:
        try:
            cat = checked_catalog_fn(
                target_skills,
                expected_sha,
                include_site=include_site,
                agent_root=agent_root,
                agent_expected=agent_expected,
            )
            rep = cat.verify()
            if rep.get("ok"):
                sci_n = rep["catalogs"]["scientific"]["verified"]
                ops_n = rep["catalogs"]["agent"]["verified"]
                add("catalogs", "pass", f"Verified {sci_n} scientific + {ops_n} operational skills (total {rep['total']})")
            else:
                add("catalogs", "fail", f"Catalog verification failed ({len(rep.get('failures', []))} failure(s))")
        except Exception as exc:
            add("catalogs", "fail", f"Catalog pin/load error: {exc}")
    else:
        add("catalogs", "warn", "No --config or --skills-root supplied; skipped paired catalog pin check")

    # 4. Proxy hygiene
    proxy_vars = [k for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY") if env_map.get(k)]
    no_proxy = env_map.get("NO_PROXY") or env_map.get("no_proxy") or ""
    if proxy_vars and "127.0.0.1" not in no_proxy:
        add(
            "proxy_hygiene",
            "warn",
            f"Proxy variable(s) set ({', '.join(proxy_vars)}) without 127.0.0.1 in NO_PROXY. "
            "CompBio Agent bypasses proxies on loopback, but external tools/llama-server may need HTTP_PROXY unset.",
        )
    else:
        add("proxy_hygiene", "pass", "No loopback proxy interference detected")

    # 5. Local LLM server check
    if config is not None:
        model_cfg = config.get("model")
        if model_cfg is None:
            model_cfg = {}
        if not isinstance(model_cfg, dict):
            add("model_server", "fail", "config.model must be a JSON object")
        else:
            mkind = model_cfg.get("kind", "none")
            if mkind == "none":
                add("model_server", "info", "model.kind is 'none' (retrieval-only mode)")
            elif mkind == "local":
                base_url = str(model_cfg.get("base_url") or "")
                send_ctk = model_cfg.get("send_chat_template_kwargs", True)
                if not isinstance(send_ctk, bool):
                    add("model_server", "fail", "model.send_chat_template_kwargs must be a boolean")
                elif skip_model:
                    add("model_server", "info", f"Skipped live probe for {base_url} (--skip-model)")
                else:
                    st, detail = probe_model(base_url, env=env_map)
                    add("model_server", st, f"{detail} [send_chat_template_kwargs={send_ctk}]")
            else:
                add("model_server", "fail", f"Unsupported model.kind: {mkind}")

    # 6. Safe GPU / Metal hardware detection (never run nvidia-smi on HPC login nodes)
    if sys.platform == "darwin":
        if platform.machine() == "arm64":
            add("hardware", "pass", "macOS Apple Silicon (Metal-capable)")
        else:
            add("hardware", "info", f"macOS {platform.machine()} (CPU mode)")
    else:
        is_slurm_login = bool(which("squeue")) and not bool(str(env_map.get("SLURM_JOB_ID") or "").strip())
        if is_slurm_login:
            add(
                "hardware",
                "info",
                "Slurm login node detected; skipped GPU device probe (run GPU checks inside a compute allocation)",
            )
        elif _has_valid_slurm_gpu_allocation(env_map):
            add("hardware", "pass", "NVIDIA GPU allocation detected")
        else:
            nv_devs = _detect_local_nvidia_devices()
            if nv_devs:
                add("hardware", "pass", f"Local NVIDIA GPU device detected ({', '.join(nv_devs[:4])})")
            elif bool(which("nvidia-smi")):
                add("hardware", "info", "nvidia-smi present on PATH; no NVIDIA GPU device allocated on this host")
            else:
                add("hardware", "info", "No local GPU device detected (CPU mode)")

    # 7. Optional Slurm preflight
    if config is not None and isinstance(site_cfg, dict):
        if site_cfg.get("scheduler") == "slurm":
            has_sbatch = bool(which("sbatch"))
            has_squeue = bool(which("squeue"))
            acct = str(site_cfg.get("account") or "")
            part = str(site_cfg.get("partition") or "")
            if not (has_sbatch and has_squeue):
                add("slurm", "fail", "site.scheduler='slurm' requires sbatch and squeue on PATH")
            elif "REPLACE_WITH" in acct or "REPLACE_WITH" in part or not acct or not part:
                add("slurm", "warn", f"Slurm binaries found, but account/partition still need real site values (account={acct!r}, partition={part!r})")
            else:
                sub_mode = "enabled" if site_cfg.get("enable_real_submission") is True else "dry-run/plan-only"
                add("slurm", "pass", f"Slurm ready (profile={site_cfg.get('profile')}, account={acct}, partition={part}, real_submission={sub_mode})")

    # 8. Optional environments_file check
    if config is not None and config.get("environments_file"):
        env_file_path = (config_base / Path(str(config["environments_file"])).expanduser())
        try:
            inv = load_environments_file(env_file_path)
            add(
                "environments_file",
                "pass",
                f"Valid inventory ({len(inv['environments'])} env(s), gpu_status={inv['gpu_status']})",
            )
        except Exception as exc:
            add("environments_file", "fail", f"Invalid environments_file: {exc}")

    failed = [c for c in checks if c["status"] == "fail"]
    warned = [c for c in checks if c["status"] == "warn"]
    return {
        "ok": len(failed) == 0,
        "summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["status"] == "pass"),
            "warned": len(warned),
            "failed": len(failed),
        },
        "checks": checks,
    }


def format_doctor_report(report: dict) -> str:
    """Render a concise human-readable report for `compbio-agent doctor`."""
    tag_map = {"pass": "[PASS]", "warn": "[WARN]", "fail": "[FAIL]", "info": "[INFO]"}
    lines = ["CompBio Agent Doctor"]
    for item in report.get("checks") or []:
        tag = tag_map.get(item.get("status", "info"), "[INFO]")
        lines.append(f"  {tag} {item.get('name', '?')}: {item.get('detail', '')}")
    summary = report.get("summary") or {}
    overall = "OK" if report.get("ok") else "ISSUES FOUND"
    lines.append(
        f"Result: {overall} ({summary.get('passed', 0)} passed, {summary.get('warned', 0)} warnings, {summary.get('failed', 0)} failed)"
    )
    return "\n".join(lines)
