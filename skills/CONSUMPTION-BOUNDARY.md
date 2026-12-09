# Consuming CompBio Agent execution skills

A consumer reads a pinned library release or managed read-only copy. Schema-1 [catalog.json](catalog.json) connects stable IDs, layer labels, relative file paths, and SHA-256 digests. Preserve the layer and qualification when loading an entry. [Workflow routes](navigation/workflows.json) reference stable IDs so a release can reorganize paths while retaining identity.

This catalog supplies 65 portable execution procedures and 32 optional Palmetto profiles (97 operational skills). Scientific method skills (372 verified skills, 469 combined) are supplied by the separate [CompBio Skills catalog](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/catalog.json). Consumers supply the model, software, runnable operations, authorization, state, caches, output storage, and validation. Load only the guidance relevant to the task. A task about interpretation can use the scientific layer alone. A local operation can pair it with portable execution. A task on Clemson Palmetto can also load the applicable profile and apply current site and user permissions.

Bind actual inputs, units, versions, and acceptance checks to each requested operation. Preserve evidence of what ran and what was verified. See [library usage](USAGE.md) and [qualification](QUALIFICATION.md).
