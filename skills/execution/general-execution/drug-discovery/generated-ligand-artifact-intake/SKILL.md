---
name: generated-ligand-artifact-intake
description: "Audit small-molecule ligand files (SDF, MOL2, PDBQT, SMILES) for chemical sanitization, protonation, stereochemistry, conformer geometry, and receptor-frame docking readback."
---

# Generated Ligand Artifact Intake

## Chemistry Sanitization and Docking-Prep Check

Preserve raw input bytes (`.sdf`, `.mol2`, quoted isomeric SMILES, or exact PubChem CID) alongside every prepared `.pdbqt` file. Verify sanitization, formal charge, stereocenters, and finite 3D coordinates before docking or pose comparison:

```sh
# RDKit chemistry & 3D geometry sanity audit (CPU-only)
python -c "
from rdkit import Chem
import math
mol = Chem.SDMolSupplier('ligand.sdf', removeHs=False)[0]
assert mol is not None, 'RDKit sanitization failed'
Chem.SanitizeMol(mol)
conf = mol.GetConformer()
coords = [conf.GetAtomPosition(i) for i in range(mol.GetNumAtoms())]
assert all(math.isfinite(c.x) and math.isfinite(c.y) and math.isfinite(c.z) for c in coords)
print('atoms:', mol.GetNumAtoms(), 'heavy:', mol.GetNumHeavyAtoms(), 'charge:', Chem.GetFormalCharge(mol), 'smiles:', Chem.MolToSmiles(mol, isomericSmiles=True))
"
# Verify PDBQT atom count and Vina score table consistency
grep -E "^(ATOM|HETATM)" docked.pdbqt | wc -l
grep -E "^REMARK VINA RESULT:" docked.pdbqt | head -n 5
```

## Intake Contract and Sanity Table

| Audit check | Pass criterion | Stop / Reject trigger |
| --- | --- | --- |
| Identity & sanitization | Clean RDKit sanitization, single intended component (no stray salts/solvents), preserved stereochemistry | Unspecified chiral centers silently flipped or multi-fragment salt left attached |
| Protonation & tautomers | Explicit target pH (e.g. `pH 7.4`) protonation state & integer formal charge recorded | Missing hydrogens or contradictory charge between SDF and PDBQT |
| Same-graph pose RMSD | Symmetry-aware heavy-atom RMSD in receptor frame (typical redocking pass `<= 2.0 Å`) | Computing same-ligand RMSD across different molecular graphs or after ligand superposition |
| Docking score range | Finite Vina score (e.g. `-16` to `-5` kcal/mol depending on pocket), matching log & PDBQT remarks | Positive/clashing scores (`> 0`), 0-byte PDBQT, or treating docking score as experimental affinity |

## Scope Boundary

`INTAKE COMPLETE` certifies provenance, chemical parsing, and readback integrity only—not synthetic accessibility, ADMET safety, or experimental binding affinity. Keep raw files untouched rather than silently repairing invalid structures.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/generated-ligand-artifact-intake.md)
