---
name: peptide-palmetto-profile
description: "Palmetto CPU/GPU profile for peptide-protein docking, cyclic/modified peptide preparation, and short explicit-solvent stability checks."
---

# Peptide Palmetto Profile

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) for prep/docking scoring; `A100` (`work1`, `--constraint="gpu_type_a100_80gb&extension_avx512"`) for MD/structure refinement
- **Typical sizing:** Prep/docking: 4–8 CPUs, 8–32 GiB RAM, 1–4 h; GPU refinement: 1× `A100`, 4 CPUs, 16 GiB RAM, 1–4 h chained via `--dependency=afterok`
- **Staging & isolation:** Verify non-canonical residues, terminal caps (`ACE`/`NME`), disulfide/cyclic bonds, and force-field patches during CPU prep before allocating GPU time.

## Output Verification & Stop Conditions

- **Required checks:** Check peptide topology/charge parity, receptor-frame interface RMSD, buried surface area, and positive GPU activity for MD/deep-learning stages.
- **Stop / reject:** Stop if cyclic bonds or terminal caps are silently dropped or if unparameterized modified residues trigger force-field fallback.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/peptide-palmetto-profile.md)
