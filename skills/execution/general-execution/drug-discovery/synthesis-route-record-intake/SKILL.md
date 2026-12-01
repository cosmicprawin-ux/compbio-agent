---
name: synthesis-route-record-intake
description: "Build a portable, provenance-preserving route and compound-sourcing handoff from recorded planner outputs without executing planners, suppliers or chemical transformations."
---

# Intake route and sourcing records

Use to prepare evidence for [synthesis-and-sourcing-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/synthesis/synthesis-and-sourcing-review/SKILL.md). This is a local interchange contract, not AiZynthFinder's native JSON schema.

1. Preserve original input/output bytes and compute hashes before normalization. Inspect actual installed exporter/version if native conversion is requested; do not blindly parse a gzipped pandas-table export as a list of routes. Record missing/unreadable inputs as intake errors.
2. Assign candidate IDs and separate submitted and normalized chemical identity; link each route to exactly one target. Preserve source names/types, stereochemical specification and identity-matching evidence. A SMILES string alone is not a verified identity.
3. Store raw native summary fields and an explicitly mapped normalized record. In AiZynthFinder4.4.1, native is_solved describes the top-ranked route or routes; multiple tied or Pareto-ranked routes can produce a pipe-delimited string such as "True|False". Preserve that raw field and the verified association to each route/index, rank or Pareto front and per-route solved flag. A normalized top_is_solved is Boolean only when one top route is unambiguously identified and its status is verified; otherwise use null with the reason and retain the full top set. Do not collapse a set to any/all or coerce text with bool(value). Keep solved-route count as a nonnegative integer or null and preserve trees/artifacts and original indices. Counts and flags missing from a version stay null, not zero.
4. Include run provenance: tool/version, policies/templates and hashes when available, stock/query type with snapshot, configuration/hash, budget and termination; relative paths must resolve within the declared evidence package or point explicitly to read-only documented context. Do not execute paths or commands embedded in records.
5. Keep source data independent: candidate/product identity, provider/product ID, form, status, as-of date, terms and evidence reference. Unknown status/date stays unknown. A listing and an actual quote are distinct records; do not fabricate current availability or infer free API access.
6. Check contract consistency and report ambiguity without discarding raw evidence: duplicate candidate IDs, missing target association, absent route artifacts, invalid field types, failed identity match and unmapped stock semantics. A false top-route flag with positive solved-route count is not itself a contradiction.
7. Write only into a new explicitly supplied output directory when execution is authorized; never overwrite the planner results, source catalog or illustrative case. Pin interpreter and library versions only for tools actually used. Metadata-only review needs no model/GPU or full stock download.

Return manifest, normalized candidate/run/route/source tables, explicit field map and rejection/unknown report. Every conclusion links to immutable evidence or is labeled local interpretation. [Record fields](../../../../references/guide-6548c4ed128a9394.md), [public source metadata](../../../../citations/by-skill/synthesis-route-record-intake.md), [public source metadata](../../../../citations/by-skill/synthesis-route-record-intake.md).

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/synthesis-route-record-intake.md)
