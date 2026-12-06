---
name: palmetto-single-cell-representation
description: "Palmetto CPU/GPU profile for HVG selection, PCA, kNN graph construction, Leiden clustering, and UMAP/embedding reproducibility on AnnData objects."
---

# Palmetto Single-Cell Representation

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`) for `< 250k` cells; `A100` (`work1`) only for GPU-accelerated RAPIDS/scVI on very large atlases
- **Typical sizing:** CPU: 4–8 CPUs, 16–64 GiB RAM, 30–120 min; GPU (if RAPIDS/scVI): 1× `A100`, 8 CPUs, 32–64 GiB RAM
- **Staging & isolation:** Pin `scanpy`/`anndata`/`leidenalg`/PyTorch versions and random seeds; keep `adata.layers['counts']` raw counts intact alongside normalized `adata.X`.

## Output Verification & Stop Conditions

- **Required checks:** Verify finite PCA/UMAP coordinates, explicit HVG count & flavor (`seurat_v3` on raw counts), clustering resolution stability, and preserved cell-barcode order.
- **Stop / reject:** Reject representations computed on un-normalized raw counts or with missing random-seed/package-version provenance.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-single-cell-representation.md)
