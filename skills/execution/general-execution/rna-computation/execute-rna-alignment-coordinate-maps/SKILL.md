---
name: execute-rna-alignment-coordinate-maps
description: "Run reproducible rna alignment and coordinate maps checks with isolated runtime, frozen inputs and native artifact readback."
---

# Portable execution

Use after the scientific input/interpretation gates pass. Create a fresh output folder, freeze/hash the actual inputs and source driver, and preserve original failures. Do not run writers into a frozen release.

New private ViennaRNA2.7.0/RNA-FM0.2.2/ptflops0.7.5 are isolated. ptflops is imported by RNA-FM even for this inference path; the missing-dependency attempt is preserved. Do not silently upgrade shared packages or use a current API against an older native binding.

Declare reference/query identity, strand, indexing and alignment representation before constructing coordinate maps. Preserve gaps, clipping, skipped regions and chain/segment boundaries; reject ambiguous or out-of-range mappings. Direct temporary/cache/output state to the caller-selected workspace and retain source-to-artifact identities.

A future GPU run requires demonstrated need, readyCPU staging and the user's existing actual-work/idle safeguards; model loading is not GPU computation. No training or paid API is authorized by this recipe alone.

Require successful exit, expected native objects and meaningful readback/negative controls. Check warnings, probability/index/shape identities, source/model settings and exact accepted paths. A file or catalog entry alone does not prove readiness or biological validity.

Scientific decisions live in [scientific skill](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/formats-and-mapping/rna-pairwise-alignment-coordinate-maps/SKILL.md). Site access/allocation belongs to the [Palmetto profile](../../../../sites/palmetto/palmetto/rna-computation/palmetto-rna-alignment-coordinate-maps/SKILL.md). [public source metadata](../../../../citations/by-skill/execute-rna-alignment-coordinate-maps.md) preserves original/accepted artifacts and explicit limits. New data or runtime versions require appropriate requalification.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/execute-rna-alignment-coordinate-maps.md)
