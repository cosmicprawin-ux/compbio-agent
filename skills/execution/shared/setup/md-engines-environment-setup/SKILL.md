---
name: md-engines-environment-setup
description: "Draft reviewable Conda/Mamba, CMake/CUDA, Lmod, or Apptainer setups for OpenMM, GROMACS, AmberTools, PLUMED, and trajectory libraries while directing licensed Amber pmemd or NAMD requests to official portals."
---

# Molecular Dynamics Engines Environment Setup

## Open-Source MD Stacks

| Engine / tool | Preferred installation channel | Post-install verification on target host |
| --- | --- | --- |
| OpenMM + PDBFixer + MDTraj | `conda-forge` (`examples/environments/openmm-md.yml`) | `python -c "import openmm; print([openmm.Platform.getPlatform(i).getName() for i in range(openmm.Platform.getNumPlatforms())])"` |
| GROMACS | Site `Lmod` module, official `CMake` + `nvcc` build (`-DGMX_GPU=CUDA`), or official container | `gmx --version` (verify SIMD instruction set and GPU support on a compute node) |
| AmberTools (`tleap`, `cpptraj`, `antechamber`, `MMPBSA.py`) | `conda-forge` (`ambertools`) or official AmberMD distribution | `tleap -h` and `cpptraj --version` |
| PLUMED | `conda-forge` (`plumed`, `py-plumed`) or patched GROMACS/OpenMM plugin build | `plumed info --version` |

## Architecture and Backend Pitfalls

- **CPU-only OpenMM trap:** Installing `openmm` on a CPU-only login node without specifying a CUDA virtual package (`__cuda` or `cuda-version`) can silently resolve a CPU-only build. Verify `CUDA` or `OpenCL` platform presence on a GPU node before production.
- **SIMD mismatch (`SIGILL`):** Do not compile GROMACS with `AVX_512` on a login node if compute nodes only support `AVX2_256`. Match `-DGMX_SIMD` to the target partition's lowest common CPU ISA.
- **macOS Apple Silicon:** OpenMM supports `OpenCL` and `CPU` platforms locally; use small equilibration tests locally and move multi-hundred-nanosecond production to CUDA GPUs when available.

## Licensed MD Engines (Official Portals Only)

- **Amber (`pmemd` / `pmemd.cuda`):** Licensed separately from open-source AmberTools; obtain directly from the official AmberMD portal (`https://ambermd.org/GetAmber.php`) or use an existing site HPC module. Open-source fallback: OpenMM or GROMACS.
- **NAMD:** Obtain official binaries or source directly from the UIUC NAMD portal (`https://www.ks.uiuc.edu/Development/Download/download.cgi?PackageName=NAMD`) under UIUC license terms. Open-source fallback: OpenMM or GROMACS.

Draft reviewable environment YAMLs and build scripts into the workspace; never run unattended installations or redistribute engine binaries.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/md-engines-environment-setup.md)
