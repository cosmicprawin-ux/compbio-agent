---
name: transcriptomics-r-python-setup
description: "Provision separate Python (Scanpy, AnnData, Salmon, CellTypist) and R/Bioconductor (DESeq2, edgeR, tximport, SoupX, miloR) environments with conda-forge and bioconda to prevent shared-library ABI clashes."
---

# Transcriptomics R and Python Environment Setup

## Why Separate Python and R Environments

Installing Python single-cell packages (`scanpy`, `anndata`, `leidenalg`, `torch`) alongside R/Bioconductor (`r-base`, `bioconductor-deseq2`, `bioconductor-edger`, `bioconductor-milor`) inside one Conda environment frequently triggers `libstdc++`, `libcurl`, `libxml2`, or BLAS/OpenBLAS solver conflicts.

Use two dedicated starter templates from `examples/environments/`:

1. **Python transcriptomics and quantification (`examples/environments/transcriptomics-py.yml`):**
   `python=3.11`, `scanpy`, `anndata`, `leidenalg`, `python-igraph`, `salmon`, `fastp`, `multiqc`, `scipy`, `pandas`.
2. **R / Bioconductor differential expression and correction (`examples/environments/transcriptomics-r.yml`):**
   `r-base>=4.3`, `bioconductor-deseq2`, `bioconductor-edger`, `bioconductor-tximport`, `bioconductor-apeglm`, `r-soupx`, `bioconductor-milor`, `r-data.table`, `r-ggplot2`.

Connect stages cleanly across environments via immutable on-disk handoff files (`.tsv`/`.csv` count matrices, Salmon `quant.sf`, or `.h5ad` / Matrix Market `.mtx` exports) rather than fragile `rpy2` in-process bridges when reproducibility matters.

## R Isolation Hygiene

- Set `R_LIBS_USER=""` and `R_PROFILE_USER=""` in batch scripts so user home-directory R packages compiled against a different R version cannot shadow the Conda environment.
- Pin `channel_priority: strict` with `conda-forge` listed before `bioconda`.

## Verification Commands

```sh
# Python environment
python -c "import scanpy, anndata; print(scanpy.__version__, anndata.__version__)"
salmon --version

# R/Bioconductor environment
R_LIBS_USER="" Rscript -e "for (p in c('DESeq2','edgeR','tximport','SoupX','miloR')) cat(p, as.character(packageVersion(p)), '\n')"
```

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/transcriptomics-r-python-setup.md)
