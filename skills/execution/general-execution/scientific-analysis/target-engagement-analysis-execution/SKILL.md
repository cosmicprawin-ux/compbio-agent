---
name: target-engagement-analysis-execution
description: "Reproduce bounded target-engagement analysis checks with explicit runtime, experimental design, source-version and native-execution scope."
---

# Target-engagement execution

Use an isolated work directory and preserve source artifacts and raw matrices. The checked Python 3.10.14 runtime has NumPy 1.26.4 and SciPy 1.13.1. R/Rscript were not found on the checked PATH; this does not prove that no R module exists elsewhere.

For a channel-mapping control, select a compatible implementation and record its exact input and validation scope. Channel-mapping checks alone do not execute a thermal-profile analysis.

A future native TPP/TPP2D/NPARC run needs a version-matched R/Bioconductor environment, pinned package/dependency receipt, native example data and recorded code. Match the release page to the installed package and use the corresponding vignette. Do not upgrade an existing environment or assume that newer release metadata validates old commands. FragPipe-Analyst README declares R>=4.4 and other prerequisites; it was not installed or served.

Stage raw-MS conversion/search and sample-design curation separately from downstream fitting. Keep native tool logs and invalid-input controls. Treat published numerical thresholds and example completeness filters as version/design-specific. Report scheduler/ETL/fitting time separately; the short synthetic test time is not a proteomics or model benchmark.

No installation, GPU, new weights or scheduler job was required for these bounded checks. Native R packages and biological validation remain explicit follow-ups.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/target-engagement-analysis-execution.md)
