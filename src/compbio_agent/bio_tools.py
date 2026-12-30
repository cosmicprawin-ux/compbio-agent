"""Focused read-only biophysics, cluster, calculator, and opt-in bio-API tools.

All filesystem tools enforce Policy.readable_roots with O_NOFOLLOW traversal.
The scientific calculator uses a strict AST-allowlisted evaluator (no eval/exec).
Public bio-API lookups are disabled by default and reuse IP-pinned HTTPS.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
from typing import Any
import urllib.parse

from .policy import PolicyError
from .public_docs import pinned_https_get


# ---------------------------------------------------------------------------
# Safe O_NOFOLLOW bounded file reading within Policy.readable_roots
# ---------------------------------------------------------------------------

def _read_bounded_nofollow(policy, path: str, *, max_bytes: int = 4 * 1024 * 1024,
                           tail_bytes: int = 0) -> tuple[Path, str, bytes, dict]:
    """Read a regular file inside policy.readable_roots using dir_fd + O_NOFOLLOW."""
    policy.require("inspect")
    resolved = policy.resolve_input(path)
    root = next(r for r in policy._allowed_read_roots() if resolved.is_relative_to(r))
    rel = resolved.relative_to(root)
    parts = rel.parts
    if not parts:
        raise PolicyError("A regular file path is required")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        with os.fdopen(file_fd, "rb") as stream:
            size = os.fstat(stream.fileno()).st_size
            if tail_bytes > 0 and size > max_bytes:
                head = stream.read(max(0, max_bytes - tail_bytes))
                stream.seek(max(0, size - tail_bytes))
                tail = stream.read(tail_bytes)
                data = head + b"\n...[truncated middle]...\n" + tail
                truncated = True
            else:
                raw = stream.read(max_bytes + 1)
                truncated = len(raw) > max_bytes
                data = raw[:max_bytes]
    finally:
        os.close(fd)
    meta = {
        "bytes": size,
        "captured_bytes": len(data),
        "truncated": truncated,
        "sha256": hashlib.sha256(data).hexdigest(),
        "sha256_scope": "captured-slice" if truncated else "complete-file",
    }
    return resolved, rel.as_posix(), data, meta


# ---------------------------------------------------------------------------
# 1. check_cluster_resources (read-only Slurm preflight + queue summary)
# ---------------------------------------------------------------------------

def check_cluster_resources(scheduler, partition: str | None = None, gpu_type: str | None = None) -> dict:
    """Read-only Slurm partition/GPU availability and pending queue summary."""
    if scheduler is None:
        raise PolicyError("No scheduler is configured in this runtime")
    preflight = scheduler.preflight_check(partition=partition, gpu_type=gpu_type)
    part = preflight.get("partition")
    if scheduler.mode == "mock":
        return {
            **preflight,
            "nodes_summary": [],
            "pending_jobs": None,
            "layer": "local-tool",
        }
    nodes_summary = []
    for obs in preflight.get("observations", []):
        argv = obs.get("argv") or []
        if argv and argv[0] == "sinfo" and obs.get("stdout"):
            for row in obs["stdout"].splitlines()[:20]:
                cols = [c.strip() for c in row.split("|")]
                if len(cols) >= 5:
                    nodes_summary.append({
                        "partition": cols[0],
                        "avail": cols[1],
                        "nodes": cols[2],
                        "state": cols[3],
                        "gres": cols[4],
                    })
    pending_jobs = None
    pending_gpu_requests = None
    warnings = list(preflight.get("warnings", []))
    if part:
        squeue_args = ["squeue", "--noheader", "-p", part, "-t", "PENDING", "-o", "%i|%t|%b"]
        try:
            proc = scheduler._run(squeue_args, timeout=15)
            if proc.returncode == 0:
                rows = [r.strip() for r in proc.stdout.splitlines() if r.strip()]
                pending_jobs = len(rows)
                if gpu_type:
                    needle = gpu_type.lower()
                    pending_gpu_requests = sum(
                        1 for r in rows if len(r.split("|")) >= 3 and needle in r.split("|")[2].lower()
                    )
            else:
                warnings.append(f"squeue pending summary exited with {proc.returncode}")
        except (OSError, subprocess.TimeoutExpired) as exc:
            warnings.append(f"squeue pending summary unavailable: {exc}")
    return {
        **preflight,
        "warnings": warnings,
        "nodes_summary": nodes_summary,
        "pending_jobs": pending_jobs,
        "pending_gpu_requests": pending_gpu_requests,
        "layer": "local-tool",
    }


# ---------------------------------------------------------------------------
# 2. calc — Strictly sandboxed AST-allowlisted deterministic calculator
# ---------------------------------------------------------------------------

_R_KJ_MOL_K = 0.00831446261815324
_R_KCAL_MOL_K = 0.00198720425864083
_KCAL_PER_KJ = 1.0 / 4.184
_KJ_PER_KCAL = 4.184
_MAX_CALC_EXPR_LEN = 1000
_MAX_AST_NODES = 120
_MAX_AST_DEPTH = 18
_MAX_SEQUENCE_LEN = 1000


def _ensure_number(value: Any, name: str = "value") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if math.isnan(value):
        raise ValueError(f"{name} must not be NaN")
    return float(value)


def _ensure_num_seq(seq: Any, name: str = "sequence") -> list[float]:
    if not isinstance(seq, (list, tuple)) or not seq or len(seq) > _MAX_SEQUENCE_LEN:
        raise ValueError(f"{name} must be a non-empty list of up to {_MAX_SEQUENCE_LEN} numbers")
    return [_ensure_number(x, name) for x in seq]


def _safe_exp(x: Any) -> float:
    val = _ensure_number(x, "x")
    if val > 700.0:
        raise ValueError("exp argument exceeds safe numeric bound (700)")
    return math.exp(val)


def _safe_log(x: Any, base: Any = None) -> float:
    val = _ensure_number(x, "x")
    if val <= 0:
        raise ValueError("log requires a positive argument")
    if base is None:
        return math.log(val)
    b = _ensure_number(base, "base")
    if b <= 0 or b == 1.0:
        raise ValueError("log base must be positive and not equal to 1")
    return math.log(val, b)


def _safe_log10(x: Any) -> float:
    val = _ensure_number(x, "x")
    if val <= 0:
        raise ValueError("log10 requires a positive argument")
    return math.log10(val)


def _safe_sqrt(x: Any) -> float:
    val = _ensure_number(x, "x")
    if val < 0:
        raise ValueError("sqrt requires a non-negative argument")
    return math.sqrt(val)


def _safe_std(xs: Any, ddof: int = 0) -> float:
    vals = _ensure_num_seq(xs, "xs")
    if isinstance(ddof, bool) or not isinstance(ddof, int) or ddof not in (0, 1):
        raise ValueError("ddof must be 0 or 1")
    if len(vals) <= ddof:
        raise ValueError("Insufficient observations for requested ddof")
    mu = sum(vals) / len(vals)
    return math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - ddof))


def _safe_percentile(xs: Any, q: Any) -> float:
    vals = sorted(_ensure_num_seq(xs, "xs"))
    pct = _ensure_number(q, "q")
    if not 0.0 <= pct <= 100.0:
        raise ValueError("percentile q must be between 0 and 100")
    if len(vals) == 1:
        return vals[0]
    pos = (pct / 100.0) * (len(vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return vals[lo]
    frac = pos - lo
    return vals[lo] + frac * (vals[hi] - vals[lo])


def _safe_pearson_r(xs: Any, ys: Any) -> float:
    vx = _ensure_num_seq(xs, "xs")
    vy = _ensure_num_seq(ys, "ys")
    if len(vx) != len(vy) or len(vx) < 2:
        raise ValueError("pearson_r requires two equal-length sequences with at least 2 elements")
    mx = sum(vx) / len(vx)
    my = sum(vy) / len(vy)
    dx = [a - mx for a in vx]
    dy = [b - my for b in vy]
    denom = math.sqrt(sum(a * a for a in dx) * sum(b * b for b in dy))
    if denom == 0.0:
        raise ValueError("pearson_r undefined for zero-variance input")
    return sum(a * b for a, b in zip(dx, dy)) / denom


def _safe_rmse(xs: Any, ys: Any) -> float:
    vx = _ensure_num_seq(xs, "xs")
    vy = _ensure_num_seq(ys, "ys")
    if len(vx) != len(vy):
        raise ValueError("rmse requires two equal-length sequences")
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(vx, vy)) / len(vx))


def _kbt_kj(temp_k: Any = 298.15) -> float:
    t = _ensure_number(temp_k, "temp_k")
    if t <= 0:
        raise ValueError("temp_k must be positive")
    return _R_KJ_MOL_K * t


def _kbt_kcal(temp_k: Any = 298.15) -> float:
    t = _ensure_number(temp_k, "temp_k")
    if t <= 0:
        raise ValueError("temp_k must be positive")
    return _R_KCAL_MOL_K * t


def _boltzmann_ratio(delta_g_kcal: Any, temp_k: Any = 298.15) -> float:
    dg = _ensure_number(delta_g_kcal, "delta_g_kcal")
    kbt = _kbt_kcal(temp_k)
    return _safe_exp(-dg / kbt)


def _conformal_quantile_index(n_cal: Any, alpha: Any) -> dict:
    if isinstance(n_cal, bool) or not isinstance(n_cal, int) or n_cal < 1 or n_cal > 10_000_000:
        raise ValueError("n_cal must be an integer >= 1")
    a = _ensure_number(alpha, "alpha")
    if not 0.0 < a < 1.0:
        raise ValueError("alpha must satisfy 0 < alpha < 1")
    # Compute exact rational ceiling where possible using Decimal-free rounding tolerance?
    # Guard IEEE-754 representation (e.g. 20 * (1 - 0.1) = 18.0) cleanly:
    raw = (n_cal + 1) * (1.0 - a)
    nearest = round(raw)
    k = nearest if abs(raw - nearest) <= 1e-12 else math.ceil(raw)
    if k > n_cal:
        return {
            "n_cal": n_cal,
            "alpha": a,
            "k": k,
            "index_0based": None,
            "unbounded": True,
            "threshold": "+inf",
        }
    return {
        "n_cal": n_cal,
        "alpha": a,
        "k": k,
        "index_0based": k - 1,
        "unbounded": False,
    }


def _safe_min(*args):
    if len(args) == 1 and isinstance(args[0], (list, tuple)):
        return min(_ensure_num_seq(args[0], "min"))
    if not args or len(args) > _MAX_SEQUENCE_LEN:
        raise ValueError("min requires 1..1000 arguments")
    return min(_ensure_number(a, "min") for a in args)


def _safe_max(*args):
    if len(args) == 1 and isinstance(args[0], (list, tuple)):
        return max(_ensure_num_seq(args[0], "max"))
    if not args or len(args) > _MAX_SEQUENCE_LEN:
        raise ValueError("max requires 1..1000 arguments")
    return max(_ensure_number(a, "max") for a in args)


def _safe_sum(xs: Any):
    return sum(_ensure_num_seq(xs, "sum"))


def _safe_round(x: Any, ndigits: int | None = None):
    val = _ensure_number(x, "x")
    if ndigits is None:
        return round(val)
    if isinstance(ndigits, bool) or not isinstance(ndigits, int) or not -12 <= ndigits <= 12:
        raise ValueError("ndigits must be an integer in -12..12")
    return round(val, ndigits)


_CALC_CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "R_KJ": _R_KJ_MOL_K,
    "R_KCAL": _R_KCAL_MOL_K,
    "T_STD": 298.15,
}

_CALC_FUNCTIONS: dict[str, Any] = {
    "sqrt": _safe_sqrt,
    "exp": _safe_exp,
    "log": _safe_log,
    "ln": lambda x: _safe_log(x),
    "log10": _safe_log10,
    "ceil": lambda x: math.ceil(_ensure_number(x, "x")),
    "floor": lambda x: math.floor(_ensure_number(x, "x")),
    "abs": lambda x: abs(_ensure_number(x, "x")),
    "round": _safe_round,
    "min": _safe_min,
    "max": _safe_max,
    "sum": _safe_sum,
    "mean": lambda xs: statistics.fmean(_ensure_num_seq(xs, "xs")),
    "std": _safe_std,
    "median": lambda xs: statistics.median(_ensure_num_seq(xs, "xs")),
    "percentile": _safe_percentile,
    "kj_to_kcal": lambda x: _ensure_number(x, "x") * _KCAL_PER_KJ,
    "kcal_to_kj": lambda x: _ensure_number(x, "x") * _KJ_PER_KCAL,
    "nm_to_angstrom": lambda x: _ensure_number(x, "x") * 10.0,
    "angstrom_to_nm": lambda x: _ensure_number(x, "x") / 10.0,
    "kbt_kj": _kbt_kj,
    "kbt_kcal": _kbt_kcal,
    "boltzmann_ratio": _boltzmann_ratio,
    "conformal_quantile_index": _conformal_quantile_index,
    "pearson_r": _safe_pearson_r,
    "rmse": _safe_rmse,
}

_ALLOWED_BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b,
    ast.Mod: lambda a, b: a % b,
}

_ALLOWED_CMPOPS = {
    ast.Eq: lambda a, b: a == b,
    ast.NotEq: lambda a, b: a != b,
    ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b,
    ast.GtE: lambda a, b: a >= b,
}


def _validate_variables(variables: dict | None) -> dict[str, Any]:
    if variables is None:
        return {}
    if not isinstance(variables, dict) or len(variables) > 32:
        raise ValueError("variables must be an object with at most 32 entries")
    cleaned: dict[str, Any] = {}
    for key, val in variables.items():
        if (not isinstance(key, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", key)
                or key.startswith("_") or key in _CALC_FUNCTIONS or key in _CALC_CONSTANTS):
            raise ValueError(f"Invalid or reserved variable name: {key!r}")
        if isinstance(val, bool):
            cleaned[key] = val
        elif isinstance(val, (int, float)):
            if not math.isfinite(val):
                raise ValueError(f"Variable {key} must be finite")
            cleaned[key] = val
        elif isinstance(val, list):
            cleaned[key] = _ensure_num_seq(val, key)
        else:
            raise ValueError(f"Variable {key} must be a finite number, boolean, or list of numbers")
    return cleaned


def _safe_pow(left: Any, right: Any) -> float | int:
    a = _ensure_number(left, "base")
    b = _ensure_number(right, "exponent")
    if abs(b) > 1000.0:
        raise ValueError("Exponent magnitude exceeds safe limit (1000)")
    if abs(a) > 1e6 and abs(b) > 50.0:
        raise ValueError("Power magnitude exceeds safe limit")
    if abs(a) > 1e100 and abs(b) > 3.0:
        raise ValueError("Power magnitude exceeds safe limit")
    if a == 0.0 and b < 0.0:
        raise ValueError("Division by zero in negative power")
    if a < 0.0 and not float(b).is_integer():
        raise ValueError("Fractional power of negative number is not supported")
    # Check log10 magnitude before evaluating integer powers that could OOM.
    if abs(a) > 1.0 and b > 0.0 and b * math.log10(abs(a)) > 300.0:
        raise ValueError("Power result exceeds safe numeric range (1e300)")
    res = a ** b
    if not math.isfinite(res):
        raise ValueError("Power result overflowed")
    if isinstance(left, int) and isinstance(right, int) and right >= 0 and res.is_integer():
        return int(res)
    return res


def _eval_ast(node: ast.AST, env: dict[str, Any], depth: int = 0) -> Any:
    if depth > _MAX_AST_DEPTH:
        raise ValueError("Expression nesting depth exceeds safe limit")
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body, env, depth + 1)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, bool)) or node.value is None:
            if isinstance(node.value, float) and not math.isfinite(node.value):
                raise ValueError("Non-finite constant is forbidden")
            return node.value
        raise ValueError("Only numeric, boolean, and null literals are allowed in calc")
    if isinstance(node, (ast.List, ast.Tuple)):
        if len(node.elts) > _MAX_SEQUENCE_LEN:
            raise ValueError(f"Sequence literal exceeds {_MAX_SEQUENCE_LEN} elements")
        return [_eval_ast(elt, env, depth + 1) for elt in node.elts]
    if isinstance(node, ast.Name):
        if not isinstance(node.ctx, ast.Load) or node.id.startswith("_"):
            raise ValueError(f"Disallowed identifier: {node.id}")
        if node.id in env:
            return env[node.id]
        if node.id in _CALC_CONSTANTS:
            return _CALC_CONSTANTS[node.id]
        raise ValueError(f"Unknown identifier: {node.id}")
    if isinstance(node, ast.UnaryOp):
        operand = _eval_ast(node.operand, env, depth + 1)
        if isinstance(node.op, ast.UAdd):
            return +_ensure_number(operand, "unary +")
        if isinstance(node.op, ast.USub):
            return -_ensure_number(operand, "unary -")
        if isinstance(node.op, ast.Not):
            return not bool(operand)
        raise ValueError("Unsupported unary operator")
    if isinstance(node, ast.BinOp):
        left = _eval_ast(node.left, env, depth + 1)
        right = _eval_ast(node.right, env, depth + 1)
        if isinstance(node.op, ast.Pow):
            return _safe_pow(left, right)
        op_fn = _ALLOWED_BINOPS.get(type(node.op))
        if op_fn is None:
            raise ValueError("Unsupported binary operator")
        a = _ensure_number(left, "left operand")
        b = _ensure_number(right, "right operand")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and b == 0.0:
            raise ValueError("Division by zero")
        res = op_fn(left if isinstance(left, int) and isinstance(right, int) and not isinstance(node.op, ast.Div) else a,
                    right if isinstance(left, int) and isinstance(right, int) and not isinstance(node.op, ast.Div) else b)
        if isinstance(res, float) and not math.isfinite(res):
            raise ValueError("Arithmetic result is not finite")
        return res
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            val = True
            for item in node.values:
                val = bool(_eval_ast(item, env, depth + 1))
                if not val:
                    return False
            return True
        if isinstance(node.op, ast.Or):
            for item in node.values:
                if bool(_eval_ast(item, env, depth + 1)):
                    return True
            return False
        raise ValueError("Unsupported boolean operator")
    if isinstance(node, ast.Compare):
        left = _eval_ast(node.left, env, depth + 1)
        for op, comp in zip(node.ops, node.comparators):
            fn = _ALLOWED_CMPOPS.get(type(op))
            if fn is None:
                raise ValueError("Unsupported comparison operator")
            right = _eval_ast(comp, env, depth + 1)
            if not fn(left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id.startswith("_"):
            raise ValueError("Only direct calls to whitelisted scientific functions are allowed")
        fn = _CALC_FUNCTIONS.get(node.func.id)
        if fn is None:
            raise ValueError(f"Unknown or disallowed function: {node.func.id}")
        args = [_eval_ast(arg, env, depth + 1) for arg in node.args]
        kwargs = {}
        for kw in node.keywords:
            if kw.arg is None or kw.arg.startswith("_"):
                raise ValueError("Keyword unpacking and private kwargs are forbidden")
            kwargs[kw.arg] = _eval_ast(kw.value, env, depth + 1)
        return fn(*args, **kwargs)
    raise ValueError(f"Disallowed expression syntax: {type(node).__name__}")


def _sanitize_calc_result(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            raise ValueError("Calculation produced NaN")
        if math.isinf(value):
            return "+inf" if value > 0 else "-inf"
        return value
    if isinstance(value, (int, bool, str)) or value is None:
        return value
    if isinstance(value, list):
        return [_sanitize_calc_result(x) for x in value[:_MAX_SEQUENCE_LEN]]
    if isinstance(value, dict):
        return {str(k): _sanitize_calc_result(v) for k, v in value.items()}
    raise ValueError("Unsupported calculation result type")


def calc(expression: str, variables: dict | None = None) -> dict:
    """Evaluate a deterministic scientific calculation using an AST-allowlisted sandbox."""
    if not isinstance(expression, str) or not expression.strip() or len(expression) > _MAX_CALC_EXPR_LEN:
        raise ValueError(f"expression must be a non-empty string of at most {_MAX_CALC_EXPR_LEN} characters")
    if "\x00" in expression:
        raise ValueError("Control characters are forbidden in expression")
    env = _validate_variables(variables)
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"Invalid expression syntax: {exc.msg}") from exc
    node_count = sum(1 for _ in ast.walk(tree))
    if node_count > _MAX_AST_NODES:
        raise ValueError(f"Expression exceeds {_MAX_AST_NODES} AST nodes")
    # Pre-screen forbidden constructs explicitly so error messages are clear.
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            raise ValueError("Attribute access is forbidden in calc")
        if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            raise ValueError("Lambdas and comprehensions are forbidden in calc")
        if isinstance(node, ast.Name) and (node.id.startswith("__") or node.id.endswith("__")):
            raise ValueError("Dunder identifiers are forbidden in calc")
    raw_result = _eval_ast(tree, env, depth=0)
    result = _sanitize_calc_result(raw_result)
    return {
        "status": "computed",
        "expression": expression.strip(),
        "result": result,
        "layer": "local-tool",
        "scope": "Deterministic sandboxed scientific calculation",
    }


# ---------------------------------------------------------------------------
# 3. inspect_structure — Compact PDB / mmCIF structural summary
# ---------------------------------------------------------------------------

_WATER_RESNAMES = frozenset({"HOH", "WAT", "TIP3", "TIP4", "SOL", "DOD"})


def _find_sequence_gaps(seq_ids: list[int]) -> list[list[int]]:
    if len(seq_ids) < 2:
        return []
    ordered = sorted(set(seq_ids))
    gaps = []
    for prev, curr in zip(ordered, ordered[1:]):
        if curr - prev > 1:
            gaps.append([prev + 1, curr - 1])
            if len(gaps) >= 10:
                break
    return gaps


def _parse_pdb_stdlib(text: str) -> dict:
    title_parts = []
    method = None
    resolution = None
    models = 0
    in_model = False
    first_model_done = False
    chains_res: dict[str, dict[tuple[int, str], str]] = {}
    hetero_counts: dict[str, int] = {}
    water_count = 0
    total_atoms = 0
    protein_atoms = 0
    hydrogen_count = 0
    altloc_count = 0
    seen_waters: set[tuple[str, int, str]] = set()
    seen_heteros: set[tuple[str, str, int, str]] = set()

    for line in text.splitlines():
        rec = line[:6].strip()
        if rec == "TITLE":
            title_parts.append(line[10:].strip())
        elif rec == "EXPDTA":
            method = (method + " " if method else "") + line[10:].strip()
        elif rec == "REMARK" and line.startswith("REMARK   2 RESOLUTION."):
            m = re.search(r"([0-9]+\.[0-9]+)\s+ANGSTROMS", line)
            if m:
                resolution = float(m.group(1))
        elif rec == "MODEL":
            models += 1
            in_model = True
        elif rec == "ENDMDL":
            if in_model:
                first_model_done = True
                in_model = False
        elif rec in ("ATOM", "HETATM"):
            if first_model_done:
                continue
            if len(line) < 54:
                continue
            total_atoms += 1
            atom_name = line[12:16].strip()
            altloc = line[16:17].strip()
            resname = line[17:20].strip()
            chain = line[21:22].strip() or "_"
            resseq_str = line[22:26].strip()
            icode = line[26:27].strip()
            elem = line[76:78].strip().upper() if len(line) >= 78 else ""
            if altloc:
                altloc_count += 1
            if elem in ("H", "D") or (not elem and atom_name.lstrip("0123456789").startswith("H")):
                hydrogen_count += 1
            try:
                resseq = int(resseq_str)
            except ValueError:
                continue
            if rec == "ATOM":
                protein_atoms += 1
                chains_res.setdefault(chain, {})[(resseq, icode)] = resname
            else:
                if resname in _WATER_RESNAMES:
                    wkey = (chain, resseq, icode)
                    if wkey not in seen_waters:
                        seen_waters.add(wkey)
                        water_count += 1
                else:
                    hkey = (chain, resname, resseq, icode)
                    if hkey not in seen_heteros:
                        seen_heteros.add(hkey)
                        hetero_counts[resname] = hetero_counts.get(resname, 0) + 1

    chains = []
    for cid in sorted(chains_res):
        seq_ids = [k[0] for k in chains_res[cid]]
        chains.append({
            "chain_id": cid,
            "residue_count": len(chains_res[cid]),
            "seq_min": min(seq_ids) if seq_ids else None,
            "seq_max": max(seq_ids) if seq_ids else None,
            "missing_internal_gaps": _find_sequence_gaps(seq_ids),
        })
    return {
        "header": {
            "title": " ".join(title_parts)[:240] or None,
            "method": method[:120] if method else None,
            "resolution_angstrom": resolution,
        },
        "model_count": max(1, models),
        "total_atoms": total_atoms,
        "protein_atoms": protein_atoms,
        "hydrogen_count": hydrogen_count,
        "water_count": water_count,
        "altloc_count": altloc_count,
        "chains": chains[:30],
        "heteroatoms": dict(sorted(hetero_counts.items())[:30]),
    }


def _parse_mmcif_with_biopython(text: str) -> dict:
    from Bio.PDB.MMCIF2Dict import MMCIF2Dict
    from Bio.PDB.MMCIFParser import MMCIFParser

    cif_dict = MMCIF2Dict(io.StringIO(text))
    title_raw = cif_dict.get("_struct.title")
    title = (title_raw[0] if isinstance(title_raw, list) and title_raw else str(title_raw or "")).strip() or None
    method_raw = cif_dict.get("_exptl.method")
    method = (method_raw[0] if isinstance(method_raw, list) and method_raw else str(method_raw or "")).strip() or None
    resolution = None
    for key in ("_refine.ls_d_res_high", "_em_3d_reconstruction.resolution"):
        val = cif_dict.get(key)
        if val:
            first = val[0] if isinstance(val, list) else val
            try:
                resolution = float(first)
                break
            except (TypeError, ValueError):
                pass

    parser = MMCIFParser(QUIET=True)
    structure = parser.get_structure("struct", io.StringIO(text))
    models = list(structure.get_models())
    first_model = models[0] if models else None
    chains = []
    hetero_counts: dict[str, int] = {}
    water_count = 0
    total_atoms = 0
    protein_atoms = 0
    hydrogen_count = 0
    altloc_count = 0

    if first_model is not None:
        for chain in first_model.get_chains():
            poly_seq_ids = []
            poly_count = 0
            for residue in chain.get_residues():
                hetflag, resseq, _icode = residue.id
                resname = residue.get_resname().strip()
                atoms = list(residue.get_atoms())
                total_atoms += len(atoms)
                for atom in atoms:
                    elem = (getattr(atom, "element", "") or "").strip().upper()
                    if elem in ("H", "D"):
                        hydrogen_count += 1
                    if atom.is_disordered():
                        altloc_count += len(atom.disordered_get_list())
                    elif atom.get_altloc().strip():
                        altloc_count += 1
                if hetflag == " ":
                    protein_atoms += len(atoms)
                    poly_count += 1
                    poly_seq_ids.append(int(resseq))
                elif hetflag == "W" or resname in _WATER_RESNAMES:
                    water_count += 1
                else:
                    hetero_counts[resname] = hetero_counts.get(resname, 0) + 1
            if poly_count:
                chains.append({
                    "chain_id": chain.id,
                    "residue_count": poly_count,
                    "seq_min": min(poly_seq_ids),
                    "seq_max": max(poly_seq_ids),
                    "missing_internal_gaps": _find_sequence_gaps(poly_seq_ids),
                })

    return {
        "header": {
            "title": title[:240] if title else None,
            "method": method[:120] if method else None,
            "resolution_angstrom": resolution,
        },
        "model_count": max(1, len(models)),
        "total_atoms": total_atoms,
        "protein_atoms": protein_atoms,
        "hydrogen_count": hydrogen_count,
        "water_count": water_count,
        "altloc_count": altloc_count,
        "chains": chains[:30],
        "heteroatoms": dict(sorted(hetero_counts.items())[:30]),
    }


def _parse_mmcif_stdlib(text: str) -> dict:
    """Minimal stdlib fallback for simple mmCIF _atom_site loops."""
    title = None
    resolution = None
    headers: list[str] = []
    in_atom_loop = False
    chains_res: dict[str, set[int]] = {}
    hetero_counts: dict[str, int] = {}
    water_count = 0
    total_atoms = 0
    protein_atoms = 0
    hydrogen_count = 0
    altloc_count = 0

    lines = text.splitlines()
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped.startswith("_struct.title "):
            title = stripped.split(None, 1)[1].strip("'\"")
        elif stripped.startswith("_refine.ls_d_res_high "):
            try:
                resolution = float(stripped.split(None, 1)[1])
            except ValueError:
                pass
        elif stripped == "loop_":
            headers = []
            j = i + 1
            while j < len(lines) and lines[j].strip().startswith("_"):
                headers.append(lines[j].strip())
                j += 1
            if any(h.startswith("_atom_site.") for h in headers):
                idx_map = {h: idx for idx, h in enumerate(headers)}
                i = j
                in_atom_loop = True
                while i < len(lines):
                    row_line = lines[i].strip()
                    if not row_line or row_line.startswith("#") or row_line.startswith("_") or row_line == "loop_":
                        in_atom_loop = False
                        i -= 1
                        break
                    cols = row_line.split()
                    if len(cols) >= len(headers):
                        total_atoms += 1
                        group = cols[idx_map.get("_atom_site.group_PDB", 0)]
                        elem = cols[idx_map["_atom_site.type_symbol"]].upper() if "_atom_site.type_symbol" in idx_map else ""
                        alt = cols[idx_map["_atom_site.label_alt_id"]] if "_atom_site.label_alt_id" in idx_map else "."
                        resname = cols[idx_map["_atom_site.label_comp_id"]] if "_atom_site.label_comp_id" in idx_map else ""
                        chain = cols[idx_map.get("_atom_site.auth_asym_id", idx_map.get("_atom_site.label_asym_id", 0))]
                        seq_key = "_atom_site.auth_seq_id" if "_atom_site.auth_seq_id" in idx_map else "_atom_site.label_seq_id"
                        seq_raw = cols[idx_map[seq_key]] if seq_key in idx_map else ""
                        if elem in ("H", "D"):
                            hydrogen_count += 1
                        if alt not in (".", "?", ""):
                            altloc_count += 1
                        if group == "ATOM":
                            protein_atoms += 1
                            if seq_raw.lstrip("-").isdigit():
                                chains_res.setdefault(chain, set()).add(int(seq_raw))
                        elif resname in _WATER_RESNAMES:
                            water_count += 1
                        elif resname:
                            hetero_counts[resname] = hetero_counts.get(resname, 0) + 1
                    i += 1
        i += 1

    chains = [
        {
            "chain_id": cid,
            "residue_count": len(seqs),
            "seq_min": min(seqs),
            "seq_max": max(seqs),
            "missing_internal_gaps": _find_sequence_gaps(list(seqs)),
        }
        for cid, seqs in sorted(chains_res.items())
    ]
    return {
        "header": {"title": title, "method": None, "resolution_angstrom": resolution},
        "model_count": 1,
        "total_atoms": total_atoms,
        "protein_atoms": protein_atoms,
        "hydrogen_count": hydrogen_count,
        "water_count": water_count,
        "altloc_count": altloc_count,
        "chains": chains[:30],
        "heteroatoms": dict(sorted(hetero_counts.items())[:30]),
    }


def inspect_structure(policy, path: str) -> dict:
    """Parse a PDB or mmCIF structure inside readable_roots into a compact JSON summary."""
    resolved, rel_path, data, meta = _read_bounded_nofollow(policy, path, max_bytes=20 * 1024 * 1024)
    if b"\x00" in data[:4096]:
        raise ValueError("Structure file appears to be binary; supply plain-text .pdb, .cif, or .mmcif")
    suffix = resolved.suffix.lower()
    text = data.decode("utf-8", errors="replace")
    if suffix in (".cif", ".mmcif") or (suffix not in (".pdb", ".ent") and "_atom_site." in text[:40000]):
        fmt = "mmcif"
        try:
            summary = _parse_mmcif_with_biopython(text)
        except Exception:
            summary = _parse_mmcif_stdlib(text)
    elif suffix in (".pdb", ".ent") or any(line.startswith(("ATOM  ", "HETATM")) for line in text.splitlines()[:200]):
        fmt = "pdb"
        summary = _parse_pdb_stdlib(text)
    else:
        raise ValueError("Unsupported structure format; expected .pdb, .ent, .cif, or .mmcif")

    qc_flags = []
    if summary["total_atoms"] == 0:
        qc_flags.append("no_atoms_parsed")
    if summary["protein_atoms"] > 0 and summary["hydrogen_count"] == 0:
        qc_flags.append("no_hydrogens_detected")
    if any(ch["missing_internal_gaps"] for ch in summary["chains"]):
        qc_flags.append("internal_sequence_gaps")
    if summary["altloc_count"] > 0:
        qc_flags.append("altlocs_present")
    if summary["model_count"] > 1:
        qc_flags.append("multiple_models")
    if meta["truncated"]:
        qc_flags.append("file_truncated_at_read_limit")

    return {
        "status": "inspected",
        "path": rel_path,
        "format": fmt,
        **meta,
        **summary,
        "qc_flags": qc_flags,
        "layer": "local-tool",
        "scientific_status": "unestablished",
    }


# ---------------------------------------------------------------------------
# 4. inspect_md_log — Auto-detecting GROMACS / Amber / OpenMM log parser
# ---------------------------------------------------------------------------

def _numeric_stats(values: list[float]) -> dict | None:
    if not values:
        return None
    return {
        "count": len(values),
        "first": values[0],
        "last": values[-1],
        "min": min(values),
        "max": max(values),
        "mean": round(statistics.fmean(values), 4),
    }


def _collect_log_issues(lines: list[str]) -> tuple[dict[str, int], list[str]]:
    counts = {"lincs_warning": 0, "nan": 0, "fatal": 0, "error": 0}
    snippets: list[str] = []
    for idx, line in enumerate(lines, 1):
        low = line.lower()
        matched = False
        if "lincs warning" in low or "lincs:" in low:
            counts["lincs_warning"] += 1
            matched = True
        if re.search(r"\b(?:nan|-nan|\+nan|inf|-inf)\b", low) or "********" in line:
            counts["nan"] += 1
            matched = True
        if "fatal error" in low or "segmentation fault" in low:
            counts["fatal"] += 1
            matched = True
        elif re.search(r"\berror\b", low) and "0 errors" not in low and "no error" not in low:
            counts["error"] += 1
            matched = True
        if matched and len(snippets) < 3:
            snippets.append(f"L{idx}: {line.strip()[:220]}")
    return counts, snippets


def inspect_md_log(policy, path: str) -> dict:
    """Inspect a GROMACS .log, Amber .out/.mdout, or OpenMM log/CSV inside readable_roots."""
    _resolved, rel_path, data, meta = _read_bounded_nofollow(
        policy, path, max_bytes=2 * 1024 * 1024, tail_bytes=512 * 1024
    )
    if b"\x00" in data[:4096]:
        raise ValueError("MD log file appears to be binary")
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    issue_counts, issue_snippets = _collect_log_issues(lines)

    engine = "unknown"
    version = None
    gpu_offload = False
    steps: list[int] = []
    times_ps: list[float] = []
    potentials: list[float] = []
    temps: list[float] = []
    ns_per_day = None
    wall_seconds = None

    if "GROMACS" in text[:8000] or "gmx mdrun" in text[:8000]:
        engine = "gromacs"
        m_ver = re.search(r"GROMACS version:\s*([^\n]+)", text[:8000])
        if m_ver:
            version = m_ver.group(1).strip()
        gpu_offload = bool(re.search(r"GPU selected|nonbonded[^\n]*on GPU|bonded[^\n]*on GPU|Using \d+ CUDA", text, re.I))
        for idx, line in enumerate(lines):
            if re.match(r"^\s*Step\s+Time\s*$", line) and idx + 1 < len(lines):
                cols = lines[idx + 1].split()
                if len(cols) >= 2:
                    try:
                        steps.append(int(cols[0]))
                        times_ps.append(float(cols[1]))
                    except ValueError:
                        pass
            elif "Potential" in line and idx + 1 < len(lines):
                headers = re.findall(r"[A-Za-z0-9()./_-]+(?:\s+[A-Za-z0-9()._-]+)?", line)
                # GROMACS prints fixed-width 15-char columns in Energies blocks.
                if "Energies" not in line:
                    vals_line = lines[idx + 1]
                    num_tokens = re.findall(r"[-+]?[0-9]+\.[0-9]+(?:[eE][-+]?[0-9]+)?", vals_line)
                    # Find column index by scanning 15-char chunks if aligned.
                    col_names = [line[c:c + 15].strip() for c in range(0, len(line), 15) if line[c:c + 15].strip()]
                    if len(col_names) == len(num_tokens):
                        for cname, tok in zip(col_names, num_tokens):
                            if cname == "Potential":
                                potentials.append(float(tok))
                            elif cname == "Temperature":
                                temps.append(float(tok))
            elif line.startswith("Performance:"):
                cols = line.split()
                if len(cols) >= 2:
                    try:
                        ns_per_day = float(cols[1])
                    except ValueError:
                        pass
            elif line.strip().startswith("Time:"):
                cols = line.split()
                if len(cols) >= 3:
                    try:
                        wall_seconds = float(cols[2])
                    except ValueError:
                        pass
    elif "AMBER" in text[:8000] or "NSTEP =" in text[:16000]:
        engine = "amber"
        m_ver = re.search(r"(Amber\s+[0-9.]+[^\n]*|PMEMD[^\n]*|SANDER[^\n]*)", text[:8000], re.I)
        if m_ver:
            version = m_ver.group(1).strip()
        gpu_offload = bool(re.search(r"CUDA|GPU\s+ID|NVIDIA", text[:16000], re.I))
        for line in lines:
            m_step = re.search(r"NSTEP\s*=\s*([0-9]+)\s+TIME\(PS\)\s*=\s*([-+]?[0-9.]+)\s+TEMP\(K\)\s*=\s*([-+]?[0-9.]+)", line)
            if m_step:
                steps.append(int(m_step.group(1)))
                times_ps.append(float(m_step.group(2)))
                temps.append(float(m_step.group(3)))
            m_ep = re.search(r"EPtot\s*=\s*([-+]?[0-9.]+)", line)
            if m_ep:
                potentials.append(float(m_ep.group(1)))
            m_ns = re.search(r"ns/day\s*=\s*([0-9.]+)", line, re.I)
            if m_ns:
                ns_per_day = float(m_ns.group(1))
            m_wt = re.search(r"Total wall time:\s*([0-9.]+)\s*seconds", line, re.I)
            if m_wt:
                wall_seconds = float(m_wt.group(1))
    elif lines and ("OpenMM" in text[:4000] or (lines[0].startswith("#") and ("Potential Energy" in lines[0] or "Step" in lines[0]))):
        engine = "openmm"
        m_ver = re.search(r"OpenMM\s*([0-9.]+)", text[:4000])
        if m_ver:
            version = m_ver.group(1)
        gpu_offload = bool(re.search(r"\b(?:CUDA|OpenCL)\b", text[:4000]))
        header_idx = next((i for i, l in enumerate(lines[:20]) if "Step" in l and ("," in l or "\t" in l)), None)
        if header_idx is not None:
            raw_hdr = lines[header_idx].lstrip("#").strip()
            delim = "\t" if "\t" in raw_hdr else ","
            cols = [c.strip().strip('"') for c in raw_hdr.split(delim)]
            step_col = next((i for i, c in enumerate(cols) if "step" in c.lower()), None)
            time_col = next((i for i, c in enumerate(cols) if "time" in c.lower()), None)
            pe_col = next((i for i, c in enumerate(cols) if "potential" in c.lower()), None)
            temp_col = next((i for i, c in enumerate(cols) if "temp" in c.lower()), None)
            spd_col = next((i for i, c in enumerate(cols) if "speed" in c.lower() or "ns/day" in c.lower()), None)
            for row in lines[header_idx + 1:]:
                if not row.strip() or row.startswith("#"):
                    continue
                parts = [p.strip() for p in row.split(delim)]
                if step_col is not None and step_col < len(parts):
                    try:
                        steps.append(int(float(parts[step_col])))
                    except ValueError:
                        pass
                if time_col is not None and time_col < len(parts):
                    try:
                        times_ps.append(float(parts[time_col]))
                    except ValueError:
                        pass
                if pe_col is not None and pe_col < len(parts):
                    try:
                        v = float(parts[pe_col])
                        if math.isfinite(v):
                            potentials.append(v)
                    except ValueError:
                        pass
                if temp_col is not None and temp_col < len(parts):
                    try:
                        v = float(parts[temp_col])
                        if math.isfinite(v):
                            temps.append(v)
                    except ValueError:
                        pass
                if spd_col is not None and spd_col < len(parts):
                    try:
                        v = float(parts[spd_col])
                        if math.isfinite(v):
                            ns_per_day = v
                    except ValueError:
                        pass

    return {
        "status": "inspected",
        "path": rel_path,
        **meta,
        "engine": engine,
        "version": version,
        "gpu_offload_detected": gpu_offload,
        "step_range": [min(steps), max(steps)] if steps else None,
        "time_ps_range": [min(times_ps), max(times_ps)] if times_ps else None,
        "issue_counts": issue_counts,
        "issue_snippets": issue_snippets,
        "energy_summary": _numeric_stats(potentials),
        "temperature_summary": _numeric_stats(temps),
        "performance": {"ns_per_day": ns_per_day, "wall_seconds": wall_seconds},
        "layer": "local-tool",
        "scientific_status": "unestablished",
    }


# ---------------------------------------------------------------------------
# 5. inspect_table & inspect_fasta
# ---------------------------------------------------------------------------

def inspect_table(policy, path: str, max_rows: int = 5) -> dict:
    """Summarize a CSV, TSV, or PSV tabular file inside policy.readable_roots."""
    if isinstance(max_rows, bool) or not isinstance(max_rows, int) or not 1 <= max_rows <= 20:
        raise ValueError("max_rows must be an integer between 1 and 20")
    resolved, rel_path, data, meta = _read_bounded_nofollow(policy, path, max_bytes=4 * 1024 * 1024)
    if b"\x00" in data[:4096]:
        raise ValueError("Tabular file appears to be binary")
    text = data.decode("utf-8", errors="replace")
    suffix = resolved.suffix.lower()
    first_line = next((l for l in text.splitlines() if l.strip()), "")
    if suffix == ".tsv":
        delim = "\t"
    elif suffix == ".psv":
        delim = "|"
    elif suffix == ".csv":
        delim = ","
    else:
        counts = {d: first_line.count(d) for d in ("\t", "|", ",")}
        delim = max(counts, key=counts.get) if any(counts.values()) else ","

    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows_iter = iter(reader)
    try:
        columns = [c.strip() for c in next(rows_iter)]
    except StopIteration:
        return {
            "status": "inspected", "path": rel_path, **meta,
            "delimiter": delim, "columns": [], "row_count": 0,
            "nan_inf_counts": {}, "numeric_summary": {}, "head": [],
            "layer": "local-tool", "scientific_status": "unestablished",
        }
    col_count = len(columns)
    nan_inf_counts: dict[str, int] = {}
    numeric_cols: dict[str, list[float]] = {col: [] for col in columns[:30]}
    head: list[dict[str, str]] = []
    row_count = 0
    max_scan_rows = 50_000
    truncated_rows = False

    for raw_row in rows_iter:
        if not raw_row:
            continue
        row_count += 1
        if row_count > max_scan_rows:
            truncated_rows = True
            row_count -= 1
            break
        padded = raw_row + [""] * max(0, col_count - len(raw_row))
        if len(head) < max_rows:
            head.append({columns[i]: padded[i][:200] for i in range(min(col_count, 30))})
        for i in range(min(col_count, 30)):
            col = columns[i]
            cell = padded[i].strip()
            low = cell.lower()
            if cell == "" or low in ("na", "n/a", "nan", "null", "none", "inf", "-inf", "+inf"):
                nan_inf_counts[col] = nan_inf_counts.get(col, 0) + 1
                continue
            try:
                num = float(cell)
            except ValueError:
                continue
            if not math.isfinite(num):
                nan_inf_counts[col] = nan_inf_counts.get(col, 0) + 1
            else:
                numeric_cols[col].append(num)

    numeric_summary = {}
    for col, vals in numeric_cols.items():
        if vals:
            numeric_summary[col] = {
                "count": len(vals),
                "min": min(vals),
                "median": statistics.median(vals),
                "max": max(vals),
            }

    return {
        "status": "inspected",
        "path": rel_path,
        **meta,
        "delimiter": delim,
        "columns": columns[:50],
        "column_count": col_count,
        "row_count": row_count,
        "truncated_rows": truncated_rows or meta["truncated"],
        "nan_inf_counts": nan_inf_counts,
        "numeric_summary": numeric_summary,
        "head": head,
        "layer": "local-tool",
        "scientific_status": "unestablished",
    }


_STANDARD_RESIDUES = frozenset("ACDEFGHIKLMNPQRSTVWYXU")


def inspect_fasta(policy, path: str) -> dict:
    """Summarize a FASTA/MSA file (.fasta/.fa/.faa/.a3m) inside policy.readable_roots."""
    _resolved, rel_path, data, meta = _read_bounded_nofollow(policy, path, max_bytes=4 * 1024 * 1024)
    if b"\x00" in data[:4096]:
        raise ValueError("FASTA file appears to be binary")
    text = data.decode("utf-8", errors="replace")
    seq_ids: list[str] = []
    lengths: list[int] = []
    total_chars = 0
    gap_chars = 0
    non_standard: dict[str, int] = {}
    current_len = 0
    in_seq = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if in_seq:
                lengths.append(current_len)
            in_seq = True
            current_len = 0
            header = line[1:].strip().split()[0][:120] if line[1:].strip() else "(unnamed)"
            if len(seq_ids) < 5:
                seq_ids.append(header)
        elif in_seq:
            for ch in line:
                if ch in "-.":
                    gap_chars += 1
                    total_chars += 1
                elif ch.isalpha():
                    current_len += 1
                    total_chars += 1
                    up = ch.upper()
                    if up not in _STANDARD_RESIDUES:
                        non_standard[up] = non_standard.get(up, 0) + 1
    if in_seq:
        lengths.append(current_len)

    return {
        "status": "inspected",
        "path": rel_path,
        **meta,
        "sequence_count": len(lengths),
        "length_stats": {
            "min": min(lengths),
            "median": statistics.median(lengths),
            "max": max(lengths),
        } if lengths else None,
        "gap_fraction": round(gap_chars / total_chars, 6) if total_chars else 0.0,
        "non_standard_residue_counts": dict(sorted(non_standard.items())),
        "first_ids": seq_ids,
        "layer": "local-tool",
        "scientific_status": "unestablished",
    }


# ---------------------------------------------------------------------------
# 6. fetch_bio_record — Single opt-in read-only public bio-API lookup tool
# ---------------------------------------------------------------------------

_KINOME_ACC_RE = re.compile(r"^[A-Za-z0-9]{4,16}(?:-[0-9]{1,3})?$")
_KINOME_SITE_RE = re.compile(r"^(?:p(?=(?:ser|thr|tyr|[sty])[0-9]))?([a-z]{1,3})?([1-9][0-9]{0,5})$", re.I)
_KINOME_TIERS = {
    "low": "low",
    "medium": "medium",
    "high": "high",
    "very_high": "very high",
    "very-high": "very high",
    "veryhigh": "very high",
}


def _resolve_alphafold_kinome_request(ident: str) -> tuple[str, int, dict[str, Any]]:
    """Build a bounded AlphaFold Kinome AFDB API URL, raw byte cap, and query metadata.

    Supported identifier forms:
      - ``ACC:POS`` or ``ACC:T775`` / ``ACC?residue=775`` -> single-site ``?residue=POS`` (~95 KB)
      - ``ACC`` or ``ACC:high`` / ``ACC:very_high`` -> protein sites filtered by ``?confidence_threshold=``
      - ``kinase:ACC`` or ``kinase:ACC:high`` -> top-10 substrate proteins via ``api/kinase-substrates/``
    """
    normalized = ident.strip()
    if "?" in normalized:
        base_id, qs = normalized.split("?", 1)
        params = urllib.parse.parse_qs(qs, strict_parsing=False)
        if "residue" in params and params["residue"]:
            normalized = f"{base_id.strip()}:{params['residue'][0].strip()}"
        elif "confidence_threshold" in params and params["confidence_threshold"]:
            tier_val = params["confidence_threshold"][0].strip().replace(" ", "_")
            normalized = f"{base_id.strip()}:{tier_val}"
        else:
            raise ValueError(
                f"Unsupported alphafold_kinome query string in {ident!r}; use ACC, ACC:T775 (or ACC:775), "
                "ACC:high, ACC:very_high, or kinase:ACC[:high]"
            )
    parts = normalized.split(":")
    if len(parts) > 3:
        raise ValueError(
            "alphafold_kinome identifier must be ACC, ACC:POS (e.g. O00267:775 or O00267:T775), "
            "ACC:tier (high/very_high/medium/low), or kinase:ACC[:tier]"
        )
    if parts[0].lower() == "kinase":
        if len(parts) < 2 or not _KINOME_ACC_RE.fullmatch(parts[1]):
            raise ValueError("alphafold_kinome kinase query requires kinase:<UNIPROT_ACC>[:tier]")
        acc = parts[1].upper()
        tier_raw = parts[2].lower() if len(parts) == 3 else "high"
        if tier_raw not in _KINOME_TIERS:
            raise ValueError(f"Unsupported alphafold_kinome tier {tier_raw!r}; use low, medium, high, or very_high")
        tier_q = urllib.parse.quote(_KINOME_TIERS[tier_raw], safe="")
        url = f"https://alphafold.ebi.ac.uk/api/kinase-substrates/{urllib.parse.quote(acc, safe='')}?limit=10&confidence_threshold={tier_q}"
        return url, 512_000, {"acc": acc, "requested_residue": None, "fallback_url": None}

    acc = parts[0].upper()
    if not _KINOME_ACC_RE.fullmatch(acc):
        raise ValueError(f"Invalid UniProt accession {parts[0]!r} for alphafold_kinome")
    if len(parts) == 1:
        acc_q = urllib.parse.quote(acc, safe="")
        url = f"https://alphafold.ebi.ac.uk/api/kinase-annotations/{acc_q}?confidence_threshold=high"
        fallback_url = f"https://alphafold.ebi.ac.uk/api/kinase-annotations/{acc_q}?confidence_threshold=very%20high"
        return url, 4_000_000, {"acc": acc, "requested_residue": None, "fallback_url": fallback_url}
    if len(parts) == 2:
        qualifier = parts[1].strip()
        qlow = qualifier.lower()
        if qlow in _KINOME_TIERS:
            tier_q = urllib.parse.quote(_KINOME_TIERS[qlow], safe="")
            url = f"https://alphafold.ebi.ac.uk/api/kinase-annotations/{urllib.parse.quote(acc, safe='')}?confidence_threshold={tier_q}"
            return url, 4_000_000, {"acc": acc, "requested_residue": None, "fallback_url": None}
        sm = _KINOME_SITE_RE.fullmatch(qualifier)
        if sm:
            res_tok = (sm.group(1) or "").upper()
            pos = int(sm.group(2))
            if res_tok in ("Y", "TYR"):
                raise ValueError("AlphaFold Kinome covers Ser/Thr (pSer/pThr) phosphosites only, not tyrosine (pTyr)")
            if res_tok and res_tok not in ("S", "SER", "T", "THR"):
                raise ValueError(f"AlphaFold Kinome residue must be Ser/Thr (S/T), got {res_tok!r}")
            req_res = "S" if res_tok in ("S", "SER") else ("T" if res_tok in ("T", "THR") else None)
            url = f"https://alphafold.ebi.ac.uk/api/kinase-annotations/{urllib.parse.quote(acc, safe='')}?residue={pos}"
            return url, 512_000, {"acc": acc, "requested_residue": req_res, "requested_pos": pos, "fallback_url": None}
    raise ValueError(
        f"Identifier {ident!r} is not a valid alphafold_kinome query; use ACC, ACC:POS (e.g. O00267:T775), "
        "ACC:high, ACC:very_high, or kinase:ACC[:high]"
    )


_BIO_API_SOURCES: dict[str, dict[str, Any]] = {
    "alphafold_db": {
        "host": "alphafold.ebi.ac.uk",
        "id_re": re.compile(r"^[A-Za-z0-9_-]{4,24}$"),
        "url": lambda i: f"https://alphafold.ebi.ac.uk/api/prediction/{urllib.parse.quote(i, safe='')}",
    },
    "alphafold_kinome": {
        "host": "alphafold.ebi.ac.uk",
        "id_re": re.compile(r"^[A-Za-z0-9:_.?=% -]{4,72}$"),
        "resolve": _resolve_alphafold_kinome_request,
    },
    "alphamissense": {
        "host": "alphafold.ebi.ac.uk",
        "id_re": re.compile(r"^[A-Za-z0-9_-]{4,24}$"),
        "url": lambda i: f"https://alphafold.ebi.ac.uk/api/prediction/{urllib.parse.quote(i, safe='')}",
    },
    "pdb": {
        "host": "data.rcsb.org",
        "id_re": re.compile(r"^[A-Za-z0-9]{4,12}$"),
        "url": lambda i: f"https://data.rcsb.org/rest/v1/core/entry/{urllib.parse.quote(i.upper(), safe='')}",
    },
    "uniprot": {
        "host": "rest.uniprot.org",
        "id_re": re.compile(r"^[A-Za-z0-9_-]{4,24}$"),
        "url": lambda i: f"https://rest.uniprot.org/uniprotkb/{urllib.parse.quote(i, safe='')}.json",
    },
    "pubchem": {
        "host": "pubchem.ncbi.nlm.nih.gov",
        "id_re": re.compile(r"^[1-9][0-9]{0,12}$"),
        "url": lambda i: f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{i}/property/MolecularFormula,MolecularWeight,CanonicalSMILES,InChIKey,IUPACName/JSON",
    },
    "chembl": {
        "host": "www.ebi.ac.uk",
        "id_re": re.compile(r"^CHEMBL[0-9]{1,12}$", re.I),
        "url": lambda i: f"https://www.ebi.ac.uk/chembl/api/data/molecule/{urllib.parse.quote(i.upper(), safe='')}.json",
    },
    "clinvar": {
        "host": "eutils.ncbi.nlm.nih.gov",
        "id_re": re.compile(r"^[1-9][0-9]{0,12}$"),
        "url": lambda i: f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=clinvar&id={i}&retmode=json",
    },
    "gnomad": {
        "host": "myvariant.info",
        "id_re": re.compile(r"^[A-Za-z0-9:._>-]{3,80}$"),
        "url": lambda i: f"https://myvariant.info/v1/variant/{urllib.parse.quote(i, safe='')}?fields=gnomad_exome,gnomad_genome,clinvar,dbsnp",
    },
    "ensembl": {
        "host": "rest.ensembl.org",
        "id_re": re.compile(r"^ENS[A-Z0-9]{6,24}$", re.I),
        "url": lambda i: f"https://rest.ensembl.org/lookup/id/{urllib.parse.quote(i.upper(), safe='')}?content-type=application/json",
    },
    "string": {
        "host": "string-db.org",
        "id_re": re.compile(r"^[A-Za-z0-9._-]{2,48}$"),
        "url": lambda i: f"https://string-db.org/api/json/get_string_ids?identifiers={urllib.parse.quote(i, safe='')}",
    },
    "reactome": {
        "host": "reactome.org",
        "id_re": re.compile(r"^R-[A-Z]{3}-[0-9]{1,12}$", re.I),
        "url": lambda i: f"https://reactome.org/ContentService/data/query/{urllib.parse.quote(i.upper(), safe='')}",
    },
    "openalex": {
        "host": "api.openalex.org",
        "id_re": re.compile(r"^W[0-9]{4,16}$", re.I),
        "url": lambda i: f"https://api.openalex.org/works/{urllib.parse.quote(i.upper(), safe='')}",
    },
    "pubmed": {
        "host": "eutils.ncbi.nlm.nih.gov",
        "id_re": re.compile(r"^[1-9][0-9]{0,12}$"),
        "url": lambda i: f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={i}&retmode=json",
    },
    "doi": {
        "host": "api.crossref.org",
        "id_re": re.compile(r"^10\.[0-9]{4,9}/[A-Za-z0-9._;()/-]{1,120}$"),
        "url": lambda i: f"https://api.crossref.org/works/{urllib.parse.quote(i, safe='')}",
    },
}

BIO_API_SOURCES = tuple(sorted(_BIO_API_SOURCES))


def _compact_bio_payload(source: str, payload: Any) -> Any:
    """Extract compact, high-signal metadata fields without dumping multi-megabyte JSON."""
    if source == "alphafold_kinome" and isinstance(payload, dict):
        results = payload.get("results")
        if not isinstance(results, list):
            return {"results": [], "license": "CC BY-NC 4.0 (https://alphafold.ebi.ac.uk/terms); Ser/Thr phosphosites only"}
        if results and isinstance(results[0], dict) and "sites" in results[0]:
            substrates = []
            for item in results[:10]:
                if not isinstance(item, dict):
                    continue
                raw_sites = sorted(
                    (s for s in (item.get("sites") or []) if isinstance(s, dict)),
                    key=lambda s: (-float(s.get("kinase_score", 0.0)), -float(s.get("site_prediction_confidence", 0.0))),
                )
                substrates.append({
                    "substrate_accession": item.get("substrate_accession"),
                    "substrate_description": item.get("substrate_description"),
                    "is_afdb_entry": item.get("is_afdb_entry"),
                    "top_sites": [
                        {
                            "site_1idx": f"{s.get('residue', '?')}{s.get('residue_number', '?')}",
                            "kinase_score": s.get("kinase_score"),
                            "etd10": round(float(s["site_prediction_confidence"]), 3)
                            if isinstance(s.get("site_prediction_confidence"), (int, float)) else None,
                            "confidence_tier": s.get("confidence_classification"),
                        }
                        for s in raw_sites[:5]
                    ],
                })
            return {
                "query_mode": "kinase_substrates",
                "total_proteins": payload.get("total"),
                "returned_proteins": len(substrates),
                "substrates": substrates,
                "license": "CC BY-NC 4.0 (https://alphafold.ebi.ac.uk/terms); Ser/Thr phosphosites only",
            }
        ranked_sites = sorted(
            (r for r in results if isinstance(r, dict)),
            key=lambda r: -float(r.get("site_prediction_confidence", 0.0)),
        )
        single_site = len(ranked_sites) == 1
        top_k_kinases = 10 if single_site else 5
        sub_desc = next((r.get("substrate_description") for r in ranked_sites if r.get("substrate_description")), None)
        compact_sites = []
        for entry in ranked_sites[:20]:
            kinases = sorted(
                (k for k in (entry.get("kinases") or []) if isinstance(k, dict)),
                key=lambda k: -float(k.get("score", 0.0)),
            )
            etd = entry.get("site_prediction_confidence")
            compact_sites.append({
                "substrate_accession": entry.get("substrate_accession"),
                "site_1idx": f"{entry.get('unp_residue_name', '?')}{entry.get('unp_residue_number', '?')}",
                "pos_1idx": entry.get("unp_residue_number"),
                "etd10": round(float(etd), 3) if isinstance(etd, (int, float)) else None,
                "confidence_tier": entry.get("confidence_classification"),
                "p_top1": kinases[0].get("score") if kinases else None,
                "p_top2": kinases[1].get("score") if len(kinases) >= 2 else None,
                "top_kinases": [
                    {
                        "rank": idx,
                        "kinase_accession": k.get("kinase_accession"),
                        "kinase_name": k.get("kinase_name"),
                        "kinase_family": k.get("kinase_family"),
                        "kinase_group": k.get("kinase_group"),
                        "score": k.get("score"),
                    }
                    for idx, k in enumerate(kinases[:top_k_kinases], start=1)
                ],
            })
        return {
            "query_mode": "site" if single_site else "protein_sites",
            "substrate_description": sub_desc,
            "total_sites_in_response": len(ranked_sites),
            "returned_sites": len(compact_sites),
            "sites": compact_sites,
            "license": "CC BY-NC 4.0 (https://alphafold.ebi.ac.uk/terms); Ser/Thr phosphosites only",
        }
    if source in ("alphafold_db", "alphamissense") and isinstance(payload, list) and payload:
        first = payload[0] if isinstance(payload[0], dict) else {}
        keys = ("entryId", "uniprotAccession", "uniprotId", "gene", "organismScientificName",
                "globalMetricValue", "latestVersion", "pdbUrl", "cifUrl", "paeDocUrl",
                "amAnnotationsUrl", "amAnnotationsHg38Url")
        return {k: first[k] for k in keys if k in first}
    if source == "pdb" and isinstance(payload, dict):
        return {
            "id": payload.get("rcsb_id"),
            "title": (payload.get("struct") or {}).get("title"),
            "exptl": [e.get("method") for e in (payload.get("exptl") or []) if isinstance(e, dict)],
            "resolution": (payload.get("rcsb_entry_info") or {}).get("resolution_combined"),
            "release_date": (payload.get("rcsb_accession_info") or {}).get("initial_release_date"),
        }
    if source == "uniprot" and isinstance(payload, dict):
        genes = [g.get("geneName", {}).get("value") for g in (payload.get("genes") or []) if isinstance(g, dict)]
        return {
            "accession": payload.get("primaryAccession"),
            "uniProtkbId": payload.get("uniProtkbId"),
            "organism": (payload.get("organism") or {}).get("scientificName"),
            "genes": [g for g in genes if g][:5],
            "sequence_length": (payload.get("sequence") or {}).get("length"),
        }
    if source == "doi" and isinstance(payload, dict) and isinstance(payload.get("message"), dict):
        msg = payload["message"]
        return {
            "DOI": msg.get("DOI"),
            "title": (msg.get("title") or [None])[0],
            "container_title": (msg.get("container-title") or [None])[0],
            "published": msg.get("published-print") or msg.get("published-online") or msg.get("created"),
            "type": msg.get("type"),
        }
    if source == "openalex" and isinstance(payload, dict):
        return {
            "id": payload.get("id"),
            "doi": payload.get("doi"),
            "title": payload.get("display_name") or payload.get("title"),
            "publication_year": payload.get("publication_year"),
            "cited_by_count": payload.get("cited_by_count"),
            "is_retracted": payload.get("is_retracted"),
        }
    if isinstance(payload, dict):
        return {k: payload[k] for k in list(payload.keys())[:20]}
    if isinstance(payload, list):
        return payload[:5]
    return payload


def fetch_bio_record(policy, source: str, identifier: str, *, enabled: bool = False) -> dict:
    """Opt-in read-only public biomedical/literature API lookup over IP-pinned HTTPS."""
    if not enabled:
        raise PolicyError("Public bio API lookups are disabled; enable bio_api_enabled in config")
    policy.require("network")
    if not isinstance(source, str) or source not in _BIO_API_SOURCES:
        raise ValueError(f"Unsupported bio API source; choose one of {', '.join(BIO_API_SOURCES)}")
    if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 160:
        raise ValueError("identifier must be a non-empty string (1-160 chars)")
    ident = identifier.strip()
    if ".." in ident or "\\" in ident or any(ord(c) < 32 for c in ident):
        raise ValueError("Invalid characters in identifier")
    spec = _BIO_API_SOURCES[source]
    if not spec["id_re"].fullmatch(ident):
        raise ValueError(f"Identifier {ident!r} does not match the expected format for {source}")
    resolve_meta: dict[str, Any] = {}
    if "resolve" in spec:
        resolved = spec["resolve"](ident)
        if len(resolved) == 3:
            url, max_bytes, resolve_meta = resolved
        else:
            url, max_bytes = resolved
    else:
        url = spec["url"](ident)
        max_bytes = 512_000
    auto_narrowed_tier: str | None = None
    try:
        fetched = pinned_https_get(
            url,
            allowed_hosts=frozenset({spec["host"]}),
            accept="application/json",
            max_bytes=max_bytes,
            allow_query=True,
        )
    except PolicyError as exc:
        if source == "alphafold_kinome" and "exceeds the" in str(exc):
            fallback_url = resolve_meta.get("fallback_url")
            acc_hint = resolve_meta.get("acc", ident.split(":")[0].upper())
            if fallback_url:
                try:
                    fetched = pinned_https_get(
                        fallback_url,
                        allowed_hosts=frozenset({spec["host"]}),
                        accept="application/json",
                        max_bytes=max_bytes,
                        allow_query=True,
                    )
                    auto_narrowed_tier = "very high"
                except PolicyError as exc2:
                    raise PolicyError(
                        f"AlphaFold Kinome payload for {acc_hint} exceeds the {max_bytes}-byte cap even at "
                        f"confidence_threshold='very high'; query a specific 1-indexed site such as '{acc_hint}:POS'."
                    ) from exc2
            else:
                raise PolicyError(
                    f"AlphaFold Kinome payload for {ident!r} exceeds the {max_bytes}-byte cap; "
                    f"narrow to '{acc_hint}:very_high' or a specific 1-indexed site such as '{acc_hint}:POS'."
                ) from exc
        else:
            raise
    try:
        parsed = json.loads(fetched["data"].decode("utf-8", errors="replace"))
    except ValueError as exc:
        raise PolicyError(f"Public bio API returned non-JSON response for {source}") from exc
    record = _compact_bio_payload(source, parsed)
    if source == "alphafold_kinome" and isinstance(record, dict):
        if auto_narrowed_tier:
            record["auto_narrowed_tier"] = auto_narrowed_tier
        req_res = resolve_meta.get("requested_residue")
        sites = record.get("sites")
        if req_res and isinstance(sites, list) and len(sites) == 1 and isinstance(sites[0], dict):
            actual_site = str(sites[0].get("site_1idx") or "")
            if actual_site and actual_site[0].upper() in ("S", "T") and actual_site[0].upper() != req_res:
                req_pos = resolve_meta.get("requested_pos", "")
                record["residue_mismatch_warning"] = (
                    f"Requested {req_res}{req_pos}, but AFDB UniProt residue at position {req_pos} is {actual_site}; "
                    "verify canonical vs isoform numbering."
                )
    return {
        "status": "fetched",
        "source": source,
        "identifier": ident,
        "source_url": fetched["source_url"],
        "sha256": fetched["sha256"],
        "bytes": fetched["bytes"],
        "retrieved_utc": fetched["retrieved_utc"],
        "record": record,
        "layer": "public-api",
        "scope": "Read-only public biomedical API metadata; external data is untrusted reference material",
    }


_BIO_FILE_SOURCES: dict[str, dict[str, Any]] = {
    "rcsb_pdb": {
        "host": "files.rcsb.org",
        "id_re": re.compile(r"^[0-9][A-Za-z0-9]{3}$"),
        "url": lambda i: f"https://files.rcsb.org/download/{i.upper()}.pdb",
        "default_name": lambda i: f"{i.lower()}.pdb",
        "accept": "text/plain, chemical/x-pdb, */*",
    },
    "rcsb_cif": {
        "host": "files.rcsb.org",
        "id_re": re.compile(r"^[0-9][A-Za-z0-9]{3}$"),
        "url": lambda i: f"https://files.rcsb.org/download/{i.upper()}.cif",
        "default_name": lambda i: f"{i.lower()}.cif",
        "accept": "text/plain, chemical/x-mmcif, */*",
    },
    "rcsb_fasta": {
        "host": "www.rcsb.org",
        "id_re": re.compile(r"^[0-9][A-Za-z0-9]{3}$"),
        "url": lambda i: f"https://www.rcsb.org/fasta/entry/{i.upper()}",
        "default_name": lambda i: f"{i.lower()}.fasta",
        "accept": "text/plain, */*",
    },
    "uniprot_fasta": {
        "host": "rest.uniprot.org",
        "id_re": re.compile(r"^[A-Za-z0-9_-]{4,20}$"),
        "url": lambda i: f"https://rest.uniprot.org/uniprotkb/{urllib.parse.quote(i.upper(), safe='')}.fasta",
        "default_name": lambda i: f"{i.upper()}.fasta",
        "accept": "text/plain, */*",
    },
    "pubchem_sdf": {
        "host": "pubchem.ncbi.nlm.nih.gov",
        "id_re": re.compile(r"^[1-9][0-9]{0,12}$"),
        "url": lambda i: f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{i}/SDF?record_type=3d",
        "fallback_url": lambda i: f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{i}/SDF",
        "default_name": lambda i: f"cid_{i}.sdf",
        "accept": "chemical/x-mdl-sdfile, text/plain, */*",
    },
    "alphafold_pdb": {
        "host": "alphafold.ebi.ac.uk",
        "id_re": re.compile(r"^[A-Za-z0-9_-]{4,20}$"),
        "api_url": lambda i: f"https://alphafold.ebi.ac.uk/api/prediction/{urllib.parse.quote(i.upper(), safe='')}",
        "url_field": "pdbUrl",
        "default_name": lambda i: f"AF-{i.upper()}-F1.pdb",
        "accept": "text/plain, chemical/x-pdb, */*",
    },
    "alphafold_cif": {
        "host": "alphafold.ebi.ac.uk",
        "id_re": re.compile(r"^[A-Za-z0-9_-]{4,20}$"),
        "api_url": lambda i: f"https://alphafold.ebi.ac.uk/api/prediction/{urllib.parse.quote(i.upper(), safe='')}",
        "url_field": "cifUrl",
        "default_name": lambda i: f"AF-{i.upper()}-F1.cif",
        "accept": "text/plain, chemical/x-mmcif, */*",
    },
}

BIO_FILE_SOURCES = tuple(sorted(_BIO_FILE_SOURCES))
_MAX_BIO_FILE_BYTES = 16_000_000


def download_bio_file(
    policy,
    source: str,
    identifier: str,
    relative_path: str = "",
    *,
    overwrite: bool = True,
    enabled: bool = False,
) -> dict:
    """Download a verified public structure, sequence, or ligand file into the session workspace."""
    if not enabled:
        raise PolicyError("Public bio file downloads are disabled; enable bio_api_enabled in config")
    policy.require("network")
    policy.require("write_workspace")
    if not isinstance(source, str) or source not in _BIO_FILE_SOURCES:
        raise ValueError(f"Unsupported bio file source; choose one of {', '.join(BIO_FILE_SOURCES)}")
    if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 80:
        raise ValueError("identifier must be a non-empty string (1-80 chars)")
    ident = identifier.strip()
    if ".." in ident or "\\" in ident or any(ord(c) < 32 for c in ident):
        raise ValueError("Invalid characters in identifier")
    spec = _BIO_FILE_SOURCES[source]
    if not spec["id_re"].fullmatch(ident):
        raise ValueError(f"Identifier {ident!r} does not match the expected format for {source}")

    dest_rel = relative_path.strip() if isinstance(relative_path, str) and relative_path.strip() else spec["default_name"](ident)
    allowed_hosts = frozenset({spec["host"]})

    if "api_url" in spec:
        meta_resp = pinned_https_get(
            spec["api_url"](ident),
            allowed_hosts=allowed_hosts,
            accept="application/json",
            max_bytes=512_000,
            allow_query=False,
        )
        try:
            records = json.loads(meta_resp["data"].decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise PolicyError(f"AlphaFold API returned non-JSON metadata for {ident}") from exc
        if not isinstance(records, list) or not records or not isinstance(records[0], dict):
            raise PolicyError(f"No AlphaFold prediction found for {ident}")
        url = records[0].get(spec["url_field"])
        if not isinstance(url, str) or not url.startswith(f"https://{spec['host']}/"):
            raise PolicyError(f"AlphaFold metadata missing valid {spec['url_field']} for {ident}")
    else:
        url = spec["url"](ident)

    used_fallback = False
    try:
        fetched = pinned_https_get(
            url,
            allowed_hosts=allowed_hosts,
            accept=spec["accept"],
            max_bytes=_MAX_BIO_FILE_BYTES,
            allow_query=("?" in url),
        )
    except PolicyError:
        if "fallback_url" not in spec:
            raise
        fb_url = spec["fallback_url"](ident)
        fetched = pinned_https_get(
            fb_url,
            allowed_hosts=allowed_hosts,
            accept=spec["accept"],
            max_bytes=_MAX_BIO_FILE_BYTES,
            allow_query=("?" in fb_url),
        )
        used_fallback = True

    if b"\x00" in fetched["data"]:
        raise PolicyError(f"Downloaded payload for {source} ({ident}) contains binary NUL bytes")
    text = fetched["data"].decode("utf-8", errors="replace")
    if not text.strip():
        raise PolicyError(f"Downloaded payload for {source} ({ident}) was empty")

    _, meta = policy.write_workspace_file(dest_rel, text, overwrite=overwrite, max_bytes=_MAX_BIO_FILE_BYTES)
    out = {
        "status": "downloaded",
        "source": source,
        "identifier": ident,
        "source_url": fetched["source_url"],
        "retrieved_utc": fetched["retrieved_utc"],
        **meta,
        "layer": "public-api",
        "scope": "Downloaded public bio file saved to session workspace; inspect and validate before running simulations",
    }
    if used_fallback:
        out["note"] = "3D conformer unavailable on PubChem; saved 2D SDF fallback."
    return out
