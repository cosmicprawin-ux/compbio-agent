---
name: database-bounded-public-lookup
description: "Plan small public scientific database lookups or documentation collection with explicit access, rate, pagination and storage limits."
---

# Bound public database lookups

Clarify whether the request needs documentation, a few metadata records, or actual scientific data. For the archived collection the scope was documents only: resource papers, selected reviews, manuals and useful public maintainer discussions. Do not turn documentation collection into dataset mirroring.

Read the provider's current documentation and terms before calling its API. Prefer a sufficient installed connector, then an official endpoint. Skill availability does not prove authentication, a free plan, or runtime readiness. Managed database/literature skills retain their own invocation and script contracts; this standalone guide does not override them.

Declare query, identifiers, fields, maximum records/pages, maximum response bytes, total budget and stop conditions before retrieval. Prefer small pages and cache exact request fingerprints with release/retrieval dates. Follow only documented pagination and stop at the chosen budget, even if next-page links remain. A documented full-export route is not permission to use it.

GET is usual for reads, but documented read-only POST queries can be valid (e.g. ChEMBL method override); inspect operation semantics. Encode SMILES and other structured identifiers with a URL encoder, not shell interpolation. Do not log credentials in URLs or receipts.

Honor provider limits and Retry-After. The saved NCBI EUtilities guidance limits unauthenticated aggregate-IP traffic to 3 requests/s (a shared node is still one external IP); do not create an account/key just to collect these docs. Stop on access challenges, paid/gated content or exhausted budgets. A later bounded retry for a documented transient failure needs a stop condition; no identity/cookie tricks.

For automated paper collections, use permitted repository services or publisher routes. The saved PMC policy explicitly prohibits systematic batches from its main website; inspect its current reuse policy and article-level rights. Public reading and an open protocol do not imply unrestricted redistribution.

Inspect extracted content: HTTP200 may be a login, CAPTCHA or JavaScript shell. Record metadata-only, blocked and failed receipts separately. PDF paths are documentary assets, not an instruction to preview them.

Read [public source metadata](../../../../citations/by-skill/database-bounded-public-lookup.md), especially NCBI, PMC and ChEMBL. No API endpoint was live-tested by this skill's offline checks.

## Scope and reuse decisions

The archived collection was documents-only; an explicitly requested few-record metadata lookup is a valid separate bounded scope when permitted by current provider/user rules. Keep named query/page/byte/rate budgets and source-specific semantics. Saved NCBI/PMC guidance is a dated policy snapshot; verify current provider policy for a new acquisition rather than treating this offline receipt as a live test.

## Release-sensitive applicability review (2026-11-29)

For an as-of review, store publication/release date separately from retrieval time and announcement date. A /latest or /current URL, package name, paper year or product edition does not by itself establish which release existed at the cutoff. Prefer dated release/tag metadata and versioned docs; label undated live pages and announced future changes explicitly. Preserve inconsistent or malformed source text rather than silently repairing it: the acquired UniProt notes contain placeholder UniParc counts, which must not become dataset-size evidence. A fresh byte-identical download can reuse an existing artifact while keeping its new retrieval receipt and source role. Do not change installed software or scientific qualification merely because newer documentation was found.

Sources: [official source 1](https://chembl.blogspot.com/2026/05/chembl-37-is-here-bigger-cleaner-and.html) · [official source 2](https://www.ebi.ac.uk/chembl/api/data/status.json) · [official source 3](https://ftp.uniprot.org/pub/databases/uniprot/current_release/relnotes.txt) · [official source 4](https://api.github.com/repos/pandas-dev/pandas/releases/tags/v3.0.0) · [official source 5](https://www.wwpdb.org/news/news?year=2024)

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/database-bounded-public-lookup.md)
