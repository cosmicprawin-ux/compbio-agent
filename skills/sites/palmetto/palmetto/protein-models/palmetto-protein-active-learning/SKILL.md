---
name: palmetto-protein-active-learning
description: "Palmetto iterative CPU/GPU workflow profile for protein surrogate modeling, uncertainty calibration, and acquisition-batch selection."
---

# Palmetto Protein Active Learning

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) for conformal calibration & acquisition scoring; `A100` (`work1`) for PLM embedding/surrogate updates
- **Typical sizing:** Surrogate/embedding: 1× `A100`, 4–8 CPUs, 16–32 GiB RAM, 30–120 min; Scoring/calibration: 4 CPUs, 16 GiB RAM, 30 min
- **Staging & isolation:** Freeze each round's assay ledger, embedding cache, and random seed under `round-XX/` attempt directories so earlier rounds stay immutable and reproducible.

## Output Verification & Stop Conditions

- **Required checks:** Verify exact split/calibration set sizes, finite uncertainty quantiles, non-duplicate candidate sequences, and deterministic ranking hashes.
- **Stop / reject:** Reject acquisition rounds with NaN predictive variance, uncalibrated raw ensemble scores treated as coverage guarantees, or overwritten prior-round ledgers.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-protein-active-learning.md)
