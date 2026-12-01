---
name: compound-priority-table-intake
description: "Turn supplied compound and endpoint tables into a traceable lead-prioritization handoff with identity mappings, assay contexts, bounds, missingness and reconciliation receipts."
---

# Intake a compound-priority table

Use for preparing or auditing supplied evidence, before scientific ranking. Work with available local table tools; this contract does not require a chemical toolkit, hosted API, cluster, model or new installation. Read [public source metadata](../../../../citations/by-skill/compound-priority-table-intake.md) for provenance and the boundary between source guidance and this local schema.

Preserve source files unchanged and record byte hashes, filenames, sheet/range or row IDs, extraction/parser version and any row filters. For a screenshot or prose-only input, retain the transcription and ambiguous cells; do not fabricate a file hash or claim machine-verified extraction. Put derived outputs separately.

Use long-form observations plus a compound mapping table. Accept equivalent columns when mapped explicitly:

- Compound: stable compound/sample ID, original source ID and supplied representation, chemical/form and stereochemistry status, plus any normalized-parent mapping with its declared policy and evidence. Keep unresolved or one-to-many identity links explicit.

Identifier agreement is not chemical validation. Do not merge stereoisomers, unresolved mixtures or different tested formulations through an undocumented parent rule.
- Observation: stable observation ID; compound/sample ID; source row and assay/document IDs; target species/construct or matrix; endpoint; original relation/value/unit; normalized relation/value/unit and explicit transform; conditions (for example pH, temperature, substrate/ATP, incubation/readout); replicate group/type; measured/predicted flag; uncertainty definition/support; validity/comments; missing reason. Fields may be unknown, but must not acquire invented values.
- Prediction supplement, when supplied: model/version, feature or input identity policy, applicability evidence, training/calibration/evaluation provenance, interval level/type and relevant domain-shift caveats. Preserve missing metadata as such.

Check join cardinality and record counts before pivoting. A compound can have many assays/replicates; use explicit keys rather than a many-to-many merge that multiplies evidence. Record input counts, mapped/unmapped IDs, duplicate citations, independent replicate groups, conflicting measurements, missing cells, excluded rows and output counts. Keep raw and normalized values linked. Convert units only with known dimensional meaning and required context; unknown units block that conversion, not the whole inventory.

Keep `=`, `<`, `<=`, `>`, `>=`, interval and missing states distinct. A censored result is an observation with a bound, not an exact value or an absent assay. Never replace an unmeasured panel cell with zero, inactivity or a predicted value presented as measured. Preserve endpoint names across log transforms; a common p-scale does not make assays equivalent. Flag suspicious unit-scale differences for source review rather than silently correcting them.

Produce: normalized observations, compound mapping, an endpoint/assay dictionary, missingness/conflict/exclusion tables, and a receipt with transforms, counts, hashes and unresolved questions. A wide decision view may be derived using a declared replicate policy; retain the underlying records. Mark each objective `comparable`, `not comparable`, or `unreviewed` with supporting context. Unresolved identities block their joins and compound-level ranking; missing conditions limit the affected comparisons while remaining data can be handed off.

Handoff the decision contract and tables to `lead-series-prioritization`. State which checks ran and which require chemical/assay expertise. This intake does not certify sample purity, assay comparability, model calibration, synthetic feasibility or clinical suitability. Reconcile only within the user's authorized files and scope.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/compound-priority-table-intake.md)
