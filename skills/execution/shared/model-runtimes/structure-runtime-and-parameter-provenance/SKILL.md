---
name: structure-runtime-and-parameter-provenance
description: "Check structure-model code, checkpoint, chemical dictionary, MSA/template assets and execution environment as a compatible release."
---

Installed environment and source revisions, model/checkpoint inventory, parameter terms, feature/data pipeline settings and resource plan.

1. Resolve the model family/version and compatible input/feature schema, then inspect exact runtime versions and parameter hashes.
2. Separate CPU alignment, database/index preparation and feature conversion from GPU inference; reuse only caches bound to compatible sequence, chemistry and configuration.
3. Confirm actual readiness levels independently: imports, weight loading, GPU placement, forward pass, export/readback and scientific endpoint validation.
4. Preserve seeds, numerical/kernel settings, runtime receipts and original artifacts; check owned GPU work rather than treating allocated memory as computation.

## Model and runtime details

[public source metadata](../../../../citations/by-skill/structure-runtime-and-parameter-provenance.md) for architecture, release differences, examples and the tested boundary.

The initial documentation wave did not establish a separate forward pass. The linked later receipts separately record CPU featurization/config audit and a reduced ten-residue ESMFold2 full-release H100 forward/PDB export (one loop, one diffusion sample,16steps). That engineering profile is not default-quality inference, accuracy validation or current-host readiness.

Public code and model-weight terms may differ. Installation does not authorize new downloads, gated terms or paid services. Use existing local resources within the current task authorization.

### Portable contract checker

Apply the identity, field-type, finiteness and output-schema checks with a separately selected compatible implementation. Metadata validation does not calculate molecular geometry, run a predictor, certify chemical identity or establish scientific accuracy. Missing manifest fields are incompatibilities to resolve.

Pose summaries require finite, nonnegative RMSD values and a finite, positive caller-declared cutoff in angstroms; boolean values are invalid. Recovery uses the strict convention `RMSD < cutoff`: zero RMSD passes a positive cutoff, while an RMSD exactly at the cutoff does not. Invalid numeric inputs are rejected before ranked or oracle summaries.

## Scope and reuse decisions

Treat checkpoint training cutoff, query template cutoff and actual database snapshot as separate dates. Bind role/sample/input hashes, chemistry, checkpoint, search/template provenance and output schema before cache reuse. Preserve all ranked candidates and selection reason; absent identity fields are incompatibilities to resolve, not permission to invent metadata.

When carrying a published comparison, retain its exact model release/commit and protein-plus-ligand similarity/task-subset definitions. A date-only holdout is not proof of chemical independence and an old benchmark rank is not a newer release's qualification. These are source-specific reproducibility details, not universal biological eligibility filters.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/structure-runtime-and-parameter-provenance.md)
