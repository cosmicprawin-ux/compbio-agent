---
name: palmetto-membrane-preparation-profile
description: "Palmetto CPU/GPU split profile for protein-bilayer assembly, orientation checks, and staged semi-isotropic membrane relaxation."
---

# Palmetto Membrane Preparation Profile

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) for assembly; `A100` (`work1`, `--constraint="gpu_type_a100_80gb&extension_avx512"`) for staged MD relaxation
- **Typical sizing:** Prep: 4–8 CPUs, 16–32 GiB RAM, 1–2 h; Relaxation: 1× `A100`, 4–8 CPUs, 16–32 GiB RAM, 2–6 h chained via `--dependency=afterok`
- **Staging & isolation:** Keep CHARMM-GUI/Lipid21 force-field inputs immutable; stage built `.gro`/`.psf`/`.top`/`.ndx` files in `${SCRATCH:-/tmp}` and verify CPU ISA compatibility before running GROMACS.

## Output Verification & Stop Conditions

- **Required checks:** Check semi-isotropic pressure coupling, water slab `>= 15–20 Å` above/below headgroups, lipid area-per-lipid sanity (~`60–68 Å²` for POPC), zero ring piercings, and positive owned-process GPU SM activity.
- **Stop / reject:** Stop on `SIGILL` (ISA mismatch), isotropic pressure coupling, or `LINCS WARNING` during early restraint release.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-membrane-preparation-profile.md)
