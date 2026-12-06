---
name: palmetto-allostery-analysis
description: "Palmetto CPU resource profile, scratch staging, and verification checks for trajectory-based residue network and allosteric communication analysis."
---

# Palmetto Allostery Analysis

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–8 CPUs, 16–64 GiB RAM (scales with frame count and residue-pair matrix size), 1–4 h walltime
- **Staging & isolation:** Keep large `.xtc`/`.nc`/`.dcd` trajectories read-only on project storage; write imaged C-alpha subsets and correlation matrices to `${SCRATCH:-/tmp}` attempt directories. If invoking Amber `cpptraj`, isolate Python env (`unset PYTHONPATH PYTHONHOME VIRTUAL_ENV; export PYTHONNOUSERSITE=1`).

## Output Verification & Stop Conditions

- **Required checks:** Verify whole-protein PBC imaging (no `> 5 Å` C-alpha jumps), exact residue-index map, strict finite RFC 8259 JSON outputs (`allow_nan=False`), and sensitivity across contact cutoffs (`4.5–8.0 Å`).
- **Stop / reject:** Stop if trajectory is un-imaged across PBC or if disconnected allosteric paths are silently dropped.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-allostery-analysis.md)
