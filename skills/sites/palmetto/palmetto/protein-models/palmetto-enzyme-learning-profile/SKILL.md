---
name: palmetto-enzyme-learning-profile
description: "Palmetto CPU feature-curation and GPU model-training/inference profile for enzyme kinetics and sequence-function modeling."
---

# Palmetto Enzyme Learning Profile

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) for dataset splitting & substrate featurization; `A100`/`H100` (`work1`) for PLM embedding or model training
- **Typical sizing:** Featurization: 4–8 CPUs, 16–64 GiB RAM, 1–2 h; GPU training/embedding: 1× `A100` (or `H100` for large backbones), 4–8 CPUs, 32–64 GiB RAM; `--array` for CV folds
- **Staging & isolation:** Pin homology-clustered train/val/test split manifests and substrate SMILES/InChIKey hashes before GPU allocation; redirect PyTorch/HF caches to `${SCRATCH:-/tmp}`.

## Output Verification & Stop Conditions

- **Required checks:** Confirm split-leakage checks (sequence-identity clustering), finite log-scale $k_{cat}$/$K_M$ metrics, calibration intervals, and saved seed/checkpoint SHA-256 digests.
- **Stop / reject:** Stop if random splits leak near-identical homologs across folds or if >20 min of CPU featurization runs inside a GPU job.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-enzyme-learning-profile.md)
