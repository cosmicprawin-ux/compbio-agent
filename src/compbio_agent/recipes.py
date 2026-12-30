"""Public MIT generic typed workflow recipe interface.

Site-private recipe JSON files live outside the public repository (configured via
recipes_dir). Recipes build validated schema-1 scientific_jobs specs and delegate
to the sealed host prepare path — they never authorize or execute submission.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from .policy import PolicyError


_RECIPE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_PLACEHOLDER_RE = re.compile(r"\{([A-Za-z][A-Za-z0-9_]{0,47})\}")
_STD_OVERRIDE_KEYS = frozenset({
    "job_name", "cpus", "mem_gb", "memory_gb", "minutes", "time",
    "gpus", "gpu_type", "constraint", "clean_env", "prepared_inputs",
    "inputs", "inputs_from_plan", "arguments", "outputs",
    "dependency_afterok", "array_spec", "qos", "signal", "requeue", "log_checks",
    "gpu_idle_seconds",
})


def _parse_minutes(value: Any) -> int:
    if isinstance(value, bool):
        raise PolicyError("time/minutes must be an integer or HH:MM:SS duration")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        parts = value.strip().split(":")
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            hrs, mins, secs = (int(p) for p in parts)
            return hrs * 60 + mins + (1 if secs > 0 else 0)
        if len(parts) == 2 and all(p.isdigit() for p in parts):
            mins, secs = (int(p) for p in parts)
            return mins + (1 if secs > 0 else 0)
        if value.strip().isdigit():
            return int(value.strip())
    raise PolicyError("Invalid recipe time duration; expected integer minutes or HH:MM:SS")


def _normalize_param_spec(raw: Any, label: str) -> dict[str, dict[str, Any]]:
    if raw is None:
        return {}
    if isinstance(raw, list):
        out: dict[str, dict[str, Any]] = {}
        for item in raw:
            if not isinstance(item, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", item):
                raise PolicyError(f"Invalid parameter name in {label}: {item!r}")
            out[item] = {}
        return out
    if isinstance(raw, dict):
        out = {}
        for key, meta in raw.items():
            if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", key):
                raise PolicyError(f"Invalid parameter name in {label}: {key!r}")
            if isinstance(meta, dict):
                out[key] = dict(meta)
            elif isinstance(meta, str):
                out[key] = {"description": meta}
            else:
                out[key] = {}
        return out
    raise PolicyError(f"{label} must be a list of parameter names or a parameter metadata object")


def _substitute_placeholders(template: str, values: dict[str, Any]) -> str:
    def _replace(match: re.Match) -> str:
        name = match.group(1)
        if name not in values:
            return match.group(0)
        val = values[name]
        if isinstance(val, (dict, list)):
            raise PolicyError(f"Parameter {name!r} cannot be interpolated into a CLI argument string")
        return str(val)

    return _PLACEHOLDER_RE.sub(_replace, template)


class RecipeRegistry:
    """Load and validate site-private typed workflow recipes from an optional directory."""

    def __init__(self, recipes_dir: str | Path | None = None):
        self.recipes_dir: Path | None = None
        self.recipes: dict[str, dict[str, Any]] = {}
        if recipes_dir is None:
            return
        directory = Path(recipes_dir).expanduser()
        if not directory.exists():
            return
        if directory.is_symlink() or not directory.is_dir():
            raise PolicyError("recipes_dir must be a regular directory")
        self.recipes_dir = directory.resolve(strict=True)
        files = sorted(self.recipes_dir.glob("*.json"))
        if len(files) > 100:
            raise PolicyError("recipes_dir exceeds maximum of 100 recipe files")
        for path in files:
            if path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_size > 262_144:
                raise PolicyError(f"Recipe file exceeds 256 KiB: {path.name}")
            raw = json.loads(path.read_text(encoding="utf-8"))
            recipe = self._validate_recipe(raw, path.name)
            if recipe["id"] in self.recipes:
                raise PolicyError(f"Duplicate recipe ID: {recipe['id']}")
            self.recipes[recipe["id"]] = recipe

    def _validate_recipe(self, raw: Any, filename: str) -> dict[str, Any]:
        if not isinstance(raw, dict):
            raise PolicyError(f"Recipe {filename} must be a JSON object")
        if raw.get("schema_version") != 1:
            raise PolicyError(f"Recipe {filename} requires schema_version 1")
        recipe_id = raw.get("id")
        if not isinstance(recipe_id, str) or not _RECIPE_ID_RE.fullmatch(recipe_id):
            raise PolicyError(f"Invalid recipe id in {filename}")
        title = raw.get("title")
        description = raw.get("description")
        domain = raw.get("domain")
        if not all(isinstance(v, str) and v.strip() for v in (title, description, domain)):
            raise PolicyError(f"Recipe {recipe_id} requires non-empty title, description, and domain")
        defaults = raw.get("defaults")
        if not isinstance(defaults, dict):
            raise PolicyError(f"Recipe {recipe_id} requires a defaults object")
        gpu_tiers = raw.get("gpu_tiers", [])
        if not isinstance(gpu_tiers, list) or any(not isinstance(t, str) or not t.strip() for t in gpu_tiers):
            raise PolicyError(f"Recipe {recipe_id} gpu_tiers must be a list of strings")
        req_params = _normalize_param_spec(raw.get("required_params", []), "required_params")
        opt_params = _normalize_param_spec(raw.get("optional_params", []), "optional_params")
        return {
            "schema_version": 1,
            "id": recipe_id,
            "title": title.strip(),
            "description": description.strip(),
            "domain": domain.strip(),
            "gpu_tiers": [t.strip() for t in gpu_tiers],
            "defaults": dict(defaults),
            "required_params": req_params,
            "optional_params": opt_params,
            "source_file": filename,
        }

    def list_recipes(self, domain: str | None = None) -> list[dict[str, Any]]:
        rows = []
        target_domain = domain.strip().lower() if isinstance(domain, str) and domain.strip() else None
        for recipe_id in sorted(self.recipes):
            rec = self.recipes[recipe_id]
            if target_domain and rec["domain"].lower() != target_domain:
                continue
            d = rec["defaults"]
            rows.append({
                "id": rec["id"],
                "title": rec["title"],
                "description": rec["description"],
                "domain": rec["domain"],
                "gpu_tiers": list(rec["gpu_tiers"]),
                "required_params": sorted(rec["required_params"]),
                "optional_params": sorted(rec["optional_params"]),
                "defaults_summary": {
                    k: d[k] for k in ("cpus", "mem_gb", "memory_gb", "time", "minutes", "gpus", "gpu_type", "constraint", "clean_env")
                    if k in d and d[k] is not None
                },
            })
        return rows

    def build_spec(self, recipe_id: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if not isinstance(recipe_id, str) or recipe_id not in self.recipes:
            raise ValueError(f"Unknown recipe ID: {recipe_id!r}")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            raise ValueError("params must be a JSON object")
        rec = self.recipes[recipe_id]
        req = rec["required_params"]
        opt = rec["optional_params"]
        allowed = set(req) | set(opt) | _STD_OVERRIDE_KEYS
        unknown = sorted(set(params) - allowed)
        if unknown:
            raise ValueError(f"Unknown parameters for recipe {recipe_id}: {', '.join(unknown)}")
        missing = sorted(k for k in req if k not in params or params[k] in (None, ""))
        if missing:
            raise ValueError(f"Missing required parameters for recipe {recipe_id}: {', '.join(missing)}")

        d = rec["defaults"]
        interpreter = d.get("interpreter") or d.get("runtime")
        script = d.get("script")
        if not isinstance(interpreter, str) or not interpreter:
            raise PolicyError(f"Recipe {recipe_id} is missing defaults.runtime / defaults.interpreter")
        if not isinstance(script, str) or not script:
            raise PolicyError(f"Recipe {recipe_id} is missing defaults.script")

        # Resolve resources with explicit parameter overrides over recipe defaults.
        cpus = params.get("cpus", d.get("cpus", 1))
        mem_gb = params.get("memory_gb", params.get("mem_gb", d.get("memory_gb", d.get("mem_gb", 4))))
        raw_time = params.get("minutes", params.get("time", d.get("minutes", d.get("time", 10))))
        minutes = _parse_minutes(raw_time)
        gpus = params.get("gpus", d.get("gpus"))
        gpu_type = params.get("gpu_type", d.get("gpu_type"))
        if gpus is None:
            gpus = 1 if gpu_type else 0
        if gpu_type is not None and rec["gpu_tiers"] and str(gpu_type).lower() not in {t.lower() for t in rec["gpu_tiers"]}:
            raise ValueError(f"gpu_type {gpu_type!r} is not in recipe {recipe_id} gpu_tiers ({', '.join(rec['gpu_tiers'])})")
        constraint = params.get("constraint", d.get("constraint"))

        resources: dict[str, Any] = {
            "cpus": cpus,
            "memory_gb": mem_gb,
            "minutes": minutes,
            "gpus": gpus,
        }
        if gpu_type is not None and gpus:
            resources["gpu_type"] = gpu_type
        if constraint is not None:
            resources["constraint"] = constraint

        # Build staged inputs: merge defaults.inputs, explicit params.inputs, and typed input params.
        inputs: dict[str, str] = {}
        if isinstance(d.get("inputs"), dict):
            inputs.update(d["inputs"])
        all_param_meta = {**opt, **req}
        for pname, pmeta in all_param_meta.items():
            if pname not in params or params[pname] in (None, ""):
                continue
            val = params[pname]
            role = str(pmeta.get("role", pmeta.get("type", ""))).lower()
            is_input_param = (
                role in ("input", "file", "input_file")
                or "dest" in pmeta
                or pname.endswith(("_path", "_file", "_pdb", "_cif", "_pdbqt", "_tpr", "_cpt", "_prmtop", "_cfg", "_csv", "_tsv", "_fasta"))
            )
            if is_input_param and isinstance(val, str):
                dest = str(pmeta.get("dest") or Path(val).name or pname)
                inputs[dest] = val
        if isinstance(params.get("inputs"), dict):
            inputs.update(params["inputs"])

        # Build arguments with safe {param} template substitution (no str.format attribute access).
        raw_args = params.get("arguments", d.get("arguments", []))
        if not isinstance(raw_args, list):
            raise ValueError("arguments must be a list of strings")
        merged_values = {k: v for k, v in d.items() if isinstance(v, (str, int, float, bool))}
        merged_values.update({k: v for k, v in params.items() if isinstance(v, (str, int, float, bool))})
        arguments = [_substitute_placeholders(str(arg), merged_values) for arg in raw_args]

        outputs = params.get("outputs", d.get("outputs"))
        if not outputs:
            outputs = [{"path": "result.json", "format": "json"}]

        spec: dict[str, Any] = {
            "schema": 1,
            "job_name": str(params.get("job_name", d.get("job_name", recipe_id[:48]))),
            "script": script,
            "interpreter": interpreter,
            "arguments": arguments,
            "inputs": inputs,
            "resources": resources,
            "outputs": outputs,
        }

        clean_env = params.get("clean_env", d.get("clean_env", False))
        if clean_env:
            spec["clean_env"] = True
        prepared_inputs = params.get("prepared_inputs", d.get("prepared_inputs", False))
        if prepared_inputs or gpus:
            if prepared_inputs is True:
                spec["prepared_inputs"] = True
        for opt_key in ("inputs_from_plan", "dependency_afterok", "array_spec", "qos", "signal", "requeue", "log_checks", "gpu_idle_seconds"):
            val = params.get(opt_key, d.get(opt_key))
            if val is not None:
                spec[opt_key] = val
        return spec

    def prepare_recipe(self, scheduler, recipe_id: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if scheduler is None:
            raise PolicyError("No scheduler is configured in this runtime")
        spec = self.build_spec(recipe_id, params)
        prepared = scheduler.prepare_scientific(spec)
        return {**prepared, "recipe_id": recipe_id}
