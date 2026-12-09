---
name: docking-and-cheminformatics-setup
description: "Set up isolated conda-forge and bioconda environments for RDKit, Meeko, AutoDock Vina, Smina, GNINA, OpenBabel, PROPKA, PoseBusters, HADDOCK3, and DiffDock with clear CPU vs GPU separation."
---

# Docking and Cheminformatics Environment Setup

## Recommended Two-Tier Separation

1. **CPU Cheminformatics and Classical Docking (`examples/environments/docking-chem.yml`):**
   Install `rdkit`, `vina` (AutoDock Vina v1.2+ CLI and Python bindings), `meeko`, `openbabel`, `propka`, `scipy`, and `pandas` from `conda-forge` using `micromamba` or `mamba`. Keep this stack lean so receptor/ligand preparation, protonation, conformer generation, and PoseBusters geometry checks run cleanly on laptops and HPC CPU nodes.
2. **GPU ML Docking (GNINA, DiffDock):**
   Keep GPU-accelerated ML docking tools in a separate environment or Apptainer container so CUDA/PyTorch/Boost dependencies never break your CPU RDKit/Meeko environment:
   - **GNINA:** Obtain official prebuilt Linux binaries or official Docker/Apptainer images from the upstream `gnina/gnina` GitHub repository and verify `gnina --version` on a target GPU node.
   - **DiffDock / HADDOCK3:** Follow official upstream installation instructions in a dedicated virtual or Conda environment; verify PyTorch/PyG CUDA compatibility inside a compute allocation.

## Quick Verification Checklist

```sh
python -c "import rdkit, meeko; print('RDKit:', rdkit.__version__)"
vina --version
obabel -V
```

- Verify `mk_prepare_ligand.py` and `mk_prepare_receptor.py` resolve from the active environment (`which mk_prepare_ligand.py`).
- Check that RDKit and NumPy major versions do not conflict (especially when mixing older `pip` cheminformatics wheels with NumPy 2.x).

## Open-Source Fallbacks and Boundaries

- When commercial docking suites (Glide, GOLD, FRED, MOE) are unavailable, use AutoDock Vina + Meeko + RDKit for physics-based docking and GNINA + PoseBusters for ML-rescored pose auditing.
- Draft reviewable YAML files and preparation scripts into the workspace; never run unattended installations or redistribute third-party binaries.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/docking-and-cheminformatics-setup.md)
