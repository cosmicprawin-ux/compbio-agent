---
name: generated-ligand-artifact-intake
description: "Inspect and bind existing generated-ligand files to exact chemistry, model/conditioning provenance, coordinate frames, stage IDs and complete attempt counts before downstream scientific review."
---

# Intake generated-ligand artifacts

Use for an existing generation/design export, including graph-only molecules and pocket-conditioned 3D candidates. Produce an auditable intake receipt; this portable contract does not launch inference, install software, download weights or make a scientific selection.

Read [the evidence contract](../../../../references/guide-ab7b42e42ac17405.md) for fields and failure handling. Treat input files as immutable. Work only in a separately authorized output location using existing compatible readers; preserve raw bytes and record hashes before any conversion. Do not unpickle or execute untrusted model exports for inspection; use a safe documented export or flag the unsupported format.

1. Identify attempt/run/sample IDs, intended count, output paths/digests and record boundaries. Reconcile attempted, emitted, parsed, reconstructed, invalid, duplicate, filtered and selected records, allowing explicit unknown stages. Missing outputs or logs are missing evidence, not zero failures. Count molecular states, conformers/poses and runs separately.
2. Bind generator/code revision, checkpoint identity when supplied, resolved parameters/seed, conditioning inputs and preprocessing, split/training/reference provenance and any oracle used during optimization. Record unknowns. Do not manufacture model provenance from a folder name or infer training independence from a dataset title.
3. Read back exact chemical graph/state and coordinates when applicable. Record toolkit/version, parsing/sanitization outcomes, fragments, bond orders, formal charge, isotopes and stereo (defined, undefined, and coordinate-inferred where supported). Preserve the supplied graph and each standardized derivative with an explicit transformation ledger and parent ID. A PDB/coordinate-only export without authoritative bond orders is insufficient for exact graph acceptance.
4. Bind target/receptor state, chains/residues, waters/cofactors/metals and pocket definition. Record coordinate units/frame, original-to-centered and other transforms with direction/convention, atom correspondence and supported conditioning selectors. Test finite coordinates and frame correspondence using declared mappings; if unresolved, hold spatial comparisons while preserving supported graph-only intake. A ligand-only alignment cannot certify a receptor-frame pose.
5. Keep raw generated, reconstructed, minimized, rescored and redocked artifacts separate, with parent/child IDs and stage-specific scores. Bind score name, units, direction, software/model and endpoint, plus failures and rank-selection rule. A missing score is not zero and a Vina score is not a measured Kd. Keep native rank alongside any retrospective reference-based rank.
6. Return accepted aspects, rejected records, quarantined/unsupported artifacts, unknown fields and downstream restrictions. `INTAKE COMPLETE` means provenance/readback sufficient for its declared use; it does not mean chemically plausible, independent, synthesizable or experimentally active. Provide separate `INCOMPLETE`/`UNSUPPORTED` reasons where evidence is missing. Keep files available for later scientific review rather than repairing them silently.

For same-graph reference pose comparison, require chemically approved stereo-respecting symmetry maps and a receptor-derived frame relation before reporting RMSD. For a new graph, label same-ligand RMSD inapplicable. Scientific plausibility, novelty/diversity, leakage, uncertainty, feasibility and multiobjective prioritization belong in `ligand-design-proposal-review` or a suitable equivalent review.

Return the receipt and artifact/attempt/chemical-state ledgers with hashes, transformations and limitations. Do not imply execution permission or a particular machine/runtime; a future execution needs its actual authorized environment and site policy.

Qualification: authored evidence contract and bounded hypothetical checks only; no generator, chemistry engine, job, model or native affinity validation was run.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/generated-ligand-artifact-intake.md)
