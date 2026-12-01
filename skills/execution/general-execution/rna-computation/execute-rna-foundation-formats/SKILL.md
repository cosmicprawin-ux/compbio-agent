---
name: execute-rna-foundation-formats
description: "Execute isolated rna representations and file integrity checks with pinned inputs, runtimes, native artifact readback and explicit limits."
---

## RNA representation readback procedure

Start from the requested representation and explicit biological/file identity. For mmCIF/sequence readback, preserve model/chain/entity mapping, modified-base identity and numbering rather than treating atom categories as equivalent biological sequences. For CT/dot-bracket, declare allowed pairing/pseudoknot syntax and compare sequence length, indices, pair symmetry and representation limits. For SAM/BAM-derived fields, preserve declared tags/coordinates and distinguish supplied control fields from measured assay evidence. For matrices, compare ordered feature/cell identities, orientation, count/normalization representation and numerical precision after reopen/export. Use only compatible separately authorized readers. This is supplied-artifact inspection, not RNA structure prediction, read mapping or biological validation; a complete end-to-end rerun is unnecessary for a readback request.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/execute-rna-foundation-formats.md)
