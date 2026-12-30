---
name: membrane-protein-preparation-execution
description: "Prepare and verify protein-membrane MD systems with explicit lipid leaflet composition, orientation, periodic box geometry, and relaxation readback checks."
---

# Membrane Preparation Execution Contract

## System Audit and Geometry Verification

Bind protein orientation (e.g., OPM/PPM tilt), leaflet lipid counts, water/ion composition, and compatible lipid/protein force-field files (e.g., CHARMM36m or Amber Lipid21) before building or relaxing the bilayer:

```sh
# Verify atom counts, lipid composition, box vectors, and coordinate finiteness
python -c "
import MDAnalysis as mda, numpy as np
u = mda.Universe('system.psf', 'system.pdb')
print('atoms:', len(u.atoms), 'box(A):', u.dimensions)
assert np.isfinite(u.atoms.positions).all(), 'Non-finite coordinates!'
"
# GROMACS semi-isotropic grompp preflight (zero unreviewed warnings)
gmx grompp -f step6.0_minimization.mdp -c step5_input.gro -r step5_input.gro -p topol.top -n index.ndx -o em.tpr -maxwarn 0
```

## Quantitative Membrane Sanity Table

| Parameter | Typical Sanity Range | Stop / Reject Trigger |
| --- | --- | --- |
| Periodic box (`X, Y, Z`) | Water layer `>= 15–20 Å` above/below lipid headgroups; `X == Y` for square bilayer | Water slab too thin (periodic image interaction) or missing box vectors |
| Pressure coupling | Semi-isotropic (`pcoupltype = semiisotropic` in GROMACS; `ntp = 2` in Amber) | Isotropic coupling distorting bilayer thickness/area |
| Area per lipid (APL) | ~`60–68 Å²` for pure POPC at 300–310 K (lipid-dependent) | Rapid collapse (`< 45 Å²`) or tearing/void formation (`> 85 Å²`) |
| Lipid/protein clashes | Zero ring piercings; decreasing potential energy during staged restraint release | `LINCS WARNING`, ring-pierced lipids, or `NaN` forces |
| CPU ISA / runtime gate | Run builder/engine on compatible CPU instruction set (e.g., `extension_avx512` for AVX-512) | `SIGILL` is an environment gate, not invalid membrane input |

## Scope Boundary

Successful bilayer assembly and short restrained relaxation confirm geometry and numerical stability only—multi-hundred-nanosecond equilibration of APL, bilayer thickness, and lipid lateral diffusion remains a separate scientific check.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/membrane-protein-preparation-execution.md)
