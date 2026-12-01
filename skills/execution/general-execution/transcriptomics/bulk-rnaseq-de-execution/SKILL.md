---
name: bulk-rnaseq-de-execution
description: "Execute an isolated reproducible R/Bioconductor count-analysis workflow with staged dependencies, exact inputs, negative controls and preserved failures."
---

# Reproducible R count analysis
Keep this runtime skill separate from scientific design and site policy. Never change the scientific contrast, filtering or cohort merely to make software run.

1. Inspect available R, compiler and package versions read-only. Match the Bioconductor release to R; do not install the current release into an older runtime or upgrade a shared library. Inspect Imports/Depends, including recommended R packages that a minimal site installation can omit.
2. Stage exact public source archives before allocation. Capture URL, version, bytes, SHA256, license and DESCRIPTION/dependency metadata. Use an explicit private R library, temporary directory and cache. Run Rscript --vanilla, record .libPaths/sessionInfo and avoid startup hooks, automatic package updates and in-job network resolution.
3. Install dependencies in order into the private overlay, preserving compiler/install logs. Verify loaded package versions and archive/input hashes before the fit. A namespace check is a readiness gate, not proof of a scientific fit.
4. For an authorized fit, use the selected scientific count model with a version-matched inspected driver, frozen count/metadata identities, filtering, design, normalization/offset and contrast. Preserve sample order and non-estimable contrasts; record the actual function calls and native outcome. A dependency or configuration check does not execute that model.
5. Save complete results, filtering mask, model/contrast, normalization, metadata and session. Validate output dimensions, finiteness/P bounds, sample identity, contrast reversal and independent BH arithmetic. Keep synthetic schema tests distinct from native package evidence and biological interpretation.
6. Report resources, elapsed time, exit state and actual work. A smoke-test fit is not a performance benchmark. Keep source collection outside compute allocations.

Local instructions and exact site paths belong to the paired Palmetto profile. See [public source metadata](../../../../citations/by-skill/bulk-rnaseq-de-execution.md).

## Scope and reuse decisions

Dependency installation or compilation requires current authorization even inside a private overlay; an archive review or dependency inventory does not imply it. Reuse a compatible existing private library read-only where possible. Preserve the exact contrast/cohort and accepted outputs when correcting setup or readback; a changed runtime is a new scoped readiness claim.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/bulk-rnaseq-de-execution.md)
