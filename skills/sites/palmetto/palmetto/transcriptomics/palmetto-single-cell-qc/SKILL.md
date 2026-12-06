---
name: palmetto-single-cell-qc
description: "Palmetto CPU profile for single-cell AnnData/Seurat quality control, mitochondrial/ribo/doublet filtering, and sparse-matrix integrity verification."
---

# Palmetto Single-Cell QC

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–8 CPUs, 16–64 GiB RAM (scales with cell count), 15–90 min walltime (0 GPUs)
- **Staging & isolation:** Read immutable raw `.h5ad`/`.mtx` inputs; write filtered `.h5ad`, per-sample QC metrics CSV, and diagnostic plots (`MPLCONFIGDIR` in scratch) into a fresh attempt directory.

## Output Verification & Stop Conditions

- **Required checks:** Record pre/post-filter cell and gene counts per sample, explicit `n_genes`, `total_counts`, `pct_counts_mt` thresholds, doublet scores, and preserved raw counts layer (`adata.layers['counts']`).
- **Stop / reject:** Reject QC runs that overwrite raw counts with log-normalized values or apply global thresholds across heterogeneous tissues without per-sample review.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-single-cell-qc.md)
