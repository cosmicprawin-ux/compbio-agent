---
name: palmetto-result-handoff
description: "Verify Clemson Palmetto job completion, Slurm accounting, NFS artifact visibility, SHA-256 digests, GPU activity receipts, and scientific-scope boundaries during result handoff."
---

# Palmetto Result Handoff

## Four-Layer Verification Checklist

Separate scheduler exit from file integrity, hardware proof, and scientific validity:

```sh
# 1. Inspect authoritative Slurm accounting (separate queue vs elapsed wall time)
sacct -j <job_id> --format=JobID,State,ExitCode,Elapsed,AllocTRES,MaxRSS,NodeList,Submit,Start,End -P

# 2. Verify full-file SHA-256 digests in the fresh attempt output directory
sha256sum result.json run.cpt *.log > OUTPUTS.sha256
sha256sum -c OUTPUTS.sha256
```

| Verification layer | What passes | What it does NOT prove |
| --- | --- | --- |
| 1. Scheduler state | `State=COMPLETED`, `ExitCode=0:0`, expected `NodeList`/`AllocTRES` | Does not prove output files exist or numerical results are valid |
| 2. Artifact integrity | Expected files present, non-zero bytes, SHA-256 recorded, finite JSON/table values | Does not prove GPU compute occurred or physical convergence |
| 3. Hardware proof (GPU jobs) | Positive owned-process SM-work samples in watchdog log + engine device log (`A100`/`H100`/`H200`) | VRAM allocation alone is invalid; `unknown` telemetry is unconfirmed |
| 4. Scientific scope | Domain checks (energy decrease, step advancement, RMSD/charge/schema bounds) | Short smoke/continuation runs do not establish equilibrium or biological findings |

## Handling Post-Completion NFS Lag and Partial Artifacts

- **Transient NFS visibility lag:** Immediately after Slurm marks a job `COMPLETED`, login-node filesystem caches can briefly report `missing-output`. Apply a bounded readback retry (e.g., 3 retries with 2–5 s backoff) before flagging missing files; **never** infer a failed submission or trigger a duplicate `sbatch` from transient readback lag.
- **Large artifacts stay on cluster:** Keep multi-hundred-MB or GB trajectories (`.xtc`, `.nc`, `.dcd`) and checkpoints on cluster storage and hand back compact summary JSON, logs, digests, and relative paths unless transfer is explicitly requested.
- **Preserve failed attempts:** Retain logs, exit codes, partial checkpoints, and GPU-monitor stop reasons under the original attempt directory. Never overwrite a completed or failed attempt directory in place.

## Stop / Reject Conditions

- **Reject** a GPU run as unconfirmed if the watchdog recorded `0` positive owned-process SM-work samples or terminated via the 1,200 s idle threshold.
- **Reject** handoff if any expected artifact is 0 bytes, contains `NaN`/`Inf`, or shows fatal solver/constraint errors (`LINCS WARNING`, `Segmentation fault`, `CUDA error`) in stderr/engine logs.
- **Stop** if a migrated summary JSON disagrees with the authoritative plan/receipt store—use the canonical plan seal and re-verify hashes before downstream reuse.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-result-handoff.md)
