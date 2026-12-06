---
name: palmetto-rna-alignment-coordinate-maps
description: "Palmetto CPU resource and validation profile for RNA multiple sequence alignment, covariance-model coordinate mapping, and indexing checks."
---

# Palmetto RNA Alignment Coordinate Maps

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–8 CPUs, 8–32 GiB RAM, 30–120 min walltime; use `--array=0-(N-1)%10` across independent RNA families
- **Staging & isolation:** Stage FASTA/Stockholm/CM inputs in `${SCRATCH:-/tmp}` attempt directories; keep Rfam/reference databases read-only.

## Output Verification & Stop Conditions

- **Required checks:** Verify 1-based vs 0-based coordinate convention, exact ungapped sequence recovery from aligned columns, valid nucleotide alphabet (`A/C/G/U/T/N/-`), and SHA-256 output maps.
- **Stop / reject:** Reject coordinate maps with off-by-one shifts, silently dropped modified bases, or mismatched sequence IDs.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-rna-alignment-coordinate-maps.md)
