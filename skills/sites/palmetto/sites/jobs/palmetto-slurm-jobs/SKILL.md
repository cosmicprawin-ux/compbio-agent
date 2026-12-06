---
name: palmetto-slurm-jobs
description: "Configure and submit Clemson Palmetto Slurm CPU, GPU (A100 sm80 vs H100/H200 sm90), dependency-chained DAG, and array jobs with environment isolation, recipe staging, troubleshooting triage, and idle-kill guardrails."
---

# Palmetto Slurm Jobs

## Preflight and Multi-Arch GPU Tier Selection (`sm80` vs `sm90`)

Inspect live cluster resources (`check_cluster_resources` or read-only `sinfo`/`squeue`) before drafting a `#SBATCH` plan or calling `prepare_recipe`:

```sh
sacctmgr show assoc user="$USER" format=Account,Partition,QOS -P
sinfo -p work1 -o "%P %a %l %D %G %f %t"
squeue -u "$USER" -o "%.10i %.9P %.18j %.8T %.10M %.6D %R"
```

| Workload profile | Recommended tier | CUDA arch | Typical resources | Guidance |
| --- | --- | --- | --- | --- |
| Downloads, builds, conda/pip, PDB/ligand prep, MDAnalysis/CPPTRAJ | CPU-only (`work1`) | — | 2–8 CPUs, 4–32 GiB RAM, 0 GPUs | Never hold a GPU during builds or CPU staging |
| Baseline GPU MD, compact inference, `<=65K` LLM serving, evals | `A100` (80 GB) | `sm_80` | 4–8 CPUs, 16–48 GiB RAM, `--gres=gpu:a100:1` | Universal baseline; route here when `H100`/`H200` queues are busy |
| Foundation models, high-VRAM sampling, `131K–262K` LLM context | `H100` (80 GB) / `H200` (141 GB) | `sm_90` | 8–16 CPUs, 48–128 GiB RAM, `--gres=gpu:h100:1` | Verify native `sm_90` cubin/PTX (`cuobjdump -lelf`) to avoid JIT warmup |
| High-throughput sweeps (docking, $\Delta\Delta G$, multi-seed) | Slurm array | CPU or GPU | `--array=0-(N-1)%K` (`K=5..15`) | Cap `%K` to live cluster load; never launch duplicate tasks |

## Multi-Stage CPU→GPU DAG, `clean_env`, and Recipe Templates

Split CPU preparation from GPU execution and chain with `--dependency=afterok:<prep_job_id>` (or `inputs_from_plan` + `prepare_recipe`). For AVX-512 GPU GROMACS builds on Palmetto, add `--constraint=cpu_gen_icelake`. For site modules with bundled Python (e.g., Amber `MMPBSA.py`), enable `clean_env` (`unset PYTHONPATH PYTHONHOME VIRTUAL_ENV; export PYTHONNOUSERSITE=1`).

```sh
#!/bin/bash
#SBATCH --job-name=prep-stage
#SBATCH --account=<account>
#SBATCH --partition=work1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail

# Clear inherited login-node proxies and external Python paths
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
export PYTHONNOUSERSITE=1

WORK_DIR="${SCRATCH:-/tmp}/attempts/${SLURM_JOB_ID}"
mkdir -p "$WORK_DIR" && cd "$WORK_DIR"
export MPLCONFIGDIR="$WORK_DIR/.mpl" XDG_CACHE_HOME="$WORK_DIR/.cache"
module purge && module load <site-module>
```

```sh
#!/bin/bash
#SBATCH --job-name=gpu-compute
#SBATCH --account=<account>
#SBATCH --partition=work1
#SBATCH --constraint=cpu_gen_icelake
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --dependency=afterok:<prep_job_id>
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail

unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy
nvidia-smi --query-gpu=name,uuid,memory.total --format=csv,noheader > gpu-device.txt
# Run engine compute inside fresh attempt directory
```

For shardable sweeps, add `#SBATCH --array=0-99%10` and index shards with `${SLURM_ARRAY_TASK_ID}` in per-task subdirectories.

## GPU Idle-Kill Guardrail & Palmetto Troubleshooting Triage

- **30-minute Palmetto idle-kill vs 1,200 s watchdog:** Palmetto warns and terminates GPU jobs with 30 minutes of zero GPU utilization. Monitor owned-process + `/proc` descendant-PID SM work with a **1,200 s (20-min)** idle limit from start; VRAM allocation alone is not active compute.
- **No prohibited `scontrol` mutations:** Palmetto policy may reject modifying submitted jobs via `scontrol`. Preserve outputs and submit a new authorized plan rather than mutating a pending job.

| Failure symptom | Root cause on Palmetto | Verified fix |
| --- | --- | --- |
| `Invalid qos specification` on `sbatch` | Palmetto2 rejects explicit user `--qos` | Omit `--qos`; let `--account` + `--partition` assign QOS implicitly |
| `Connection refused` to `127.0.0.1:8080` | Inherited login-node `HTTP_PROXY`/`HTTPS_PROXY` | `unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy` |
| `Illegal instruction (SIGILL)` on GROMACS | AVX-512 binary scheduled on older CPU | Add `--constraint=cpu_gen_icelake` |
| `missing-output` right after `COMPLETED` | Transient NFS metadata cache lag | Bounded retry/backoff (3×2–5 s); **never** blindly resubmit |
| `ImportError` / NumPy ABI clash in Amber | Inherited venv `PYTHONPATH`/`VIRTUAL_ENV` | Enable `clean_env` before `module load` |

## Stop / Reject Conditions

- **Stop** if `sacctmgr`/`sinfo` rejects `<account>` + `<partition>` pairing or if GPU job embeds >20 min of unsplit CPU staging/compilation.
- **Stop** if no explicit host/operator approval covers submission, cancellation, overwrite, or installation.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-slurm-jobs.md)
