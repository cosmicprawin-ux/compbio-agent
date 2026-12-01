---
name: antibody-workflow-execution
description: "Reproduce isolated antibody workflow checks with explicit native versus synthetic scope."
---

# Antibody workflow execution

Use a separate writable working directory and inspect actual package/Python requirements before installation. Reuse scientific runtimes read-only and do not upgrade them in place.

The public mmCIF is immutable input; generated reports are separate.

Native: Biopython1.84 parsing and entity/observed-residue identity mapping, plus NumPy geometry. Synthetic: normalized numbering/pairing, interface-role assertions, uncertainty and potential-motif contracts. Not native: ANARCI/ANARCII numbering, ImmuneBuilder inference/relaxation or TAP scoring. The normalized numbering helper is not a raw engine-output adapter.

Check the selected ANARCII/ImmuneBuilder release's actual Python, model, numbering and relaxation dependencies, including components beyond a minimal package dependency list. Use a separately authorized compatible environment/assets and verify a forward result plus numbering/structure semantics before scientific use. This package supplies no numbering/prediction engine or weights.

Preserve original sequence, input/output files, domain/chain maps, versions, source snapshots and negative controls. A synthetic passing count is not an antibody accuracy benchmark.

The normalized coordinate-map helper operates on one preselected chain/domain. Every normalized numbered row must declare the same scheme. It enforces unique author residue-number/insertion keys, canonicalizes numeric author IDs, and requires consistent author-chain IDs if supplied; callers must bind omitted chain IDs explicitly.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/antibody-workflow-execution.md)
