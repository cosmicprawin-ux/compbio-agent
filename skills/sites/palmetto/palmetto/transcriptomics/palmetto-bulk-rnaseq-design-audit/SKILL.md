---
name: palmetto-bulk-rnaseq-design-audit
description: "Palmetto lightweight CPU preflight profile for auditing bulk RNA-seq experimental designs, replicate balance, and batch confounding before compute."
---

# Palmetto Bulk RNA-seq Design Audit

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 1–2 CPUs, 4–8 GiB RAM, 10–15 min walltime (0 GPUs)
- **Staging & isolation:** Inspect sample sheets, metadata tables, and count-matrix headers read-only; write audit receipts into a fresh attempt folder.

## Output Verification & Stop Conditions

- **Required checks:** Confirm full-rank design matrix (`qr(X)$rank == ncol(X)`), biological vs technical replicate distinction, and zero duplicate sample IDs.
- **Stop / reject:** Stop downstream DE jobs if the design matrix is rank-deficient or treatment is completely confounded with sequencing batch.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-bulk-rnaseq-design-audit.md)
