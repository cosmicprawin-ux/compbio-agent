---
name: palmetto-target-engagement-profile
description: "Palmetto CPU evidence-integration profile for CETSA/TPP/NanoBRET/proximity-assay target engagement tables and curve-fit verification."
---

# Palmetto Target Engagement Profile

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 2–4 CPUs, 8–32 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Keep raw proteomics/luminescence tables read-only; isolate plotting/R/Python caches inside the attempt scratch directory.

## Output Verification & Stop Conditions

- **Required checks:** Verify compound ID/concentration mapping, replicate melting-temperature ($\Delta T_m$) or $EC_{50}$ confidence intervals, vehicle controls, and finite curve-fit diagnostics.
- **Stop / reject:** Reject curve fits lacking vehicle/DMSO controls, unit declarations, or explicit flagging of non-converged/partial curves.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-target-engagement-profile.md)
