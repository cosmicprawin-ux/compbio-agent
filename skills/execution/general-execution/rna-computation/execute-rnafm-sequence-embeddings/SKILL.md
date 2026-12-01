---
name: execute-rnafm-sequence-embeddings
description: "Run reproducible rna-fm sequence embeddings checks with isolated runtime, frozen inputs and native artifact readback."
---

# Portable execution

Use after the scientific input/interpretation gates pass. Create a fresh output folder, freeze/hash the actual inputs and source driver, and preserve original failures. Do not run writers into a frozen release.

New private ViennaRNA2.7.0/RNA-FM0.2.2/ptflops0.7.5 are isolated. ptflops is imported by RNA-FM even for this inference path; the missing-dependency attempt is preserved. Do not silently upgrade shared packages or use a current API against an older native binding.

Bind checkpoint/tokenizer, sequence/alphabet normalization, attention/special-token masks, layer and represented residue axis to each feature export. Validate finite shapes and actual row identity after reopen; any solo/batch comparison must use the same features and precision. No embedding driver or model is supplied.

A future GPU run requires demonstrated need, readyCPU staging and the user's existing actual-work/idle safeguards; model loading is not GPU computation. No training or paid API is authorized by this recipe alone.

Require successful exit, expected native objects and meaningful readback/negative controls. Check warnings, probability/index/shape identities, source/model settings and exact accepted paths. A file or catalog entry alone does not prove readiness or biological validity.

Scientific decisions live in [scientific skill](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/language-models/rnafm-sequence-embeddings/SKILL.md). Site access/allocation belongs to the [Palmetto profile](../../../../sites/palmetto/palmetto/rna-computation/palmetto-rnafm-sequence-embeddings/SKILL.md). [public source metadata](../../../../citations/by-skill/execute-rnafm-sequence-embeddings.md) preserves original/accepted artifacts and explicit limits. New data or runtime versions require appropriate requalification.

## Typed IO and artifact state

A missing checkpoint is a readiness gap; this recipe does not authorize a download.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/execute-rnafm-sequence-embeddings.md)
