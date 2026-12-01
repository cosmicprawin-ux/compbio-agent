---
name: variant-drug-evidence-intake
description: "Assemble a portable variant–compound evidence ledger with reference, background, assay, source-lineage and prediction provenance before drug-response interpretation."
---

# Intake variant–drug evidence

Prepare existing records for [variant-aware-drug-response](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/variant-response/variant-aware-drug-response/SKILL.md). This is an evidence contract, not a native CIViC/GDSC/PRISM parser or a model runner.

1. Preserve raw files and source accessions/release identifiers, then record hashes and actual reader/tool versions. Inspect the supplied format before normalization; missing fields stay explicit. Keep clinical assertions, preclinical measurements and predictions in separate typed records.
2. Bind each row to a stable observation ID and complete variant/reference/background identity. Retain genome/transcript/build only when relevant to the requested nucleotide join; a protein-only mapping may proceed with validated protein/construct references. Record one-to-many, reference-mismatch and unmapped residues.
3. Carry target species, isoform/construct/fusion, chain/residue mapping, assayed background and phase/haplotype evidence. Do not merge differently engineered backgrounds or label unphased mutations a cis double mutant. Link unresolved candidates without silently choosing one.
4. Resolve compound IDs through a declared chemical/form policy; preserve source names, salts, stereochemistry and combination therapy membership. Link every observation to the specific target/variant, compound or combination, biological system and comparator.
5. Preserve raw endpoint, units, relation, value and uncertainty plus the normalization map. Keep censored values and assay limits; distinguish missing from zero. Preserve dose/time, readout, assay/construct/cell context and replicate type before deriving a comparison.
6. Bind model outputs separately: checkpoint/code, sequence or structure conditioning, preprocessing, state and score definition/direction. Record whether multi-mutant values were observed, modeled jointly or approximated. No prediction becomes a measured response through joining.
7. Preserve source evidence type/direction/significance and bibliographic/experiment lineage, including database relays and conflicting classifications. Deduplication must not invent independent samples; raw and normalized rows remain traceable.
8. Return accepted mappings/normalizations, unresolved joins, unsupported comparisons and an evidence package manifest. Write any authorized derivative only in a new explicit output directory; inputs and existing run/environment remain unchanged. No API credentials, network query, installation or scheduler action is implied.

[Record contract](../../../../references/guide-64ef614c506862dc.md) · [public source metadata](../../../../citations/by-skill/variant-drug-evidence-intake.md) · [public source metadata](../../../../citations/by-skill/variant-drug-evidence-intake.md). Native parsing, HGVS/liftover/alignment, PLM inference, MD and biological validation require their own actual compatible runtime and evidence.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/variant-drug-evidence-intake.md)
