---
name: execute-single-cell-raw-read-count-handoff
description: "Execute and verify the single-cell RNA handoff in a compatible isolated CPU runtime."
---

## Single-cell read-to-count handoff procedure

Bind supplied FASTQ/read groups or existing raw-count artifacts to assay chemistry, barcode/UMI read layout, library/capture identity, reference/annotation and counting software/version. Distinguish raw droplets, called cells, corrected counts, normalized values and embeddings. Preserve original barcode suffixes and feature identifiers; record source-to-native identity maps and explicit duplicate/collision handling.

For a separately authorized quantification, choose a compatible native implementation and freeze whitelist, read layout, alignment/multimapping and UMI/gene-assignment settings. Keep metrics and raw/filtered matrices linked to the same input/reference. Validate sparse matrix dimensions/orientation, finite nonnegative counts, feature/barcode order, conservation under explicit filtering and source sample/capture identity after reopening. A synthetic/read-layout check is not native assay accuracy. For an existing matrix audit, perform only the applicable readback; missing capture metadata must not be fabricated to pass intake. No raw-read quantifier or native driver is bundled.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/execute-single-cell-raw-read-count-handoff.md)
