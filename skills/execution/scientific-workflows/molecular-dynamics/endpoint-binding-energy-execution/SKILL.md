---
name: endpoint-binding-energy-execution
description: "Prepare, execute when authorized, and audit version-bound Amber MMPBSA.py or gmx_MMPBSA endpoint binding-energy workflows with strict environment isolation and output verification."
---

# Execute or Audit an Endpoint Binding-Energy Workflow

Require the [scientific endpoint decision receipt](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/endpoint-mmpbsa-mmgbsa-review/SKILL.md), frozen topology/trajectory hashes, and exact installed tool versions (`MMPBSA.py` vs `gmx_MMPBSA`) before running.

## Environment Isolation and Execution Snippet

Always isolate Amber's Python runtime from external virtual environments to avoid mixed-NumPy or `parmed` import failures:

```sh
# Required before loading Amber module for MMPBSA.py
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
export PYTHONNOUSERSITE=1

# 1. Inspect installed version and verify atom-count parity first
MMPBSA.py --version
cpptraj -p complex.prmtop -y traj.nc -tl

# 2. Authorized serial run inside fresh attempt directory (avoid -make-mdins unless editing inputs)
MMPBSA.py -O -i mmpbsa.in \
  -sp solvated.prmtop -cp complex.prmtop -rp receptor.prmtop -lp ligand.prmtop \
  -y prod.nc -o FINAL_RESULTS_MMPBSA.dat -eo FINAL_RESULTS_MMPBSA.csv
```

## Sanity Checks and Contract Table

| Check | Expected condition | Stop / Reject trigger |
| --- | --- | --- |
| Mode selection | Read-only archive audit vs `-make-mdins` vs serial/MPI run | Do not run `-make-mdins` on read-only review (writes files) |
| Atom-count & mask parity | `N(complex) == N(receptor) + N(ligand)` with matching charge/radii (`PBRadii`) | Mismatched atom counts, wrong `igb`/radii pair, or stripped cofactors/ions |
| Frame sampling | Subsampled independent frames (`interval` > correlation time), exact `startframe`/`endframe` | Single-frame or un-imaged broken-molecule trajectories |
| Energetic sanity | Finite `DELTA TOTAL` (typically `-5` to `-60` kcal/mol for drug-like complexes), `Std. Dev.` reported | `NaN`, `***`, huge `+1000` kcal/mol clashes, or missing PB/GB convergence |

## Scope and Reuse Decisions

- Single-trajectory MM/PBSA or MM/GBSA estimates ignore large conformational reorganization unless three-trajectory or explicit entropy (`nmode`/`QH`/`IE`) terms are validated; do not equate endpoint scores with absolute experimental binding free energy.
- Reconcile installed AmberTools/Amber versions explicitly (Amber 24 vs Amber 2026 vs `gmx_MMPBSA` v1.6.3 have distinct defaults and flags).

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/endpoint-binding-energy-execution.md)
