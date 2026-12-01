---
name: execute-bulk-rnaseq-transcript-aware-import
description: "Execute and verify the bulk-import RNA handoff in a compatible isolated CPU runtime."
---

## Transcript-aware bulk import procedure

Bind each supplied quantification file to its sample/library and frozen reference transcript set. Inspect the actual quantifier format/version and transcript identifiers; compare source rows, effective lengths, abundance and estimated-count fields without rounding fractional estimates. Preserve exact transcript-to-gene mapping, identifier-version and duplicate/ambiguous mapping policies. Check complete sample/file coverage and join cardinality before aggregation.

For an independently authorized tximport or equivalent import, declare the importer version and countsFromAbundance/length-offset choices. Distinguish estimated counts, TPM and effective lengths; do not pass TPM as raw counts or apply length correction twice. Whole-transcript effective-length correction is inappropriate for 3-prime-tagged counts without that length bias. A supplied length matrix alone does not justify an offset; retain the assay-specific count/offset policy. Reopen returned matrices with ordered gene/sample identities and verify dimensions, finite/nonnegative values, source sums and declared exclusions. Inferential replicates are optional only under an explicit uncertainty policy; their absence is not a universal dropInfReps rule. A migration from another quantifier needs source-specific mapping, not renamed columns. Hand off counts, effective-length/offset context, model design and unknowns to the scientific DE skill. No quantifier/parser or native driver is bundled.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/execute-bulk-rnaseq-transcript-aware-import.md)
