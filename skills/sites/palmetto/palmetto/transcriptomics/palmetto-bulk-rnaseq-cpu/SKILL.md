---
name: palmetto-bulk-rnaseq-cpu
description: "Palmetto CPU resource and scratch-staging profile for bulk RNA-seq QC, read trimming, alignment, and gene-level count generation."
---

# Palmetto Bulk RNA-seq CPU

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 8–16 CPUs, 32–64 GiB RAM (STAR human index needs ~32–40 GiB RAM), 1–4 h per sample; use `--array=0-(N-1)%10` across FASTQ pairs
- **Staging & isolation:** Read gzipped FASTQs from project storage; write temporary BAM sorting files and indices strictly to `${SCRATCH:-/tmp}` and copy only verified summaries/counts back.

## Output Verification & Stop Conditions

- **Required checks:** Verify FASTQ pairing/MD5s, mapping rate, strand specificity, library complexity, and non-zero gene-by-sample count matrix dimensions matching sample metadata.
- **Stop / reject:** Stop on mismatched read-pair IDs, strand-orientation flips, or STAR OOM kills from under-allocated RAM.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-bulk-rnaseq-cpu.md)
