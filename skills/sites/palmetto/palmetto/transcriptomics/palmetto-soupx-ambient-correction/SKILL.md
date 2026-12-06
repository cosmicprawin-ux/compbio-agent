---
name: palmetto-soupx-ambient-correction
description: "Palmetto CPU profile for droplet-based ambient RNA estimation and count correction (`SoupX`) requiring matched raw and filtered matrices."
---

# Palmetto SoupX Ambient RNA Correction

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4 CPUs, 16–64 GiB RAM, 15–60 min per sample; use `--array=0-(N-1)%8` across samples
- **Staging & isolation:** Require exact paired raw (droplet) and filtered (cell) matrices from the same quantification run; isolate R package paths and output corrected sparse counts cleanly.

## Output Verification & Stop Conditions

- **Required checks:** Record estimated contamination fraction (`rho`), non-negative integer/rounded count policy, and marker-gene before/after diagnostic summaries.
- **Stop / reject:** Stop if raw and filtered matrices come from mismatched gene lists or if `rho` hits boundary extremes (`> 0.5` or failed auto-estimation) without manual review.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-soupx-ambient-correction.md)
