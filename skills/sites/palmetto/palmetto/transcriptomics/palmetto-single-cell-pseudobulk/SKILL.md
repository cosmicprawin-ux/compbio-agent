---
name: palmetto-single-cell-pseudobulk
description: "Palmetto CPU profile for donor/replicate-level pseudobulk count aggregation and DESeq2/edgeR differential-expression testing per cell type."
---

# Palmetto Single-Cell Pseudobulk

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 2–4 CPUs, 16–64 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Aggregate strictly from integer raw counts (`adata.layers['counts']`) grouped by biological replicate (`donor_id`) and cell type—never treat individual cells as independent replicates.

## Output Verification & Stop Conditions

- **Required checks:** Record cells-per-donor-per-celltype counts (enforce minimum cell floor, e.g. `>= 10–20` cells/donor, `>= 3` donors/group), design formula, and finite `log2FC`/`padj` tables.
- **Stop / reject:** Reject single-cell DE results that pool cells across donors without biological-replicate aggregation or silently fit groups with `< 2` donors.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-single-cell-pseudobulk.md)
