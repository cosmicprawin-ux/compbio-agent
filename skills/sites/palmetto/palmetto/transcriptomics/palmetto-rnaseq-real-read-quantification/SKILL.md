---
name: palmetto-rnaseq-real-read-quantification
description: "Palmetto CPU batch profile for pseudoalignment/alignment quantification (`salmon quant`, `featureCounts`, `STAR --quantMode`) on real sequencing reads."
---

# Palmetto RNA-seq Real Read Quantification

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 8–16 CPUs, 16–48 GiB RAM, 30–180 min per sample; shard cohorts via `--array=0-(N-1)%10`
- **Staging & isolation:** Stage pre-built decoy-aware transcriptome indices read-only; emit per-sample `quant.sf` and `meta_info.json` inside isolated scratch attempt dirs.

## Output Verification & Stop Conditions

- **Required checks:** Check library-type inference (`ISR`/`ISF`), percent mapped reads, GC/fragment-length bias logs, and non-zero `num_mapped` across every sample.
- **Stop / reject:** Reject cohorts where individual array tasks exit `0` with empty `quant.sf` or mismatched reference build.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-rnaseq-real-read-quantification.md)
