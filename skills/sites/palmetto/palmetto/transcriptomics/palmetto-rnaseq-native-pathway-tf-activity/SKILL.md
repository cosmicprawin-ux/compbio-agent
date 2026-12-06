---
name: palmetto-rnaseq-native-pathway-tf-activity
description: "Palmetto CPU profile for reproducible gene-set enrichment (GSEA/fgsea/decoupleR) and transcription-factor activity inference from ranked DE statistics."
---

# Palmetto RNA-seq Native Pathway and TF Activity

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–8 CPUs, 8–32 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Use pinned local GMT/CollecTRI/PROGENy gene-set files (no unpinned live downloads on compute nodes); fix permutation random seeds.

## Output Verification & Stop Conditions

- **Required checks:** Confirm gene-symbol/Ensembl namespace match, background universe size, finite NES/activity scores and FDR values, and gene-set overlap coverage.
- **Stop / reject:** Stop if >20% of top DE genes fail ID mapping or if ranking statistic signs (`stat`/`log2FC`) are inverted.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-rnaseq-native-pathway-tf-activity.md)
