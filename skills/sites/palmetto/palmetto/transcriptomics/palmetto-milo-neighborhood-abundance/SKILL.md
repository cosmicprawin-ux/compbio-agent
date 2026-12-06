---
name: palmetto-milo-neighborhood-abundance
description: "Palmetto CPU profile for kNN graph neighborhood differential-abundance testing (`miloR`/`pertpy`) across biological replicates."
---

# Palmetto Milo Neighborhood Abundance

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–8 CPUs, 32–96 GiB RAM, 30–180 min walltime (0 GPUs)
- **Staging & isolation:** Freeze the integrated kNN/PCA representation and biological-replicate metadata before constructing neighborhoods; isolate R/Python caches in scratch.

## Output Verification & Stop Conditions

- **Required checks:** Record graph parameters (`k`, `d`, `prop`), neighborhood-size distribution (target median `~5× N_samples`), SpatialFDR finiteness, and replicate-level design formula.
- **Stop / reject:** Reject DA claims lacking biological replicate labels, SpatialFDR correction, or neighborhood-size diagnostic checks.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-milo-neighborhood-abundance.md)
