---
name: scientific-job-lifecycle
description: "Coordinate a scientific job from preflight resource checks and typed recipe staging through exact-plan authorization, dependency/array execution, log checks, and result handoff."
---

# Scientific Job Lifecycle

## Lifecycle States and Transitions

Keep every stage explicit and auditable; a zero exit code is never equivalent to scientific acceptance:

| Stage | Artifact / Evidence | Gate to advance |
| --- | --- | --- |
| `preflight` | `check_cluster_resources`, input SHA-256 manifest, tool/arch check | Inputs immutable & readable; account/partition & runtime verified |
| `submit-ready` | Content-addressed `plan_id` via `prepare_job` or `prepare_recipe` | Separate host/operator approval for exact `plan_id` |
| `submitted` / `running` | Durable submission intent + `job_id` + descendant-PID GPU watchdog | Reconcile scheduler before any retry after timeout |
| `scheduler-complete` | `sacct` `COMPLETED` (`0:0`), NFS readback retry passed | Reopen outputs, verify SHA-256 + `log_checks` (`must_not_contain`) |
| `scientifically-validated` | Domain acceptance checks passed within stated scope | Hand back paths, digests, metrics, and scope limits |

## Multi-Stage Chaining, Arrays, and Verification

```sh
# 1. Freeze inputs and inspect cluster queue before drafting
sha256sum inputs/* > INPUTS.sha256
# 2. Chain GPU stage after CPU prep using inputs_from_plan + dependency_afterok
#    Use array_spec (e.g., 0-49%10) for independent sweeps and clean_env=true for site modules
# 3. After scheduler exit, verify accounting, finite JSON, and absence of solver warnings
sacct -j <job_id> --format=JobID,State,ExitCode,Elapsed,MaxRSS -P
grep -iE "LINCS WARNING|Fatal error|NaN|Segmentation fault" slurm-*.err *.log || true
python -c "import json, math; d=json.load(open('result.json')); assert all(math.isfinite(v) for v in d.values() if isinstance(v,(int,float)))"
```

## Runtime Selection and CPU-Before-GPU Split

1. Bind a scientific skill's acceptance criteria before sizing compute; reuse compatible archived results before launching duplicate work.
2. Stage downloads, builds, database indexing, topology/ligand preparation, and format conversion in CPU-only jobs; allocate GPUs only when prepared inputs exist and chain via `dependency_afterok` / `inputs_from_plan`.
3. Prefer site-configured typed recipes (`prepare_recipe`) when available so defaults (`clean_env`, `constraint`, `log_checks`) are enforced consistently.

## Stop / Reject Conditions

- **Stop** if submission intent is uncertain after a timeout—reconcile with `squeue`/`sacct` before retrying.
- **Reject** a run that exits `0` with 0-byte outputs, `NaN`/`Inf` values, triggered `must_not_contain` log patterns, or `0` active GPU samples on a GPU allocation.
- **Stop** if approval covers a different `plan_id` or modified input/script hash.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-job-lifecycle.md)
