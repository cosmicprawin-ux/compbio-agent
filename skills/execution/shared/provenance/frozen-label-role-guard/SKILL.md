---
name: frozen-label-role-guard
description: "Validate frozen mutation records with a registry loaded from a pinned authoritative source, complete mutation identity and protected role checks. Use to reject caller relabeling and coherent alternate substitutions before archival evaluation."
---

# Source-bound mutation and role guard

Validate mutation identity against a pinned authoritative source as well as checking internal self-consistency. A coherent alternate mutation under the same record ID must fail the source-identity check.

Bind the authoritative dataset path, SHA256, schema and requested record IDs before loading a read-only registry with the selected implementation. Preserve the frozen source roles; a submitted table cannot redefine them. This package supplies the data-integrity contract, and the consuming runtime supplies its reader and validation implementation.

Compare parsed position/WT/mutant residues to the source, derive the expected mutant from source WT and residues, and verify original test roles, parent, label, finite predictions and uniqueness. Self-consistency of a requested mutation alone is insufficient. Unknown/unloaded records fail. Source hash is checked before and after registry loading.

Before fitting, use the same source-bound authority to reject original protected test roles for training/calibration/selection and historical validation relabeled as new calibration. A real train-role contract positive check performs no training. A role pass grants no execution or scheduler permission.

Check mutation/position/WT, task identity and protected role/registry consistency under explicit source hashes. Keep measured endpoint, unit/sign audit and any bootstrap/inference as separate required evidence; a binding-consistency pass cannot replace them.

## Scope and reuse decisions

Bind the selected dataset's source path/hash, parent naming, prediction columns and train/test policy in its validation receipt. A different dataset needs its own inspected source authority/schema and role contract; do not loosen the existing binder by accepting caller-supplied roles. A successful role/identity check is still separate from endpoint/sign/unit review and any authorized fit.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/frozen-label-role-guard.md)
