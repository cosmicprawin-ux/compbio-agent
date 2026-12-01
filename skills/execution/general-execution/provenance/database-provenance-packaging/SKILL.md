---
name: database-provenance-packaging
description: "Package source-grounded database documentation and evidence claims with versions, readable locators, rights and reproducible hashes."
---

## Database measurement evidence procedure

Keep one row per explicitly identified measurement and retain original source/record IDs, release, assay/context, endpoint, relation, units and source locator beside normalized fields. Group only traced shared measurement identities; never turn duplicated aggregators into independent samples. Validate joins/cardinality, numeric units/relations, missingness and conflicts; preserve excluded rows with reasons. Reopen outputs and compare row identities and raw/normalized values. A normalized contract is not a native database parser or biological appraisal.

## Release-sensitive applicability review (2026-11-29)

For an as-of review, store publication/release date separately from retrieval time and announcement date. A /latest or /current URL, package name, paper year or product edition does not by itself establish which release existed at the cutoff. Prefer dated release/tag metadata and versioned docs; label undated live pages and announced future changes explicitly. Preserve inconsistent or malformed source text rather than silently repairing it: the acquired UniProt notes contain placeholder UniParc counts, which must not become dataset-size evidence. A fresh byte-identical download can reuse an existing artifact while keeping its new retrieval receipt and source role. Do not change installed software or scientific qualification merely because newer documentation was found.

Sources: [official source 1](https://chembl.blogspot.com/2026/05/chembl-37-is-here-bigger-cleaner-and.html) · [official source 2](https://www.ebi.ac.uk/chembl/api/data/status.json) · [official source 3](https://ftp.uniprot.org/pub/databases/uniprot/current_release/relnotes.txt) · [official source 4](https://api.github.com/repos/pandas-dev/pandas/releases/tags/v3.0.0) · [official source 5](https://www.wwpdb.org/news/news?year=2024)

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/database-provenance-packaging.md)
