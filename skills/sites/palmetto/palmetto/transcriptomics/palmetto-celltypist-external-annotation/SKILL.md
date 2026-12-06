---
name: palmetto-celltypist-external-annotation
description: "Palmetto CPU inference profile for offline `CellTypist` cell-type transfer using pinned local `.pkl` models and log1p-10k normalized expression."
---

# Palmetto CellTypist External Annotation

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–8 CPUs, 16–64 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Stage pinned `.pkl` CellTypist model files read-only (`CELLTYPIST_FOLDER` pointed to local read-only cache) so compute nodes never attempt live downloads.

## Output Verification & Stop Conditions

- **Required checks:** Verify required `log1p(CP10K)` input normalization, gene-symbol overlap with model features, predicted label + confidence probability columns, and majority-voting settings.
- **Stop / reject:** Reject predictions run on raw counts or z-scored matrices, or when <50% of model genes match query gene symbols.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-celltypist-external-annotation.md)
