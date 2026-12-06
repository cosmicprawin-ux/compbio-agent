---
name: palmetto-bulk-rnaseq-de
description: "Palmetto CPU profile for reproducible DESeq2/edgeR bulk differential-expression modeling, shrinkage estimation, and contrast verification."
---

# Palmetto Bulk RNA-seq Differential Expression

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 2–4 CPUs, 8–32 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Pin R/Bioconductor (`DESeq2`/`edgeR`) library paths (`R_LIBS_USER` isolated) and freeze count-matrix + sample-sheet SHA-256 digests before fitting.

## Output Verification & Stop Conditions

- **Required checks:** Verify exact design formula, reference factor level, dispersion convergence, Benjamini-Hochberg `padj` finiteness, and replicate count per group (`>= 3` recommended).
- **Stop / reject:** Reject confounded batch-vs-condition designs, missing contrast labels, or silent gene-ID version mismatches.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-bulk-rnaseq-de.md)
