---
name: palmetto-slurm-jobs
description: "Configure and submit Clemson Palmetto Slurm 26.11 CPU, GPU (VRAM-suffixed A100/H100/H200 features), dependency-chained DAG, and array jobs with extension_avx512, MemSpecLimit, cuda/13.0.2, jobstats/jobperf, and idle-kill guardrails."
---

# Palmetto Slurm Jobs

## Preflight and Slurm 26.11 GPU Feature Selection (`sm80` vs `sm90`)

Inspect live cluster resources (`check_cluster_resources` or read-only `sinfo`/`squeue`) before drafting a `#SBATCH` plan or calling `prepare_recipe`. Under Slurm 26.11 on Palmetto, GPU feature constraints require explicit VRAM suffixes (`gpu_type_a100_80gb`, `gpu_type_h100_80gb`, `gpu_type_h100_94gb`, `gpu_type_h200_140gb`), AVX-512 nodes use `extension_avx512` (replacing legacy `cpu_gen_icelake`), Hopper high-speed fabric nodes advertise only their fastest interconnect (`interconnect_ndr`), and A100-80GB nodes enforce a `240G` schedulable `MemSpecLimit` ceiling.

```sh
sacctmgr show assoc user="$USER" format=Account,Partition,QOS -P
sinfo -p work1 -o "%P %a %l %D %G %f %t"
squeue -u "$USER" -o "%.10i %.9P %.18j %.8T %.10M %.6D %R"
```

| Workload profile | Recommended tier | Slurm 26.11 constraint | Typical resources | Guidance |
| --- | --- | --- | --- | --- |
| Downloads, builds, conda/pip, PDB/ligand prep, MDAnalysis/CPPTRAJ | CPU-only (`work1`) | `extension_avx512` if AVX-512 binary | 2-8 CPUs, 4-32 GiB RAM, 0 GPUs | Never hold a GPU during builds or CPU staging |
| Baseline GPU MD, compact inference, `<=65K` LLM serving, evals | `A100` (80 GB, `sm_80`) | `gpu_type_a100_80gb` (`&extension_avx512` for GROMACS) | 4-8 CPUs, 16-48 GiB RAM (`<=240G` cap), `--gres=gpu:a100:1` | Pin `gpu_type_a100_80gb` on `work1` so jobs skip 40 GB cards |
| Foundation models, high-VRAM sampling, `131K-262K` LLM context | `H100` (80/94 GB) or `H200` (140 GB, `sm_90`) | `gpu_type_h100_80gb\|gpu_type_h100_94gb` or `gpu_type_h200_140gb` | 8-16 CPUs, 48-128 GiB RAM, `--gres=gpu:h100:1` | Add `interconnect_ndr` only for multi-node InfiniBand; verify native `sm_90` cubin/PTX |
| High-throughput sweeps (docking, ddG, multi-seed) | Slurm array | Match tier above | `--array=0-(N-1)%K` | Size `%K` to live cluster load; add `--requeue` for checkpointed runs |

## Multi-Stage CPU to GPU DAG, `clean_env`, and Recipe Templates

Split CPU preparation from GPU execution and chain with `--dependency=afterok:<prep_job_id>` (or `inputs_from_plan` + `prepare_recipe`). Pin explicit CUDA modules (`module load cuda/12.3.0` or `cuda/13.0.2`, since `cuda/13.0.2` is the cluster default) rather than bare `module load cuda`. For AVX-512 GPU GROMACS builds on Palmetto, add `--constraint="extension_avx512"`. For site modules with bundled Python (e.g., Amber `MMPBSA.py`), enable `clean_env` (`unset PYTHONPATH PYTHONHOME VIRTUAL_ENV; export PYTHONNOUSERSITE=1`).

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
#SBATCH --constraint="gpu_type_a100_80gb&extension_avx512"
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --requeue
#SBATCH --dependency=afterok:<prep_job_id>
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail

unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy
module load cuda/13.0.2
nvidia-smi --query-gpu=name,uuid,memory.total --format=csv,noheader > gpu-device.txt
# Run engine compute inside fresh attempt directory
```

For shardable sweeps, add `#SBATCH --array=0-99%10` and index shards with `${SLURM_ARRAY_TASK_ID}` in per-task subdirectories. Calibrate CPU, RAM, VRAM, and walltime on pilot runs using `jobstats <job_id>` (post-run efficiency) and `jobperf -w <job_id>` (live utilization).

## GPU Idle-Kill Guardrail & Palmetto Troubleshooting Triage

- **30-minute Palmetto idle-kill vs 1,200 s watchdog:** Palmetto warns and terminates GPU jobs with 30 minutes of zero GPU utilization. Monitor owned-process + `/proc` descendant-PID SM work with a **1,200 s (20-min)** idle limit from start; VRAM allocation alone is not active compute.
- **No prohibited `scontrol` mutations:** Palmetto policy rejects modifying submitted jobs via `scontrol update`. Preserve outputs and submit a new authorized plan rather than mutating a pending job.

| Failure symptom | Root cause on Palmetto | Verified fix |
| --- | --- | --- |
| `Invalid feature specification` on `sbatch` | Legacy `cpu_gen_icelake` or unsuffixed `gpu_type_h100`/`gpu_type_h200` | Use `extension_avx512` and VRAM-suffixed features (`gpu_type_h100_80gb`, `gpu_type_h200_140gb`, `gpu_type_a100_80gb`) |
| `Requested node configuration is not available` (`>240G`) | Exceeds `MemSpecLimit` on A100-80GB nodes (`240G` max) | Keep `--mem<=240G` on A100-80GB nodes; right-size RAM with `jobstats` |
| `Invalid qos specification` on `sbatch` | Palmetto2 rejects explicit user `--qos` | Omit `--qos`; let `--account` + `--partition` assign QOS implicitly |
| `Connection refused` to `127.0.0.1:8080` | Inherited login-node `HTTP_PROXY`/`HTTPS_PROXY` | `unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy` |
| `Illegal instruction (SIGILL)` on GROMACS or AVX-512 binary | AVX-512 binary scheduled on older CPU | Add `--constraint=extension_avx512` |
| `missing-output` right after `COMPLETED` | Transient NFS metadata cache lag | Bounded retry/backoff (3x2-5 s); **never** blindly resubmit |
| `ImportError` / NumPy ABI clash in Amber | Inherited venv `PYTHONPATH`/`VIRTUAL_ENV` | Enable `clean_env` before `module load` |

## Stop / Reject Conditions

- **Stop** if `sacctmgr`/`sinfo` rejects `<account>` + `<partition>` pairing or if GPU job embeds >20 min of unsplit CPU staging/compilation.
- **Stop** if no explicit host/operator approval covers submission, cancellation, overwrite, or installation.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-slurm-jobs.md)
