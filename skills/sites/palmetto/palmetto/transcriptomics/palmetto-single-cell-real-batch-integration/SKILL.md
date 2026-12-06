---
name: palmetto-single-cell-real-batch-integration
description: "Palmetto CPU/GPU profile for multi-sample single-cell batch integration (`Harmony`, `BBKNN`, `scVI`/`scANVI`) with mixing vs bio-conservation metrics."
---

# Palmetto Single-Cell Real Batch Integration

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) for Harmony/BBKNN; `A100` (`work1`) for `scVI`/`scANVI` variational training
- **Typical sizing:** CPU: 8 CPUs, 32–96 GiB RAM, 1–3 h; GPU (`scVI`): 1× `A100`, 8 CPUs, 32–96 GiB RAM, 1–4 h with owned-process GPU watchdog
- **Staging & isolation:** Stage validated QC `.h5ad` with explicit `batch_key` and raw counts layer before requesting GPU; write integrated embeddings (`obsm['X_scVI']`/`X_pca_harmony`) to a new `.h5ad`.

## Output Verification & Stop Conditions

- **Required checks:** Report both batch-mixing and biological-conservation metrics (e.g., iLISI/cLISI or ASW batch vs celltype), finite latent tensors, and positive GPU activity for neural integrators.
- **Stop / reject:** Stop if biological condition is confounded with `batch_key` (over-correction risk) or if `scVI` is fed log-transformed floats instead of raw counts.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-single-cell-real-batch-integration.md)
