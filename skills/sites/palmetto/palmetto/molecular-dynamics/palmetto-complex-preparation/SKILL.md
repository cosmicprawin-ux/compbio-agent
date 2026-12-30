---
name: palmetto-complex-preparation
description: "Palmetto CPU staging profile for protein-ligand and protein-protein MD topology construction, solvation, neutralization, and pre-GPU minimization."
---

# Palmetto Complex Preparation

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) before GPU production
- **Typical sizing:** 2–4 CPUs, 4–16 GiB RAM, 15–60 min walltime (0 GPUs); chain GPU equilibration/MD via `--dependency=afterok:<prep_id>`
- **Staging & isolation:** Stage input `.pdb`/`.sdf`/`.mol2` files in a fresh attempt directory; redirect force-field and OpenMM/Amber temporary caches locally. Use `--constraint=extension_avx512` if invoking AVX-512 GROMACS binaries for `grompp` or CPU minimization.

## Output Verification & Stop Conditions

- **Required checks:** Confirm coordinate/topology atom-count parity, integer net charge (`0.000 ± 1e-4 e`), minimum `>= 1.0 nm` box padding, zero unreviewed `grompp` warnings, and finite decreasing potential energy (`Fmax < 1000 kJ/(mol·nm)`).
- **Stop / reject:** Never allocate a GPU for `pdb2gmx`/`tleap`/`pdbfixer`/solvation; reject non-integer charges or 0-byte `.tpr`/`.prmtop` files.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-complex-preparation.md)
