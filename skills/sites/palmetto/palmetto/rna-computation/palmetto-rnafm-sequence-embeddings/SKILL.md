---
name: palmetto-rnafm-sequence-embeddings
description: "Palmetto GPU inference profile for offline RNA-FM sequence embedding extraction with CPU tokenization staging and watchdog monitoring."
---

# Palmetto RNA-FM Sequence Embeddings

## Palmetto Resource Profile

- **Compute tier:** `A100` (`work1`) for batched embedding inference (CPU-only for FASTA QC)
- **Typical sizing:** 1× `A100`, 4 CPUs, 16–32 GiB RAM, 30–120 min; shard large libraries with `--array=0-(N-1)%8`
- **Staging & isolation:** Load cached RNA-FM weights offline (`HF_HUB_OFFLINE=1`, `TORCH_HOME` in scratch); enforce RNA-FM max context length (`1024` nt) explicitly before GPU launch.

## Output Verification & Stop Conditions

- **Required checks:** Confirm finite `(N, L, 640)` or pooled embedding tensors (`torch.isfinite`), exact sequence-ID ordering, dtype record, and positive owned-process GPU SM activity.
- **Stop / reject:** Reject silent truncation beyond model token limit, NaN embeddings, or unconfirmed GPU utilization.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-rnafm-sequence-embeddings.md)
