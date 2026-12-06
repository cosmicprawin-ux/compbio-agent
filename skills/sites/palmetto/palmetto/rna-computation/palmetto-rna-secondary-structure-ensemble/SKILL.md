---
name: palmetto-rna-secondary-structure-ensemble
description: "Palmetto CPU batch profile for thermodynamic RNA folding, partition-function base-pair probability matrices, and ensemble clustering."
---

# Palmetto RNA Secondary Structure Ensemble

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–16 CPUs, 8–64 GiB RAM (partition-function matrices scale as $O(L^2)$–$O(L^3)$), 1–6 h; use `--array=0-(N-1)%10` for transcript panels
- **Staging & isolation:** Pin thermodynamic parameter set (e.g., Turner 2004, temperature `37 °C`), ViennaRNA/LinearPartition binary version, and scratch workspace.

## Output Verification & Stop Conditions

- **Required checks:** Verify finite MFE and ensemble free energy (`kcal/mol`), symmetric base-pair probability matrix (`0 <= P_ij <= 1`, row sums `<= 1`), and exact sequence-length parity.
- **Stop / reject:** Stop on `OOM` from unbounded long-RNA folding (`L > 3000` nt without windowing) or mismatched temperature/energy parameters.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-rna-secondary-structure-ensemble.md)
