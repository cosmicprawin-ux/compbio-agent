---
name: bulk-rnaseq-design-audit-execution
description: "Run and record deterministic bulk RNA-seq identity, design-rank and archive-lineage checks with isolated outputs and reusable input hashes."
---

Freeze the input count and metadata checksums before execution. Use a compatible Python/NumPy runtime with bytecode disabled and private temporary/cache/output directories; do not modify the source matrix or existing runtime.

The same-library partition helper sums only explicitly matching library/source/condition/reference/feature identities and records partition membership; separate library preparations stay separate. It raises on ambiguous identifiers and invalid numeric inputs. The model builder supports additive explicit categorical and continuous terms; interactions, random effects and package-native fitting need their own implementation and validation.

## Writable layout before a rerun

The linked scripts are immutable source references. An unrelated private output directory or changed cwd does not redirect either writer.

Inputs may be explicitly bound read-only; the scripts and every __file__-derived report target must resolve into the intended writable copy. Inspect the exact current code paths and verify its pinned input hashes before execution. A reviewed explicit path/output adaptation in that copy is an alternative; changing only cwd or assuming an unsupported --out flag is not.

The auditor refuses changed inputs. A new study requires a new explicit reviewed audit; do not weaken the identity checks.

Source references for inspection, not instructions to run the archive in place:

Freeze input hashes, keyed sample/library/unit metadata, model terms and contrasts before audit. Test exact joins, rank/estimability and representative invalid cases on that declared contract. Changed source inputs require a new reviewed audit, not weakened identity gates; examples do not establish study power or biological validity.

Record command, script/input/runtime versions, start/end time, exit code and reports. Preserve failures before a correction. A test PASS qualifies the named invariant and illustrative case only; it does not prove a native DESeq2/edgeR fit, power or biological accuracy. Small checks need no large installation or GPU allocation. Use the separate site profile for cluster scheduling.

See [public source metadata](../../../../citations/by-skill/bulk-rnaseq-design-audit-execution.md) for the completed run and boundaries.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/bulk-rnaseq-design-audit-execution.md)
