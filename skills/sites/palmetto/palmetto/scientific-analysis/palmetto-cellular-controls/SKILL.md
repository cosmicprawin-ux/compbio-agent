---
name: palmetto-cellular-controls
description: "Palmetto CPU analysis profile for cellular assay QC, plate/batch control audits, and replicate-consistency tables."
---

# Palmetto Cellular Controls

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 2–4 CPUs, 8–16 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Read assay plate maps and raw readouts from read-only inputs; write normalized QC tables and control plots (`MPLCONFIGDIR` in scratch) to a fresh attempt root.

## Output Verification & Stop Conditions

- **Required checks:** Verify positive/negative control separation (e.g., Z'-factor `>= 0.5` where applicable), missing-well flags, dose-response monotonicity/fit residuals, and strict finite JSON metrics.
- **Stop / reject:** Reject assays with unlabeled control wells, silent outlier deletion, or unflagged batch drift.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-cellular-controls.md)
