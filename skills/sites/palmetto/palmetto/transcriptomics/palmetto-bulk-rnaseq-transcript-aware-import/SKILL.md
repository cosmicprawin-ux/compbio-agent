---
name: palmetto-bulk-rnaseq-transcript-aware-import
description: "Palmetto CPU profile for Salmon/kallisto transcript-to-gene summarization (`tximport`/`tximeta`) with verified GTF/tx2gene provenance."
---

# Palmetto Bulk RNA-seq Transcript-Aware Import

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 2–4 CPUs, 8–32 GiB RAM, 15–45 min walltime (0 GPUs)
- **Staging & isolation:** Pin exact transcriptome FASTA/GTF release (GENCODE/Ensembl) and `tx2gene` mapping table; redirect `tximeta` cache to attempt scratch.

## Output Verification & Stop Conditions

- **Required checks:** Verify 100% sample `quant.sf` presence, transcript-ID mapping rate (`> 95%`), length-scaled offset preservation, and exact sample-column order.
- **Stop / reject:** Reject imports with mismatched Ensembl version suffixes (`.1` vs stripped) causing massive unmapped transcript drop-offs.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-bulk-rnaseq-transcript-aware-import.md)
