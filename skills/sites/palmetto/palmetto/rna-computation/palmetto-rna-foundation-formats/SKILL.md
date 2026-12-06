---
name: palmetto-rna-foundation-formats
description: "Palmetto CPU preprocessing profile for converting RNA sequences, secondary structures, and MSA inputs into validated RNA foundation-model formats."
---

# Palmetto RNA Foundation Formats

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) prior to GPU inference
- **Typical sizing:** 2–4 CPUs, 8–32 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Keep raw FASTA/BPSEQ/CT/dot-bracket inputs immutable; write tokenized/JSON/Parquet tensors into a fresh attempt directory before chaining GPU inference.

## Output Verification & Stop Conditions

- **Required checks:** Confirm sequence-length caps, balanced dot-bracket parentheses, canonical `U`/`T` normalization rule, and zero malformed records.
- **Stop / reject:** Never run format validation on a GPU node; reject unbalanced secondary-structure strings or silently truncated RNAs.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-rna-foundation-formats.md)
