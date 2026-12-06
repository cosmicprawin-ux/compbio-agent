---
name: palmetto-antibody-workflow
description: "Palmetto CPU/GPU resource split for antibody numbering, CDR annotation, structure modeling, and antigen-interface evaluation."
---

# Palmetto Antibody Workflow

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) for numbering/QC; `A100` or `H100` (`work1`) for deep-learning structure modeling
- **Typical sizing:** Numbering/QC: 2–4 CPUs, 8–16 GiB RAM, 30 min; Structure inference: 1× `A100`/`H100`, 4–8 CPUs, 32–64 GiB RAM, 1–3 h; use `--array=0-(N-1)%10` for multi-clone panels
- **Staging & isolation:** Keep IMGT/Chothia numbering databases and model checkpoints read-only; run offline (`HF_HUB_OFFLINE=1`) with per-attempt cache directories.

## Output Verification & Stop Conditions

- **Required checks:** Verify heavy/light chain identity and numbering scheme consistency, CDR loop continuity, finite pLDDT/ipTM/interface buried surface area, and non-clashing antigen poses.
- **Stop / reject:** Reject runs with swapped H/L chain labels, missing framework residues, or 0 active GPU samples on GPU inference.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-antibody-workflow.md)
