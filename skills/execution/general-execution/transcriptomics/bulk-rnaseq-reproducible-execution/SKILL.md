---
name: bulk-rnaseq-reproducible-execution
description: "Stage, preflight, execute and audit isolated RNA-seq QC and quantification without conflating tool readiness, synthetic validation and biological evidence."
---

# Reproducible bulk RNA-seq execution

Use the scientific read/QC, reference and quantification skills first. This package handles reproducible execution and recovery.

1. Inventory existing tools and immutable illustrative case. Record the exact executable/container identity, version, CPU compatibility and availability surface. A module listing or wrapper definition is not proof that the runtime exists where the job will run. Never overwrite shared environments to obtain readiness.
2. Stage complete inputs and a ready immutable command before resource allocation. Use task-owned output, temporary and cache paths, including container and JVM temp/user-home properties; do not redefine shell HOME. Record actual runtime and command, upstream license/provenance and download scope. Reuse existing images without registry pulls if already present.
3. Run the least expensive native readiness probe, then index, quantification and QC only after their dependencies pass. Independent tasks may run concurrently. Count/read QC/index outputs are ordinary owned artifacts; shared compute-only image receipts are path/hash/version/availability records, not copied materials.
4. Preserve raw compressed hashes, derived relationships and index lineage. Verify FASTQ structure/pair identity/roles and reference/tx2gene compatibility. Preserve native logs, command JSON and all native library fields. Unit schema/arithmetical controls and native tools are separate evidence categories.
5. Treat a failing final audit separately from a native tool failure. Keep original scripts and logs. Diagnose the exact stage, preflight a narrow correction and reuse passing immutable outputs. Never change illustrative case or round estimates merely to force a pass.
6. Handoff includes job/run identity, exit state, elapsed/resource accounting, exact commands/versions, input/output hashes, representation semantics, illustrative case scope, unresolved gates and safe reuse instructions.

Keep an automatically selected library type, observed read orientation and independent protocol evidence in separate fields. If only an audit fails, inspect preserved native outputs before proposing a new end-to-end computation; no workflow or biological completion is implied by a configuration check.

Evidence: [public source metadata](../../../../citations/by-skill/bulk-rnaseq-reproducible-execution.md), [public source metadata](../../../../citations/by-skill/bulk-rnaseq-reproducible-execution.md), [public source metadata](../../../../citations/by-skill/bulk-rnaseq-reproducible-execution.md), [public source metadata](../../../../citations/by-skill/bulk-rnaseq-reproducible-execution.md), [public source metadata](../../../../citations/by-skill/bulk-rnaseq-reproducible-execution.md).

## Scope and reuse decisions

If native quantification/QC completed and only the audit failed, reopen the exact preserved outputs before proposing a rerun. Keep automatic selected library type, observed orientation and independent protocol evidence in separate fields. The toy read illustrative case's uncertainty or quality warning must not trigger unrequested trimming, estimate rounding or new full-workflow execution.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/bulk-rnaseq-reproducible-execution.md)
