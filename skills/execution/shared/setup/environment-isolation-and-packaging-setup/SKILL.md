---
name: environment-isolation-and-packaging-setup
description: "Design isolated scientific environments with micromamba, mamba, conda, uv, venv, Lmod modules, Spack, Apptainer, Singularity, or Docker, and inventory existing host tools with compbio-agent discover-envs."
---

# Environment Isolation and Packaging Setup

## Core Isolation Rules

1. Keep one task-domain environment per software stack (for example: OpenMM MD, docking/cheminformatics, Python transcriptomics, and R/Bioconductor in separate environments) instead of installing everything into `base`.
2. Prefer `micromamba` or `mamba` with `conda-forge` (and `bioconda` when needed) using `channel_priority: strict`. Use `uv` or `python -m venv` for pure-Python tooling and agent runtimes.
3. Isolate runtime imports during batch execution with `PYTHONNOUSERSITE=1` and cleared `PYTHONPATH` / `PYTHONHOME` (`clean_env: true` on Slurm plans) to prevent user-site ABI collisions.
4. On HPC clusters, prefer site-maintained `Lmod` modules (`module avail`), `Spack`, or `Apptainer` / `Singularity` containers (`apptainer pull` from official registries) for MPI/CUDA binaries compiled against the cluster's interconnect and CPU ISA (`AVX2` vs `AVX-512`).
5. When compiling CUDA software with `CMake` and `nvcc`, match target GPU architectures explicitly (e.g., `-DCMAKE_CUDA_ARCHITECTURES="80;90"` for A100 `sm_80` and H100/H200 `sm_90`).

## Read-Only Host Inventory (`discover-envs`)

Before drafting new installation YAMLs, inventory what already exists on the host without executing GPU probes on login nodes:

```sh
compbio-agent discover-envs --output environments.json
```

Add `"environments_file": "environments.json"` to your CompBio Agent config to enable instant `/env` inspection and bounded `list_environments` lookups.

## Review and Safety Boundaries

- Draft reviewable `environment.yml`, `uv` scripts, or Apptainer definition files in the workspace via `write_workspace_file` for user inspection before execution.
- Never run unattended installs or store `api_key`, `token`, `secret`, `password`, or `license_key` fields inside `environments.json` or YAML templates.
- Treat `gpu_status: "untested-on-compute-node"` honestly until a compute-node probe confirms live GPU backend execution.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/environment-isolation-and-packaging-setup.md)
