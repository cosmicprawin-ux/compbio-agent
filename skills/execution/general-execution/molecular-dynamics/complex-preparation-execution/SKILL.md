---
name: complex-preparation-execution
description: "Prepare and verify protein-ligand or protein-protein MD complex topologies and coordinates with explicit protonation, charge, box, and atom-order checks."
---

# Complete-Complex Preparation Execution Contract

## Preparation and Verification Commands

Freeze input structure hashes, protonation states, retained cofactors/waters, and force-field versions before running builders. Never assume residue offsets survive topology construction—solvent and ions are often appended after solute blocks.

```sh
# GROMACS topology/coordinate parity & zero-warning grompp dry check
gmx pdb2gmx -f clean_protein.pdb -o processed.gro -p topol.top -ff amber99sb-ildn -water tip3p
gmx editconf -f processed.gro -o boxed.gro -c -d 1.0 -bt dodecahedron
gmx grompp -f em.mdp -c solv_ions.gro -p topol.top -o em.tpr -maxwarn 0

# Amber topology sanity check (atom count, net charge, box, finite coords)
cpptraj -p complex.prmtop -y complex.rst7 -tl
python -c "import openmm.app as app; p=app.AmberPrmtopFile('complex.prmtop'); print('atoms:', p.topology.getNumAtoms())"
```

## Quantitative Acceptance Checks

| Check | Target / Pass Criterion | Stop / Reject Trigger |
| --- | --- | --- |
| Atom & residue parity | Coordinate atom count == topology atom count; chain/ligand order mapped | Off-by-one atoms, missing heavy atoms, duplicated altlocs |
| Net charge & ionic strength | Integer net charge (`0.000 ± 1e-4 e` after neutralizing ions), declared salt conc. (e.g. `0.15 M`) | Non-integer total charge (`|q - round(q)| > 1e-3`) |
| Periodic box & padding | Minimum solute-to-box-edge distance `>= 1.0 nm` (`10 Å`), `box_dim > 2 * r_cutoff` | Periodic self-image contact or missing box vectors |
| File format integrity | Inspect binary headers (`NetCDF` vs ASCII `.rst7`), non-zero bytes | Trusting filename suffix alone or passing 0-byte files |
| Minimization readiness | Max force `< 1000 kJ/(mol·nm)` (GROMACS) or finite decreasing potential energy | `NaN`/`Inf` energies or severe steric clashes (`Fmax > 1e6`) |

## Scope Boundary

Topology construction and energy minimization verify structural and parameter completeness only—they do not establish equilibrated conformational sampling or biological binding affinity.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/complex-preparation-execution.md)
