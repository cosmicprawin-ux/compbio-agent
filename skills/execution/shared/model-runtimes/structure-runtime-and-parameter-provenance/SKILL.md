---
name: structure-runtime-and-parameter-provenance
description: "Audit structure-prediction and docking runtimes, checkpoints, chemical dictionaries, MSA/template provenance, and strict pose-recovery metrics."
---

# Structure Runtime and Parameter Provenance

## Pre-Inference Audit and Pose-Recovery Check

Separate CPU MSA/template/chemical-dictionary preparation from GPU inference. Freeze model commit/version, checkpoint SHA-256, template date cutoff, and random seeds before running:

```sh
# 1. Record input & checkpoint identity (CPU stage)
sha256sum input.json input.fasta > INPUTS.sha256

# 2. Strict pose-recovery contract check (RMSD < cutoff; reject NaN/bool/negative)
python -c "
import json, math
rec = json.load(open('pose_summary.json'))
rmsd, cutoff = rec['rmsd_angstrom'], rec['cutoff_angstrom']
assert not isinstance(rmsd, bool) and math.isfinite(rmsd) and rmsd >= 0.0
assert not isinstance(cutoff, bool) and math.isfinite(cutoff) and cutoff > 0.0
print('recovered:', rmsd < cutoff, 'rmsd_A:', rmsd, 'cutoff_A:', cutoff)
"
```

## Provenance and Acceptance Table

| Dimension | Required Record | Stop / Reject Trigger |
| --- | --- | --- |
| Model & weights | Exact model family (`AF3`, `Boltz-2`, `Chai-1`, `ESMFold`, `Vina`, `HADDOCK3`), version, checkpoint hash | Unversioned weights or mismatched input JSON/YAML dialect |
| Temporal cutoffs | Record training cutoff, template-date cutoff, and database snapshot separately | Treating a date-only split as proof of chemical/sequence novelty |
| CPU vs GPU split | Run MSA/template search (MMseqs2/Jackhmmer/HHblits) on CPU; inference on GPU | Holding GPU allocation during >20 min CPU database searches |
| Pose recovery | Strict `RMSD < cutoff` (e.g., `< 2.0 Å`), finite non-negative float, receptor-frame alignment | `RMSD == cutoff` counted as pass, boolean/NaN values, or ligand-only fit |

## Model and Runtime Details

See [public source metadata](../../../../citations/by-skill/structure-runtime-and-parameter-provenance.md) for architecture notes and upstream license boundaries. Preserve all ranked candidates and ranking criteria; missing manifest fields are incompatibilities to resolve, never metadata to invent.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/structure-runtime-and-parameter-provenance.md)
