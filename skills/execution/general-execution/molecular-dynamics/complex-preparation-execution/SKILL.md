---
name: complex-preparation-execution
description: "Reproduce and qualify isolated complex-preparation artifacts and failures."
---

## Complete-complex preparation execution contract

Freeze component identities, residue/atom maps, retained waters/cofactors, protonation/termini, ligand chemistry and compatible force-field/parameter versions before construction. Record each stage's actual composition and coordinate/topology relationship. Do not infer correspondence from residue offsets: a constructor may place solvent after all protein/ligand blocks.

Use separately authorized native construction and validation tools with explicit inputs and fresh outputs. Read file signatures/metadata rather than trusting suffixes; NetCDF and ASCII restart roles need distinct readers. Validate component counts, mapped atom order, finite coordinates, box, charge and complete parameter assignment against the declared stage. A zero-byte output or error-bearing native log is not a valid handoff. Reopen topology and coordinates together and retain unresolved assignments. Native construction, minimization mechanics and scientific physical validity remain separate. No native driver or earlier output is included.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/complex-preparation-execution.md)
