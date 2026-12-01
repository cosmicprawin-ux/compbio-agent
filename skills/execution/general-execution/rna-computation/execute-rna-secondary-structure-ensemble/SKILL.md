---
name: execute-rna-secondary-structure-ensemble
description: "Run reproducible rna secondary structure and ensembles checks with isolated runtime, frozen inputs and native artifact readback."
---

# Portable execution

Use after the scientific input/interpretation gates pass. Create a fresh output folder, freeze/hash the actual inputs and source driver, and preserve original failures. Do not run writers into a frozen release.

New private ViennaRNA2.7.0/RNA-FM0.2.2/ptflops0.7.5 are isolated. ptflops is imported by RNA-FM even for this inference path; the missing-dependency attempt is preserved. Do not silently upgrade shared packages or use a current API against an older native binding.

Select the actual MFE/partition/suboptimal/constraint operation, parameter file and sequence/modification convention. Reopen its native pairing/probability artifacts and compare indexed sequence/structure consistency under that operation; no language-model output or driver from another task can substitute for it.

A future GPU run requires demonstrated need, readyCPU staging and the user's existing actual-work/idle safeguards; model loading is not GPU computation. No training or paid API is authorized by this recipe alone.

Require successful exit, expected native objects and meaningful readback/negative controls. Check warnings, probability/index/shape identities, source/model settings and exact accepted paths. A file or catalog entry alone does not prove readiness or biological validity.

Scientific decisions live in [scientific skill](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/secondary-structure/rna-secondary-structure-ensemble-computation/SKILL.md). Site access/allocation belongs to the [Palmetto profile](../../../../sites/palmetto/palmetto/rna-computation/palmetto-rna-secondary-structure-ensemble/SKILL.md). [public source metadata](../../../../citations/by-skill/execute-rna-secondary-structure-ensemble.md) preserves original/accepted artifacts and explicit limits. New data or runtime versions require appropriate requalification.

## Typed IO and artifact state

Keep temperature in Celsius and retain the native units with every thermodynamic value. In ViennaRNA2.7.0, single-sequence `exp_params.kT` is in cal/mol, whereas reported ensemble free energies are in kcal/mol. Divide that native kT by 1000 before combining it with kcal/mol energies in a Boltzmann factor; record betaScale and the conversion. Comparative partition parameters include a sequence-count factor and require their own model-specific normalization rather than this single-sequence rule. Preserve Turner2004, parameter files and dangles settings with the arrays. The short dangles0 enumeration and public dangles2 RNA are separate model settings. [Pinned native parameter definitions](https://github.com/ViennaRNA/ViennaRNA/blob/v2.7.0/src/ViennaRNA/params/params.c).

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/execute-rna-secondary-structure-ensemble.md)
