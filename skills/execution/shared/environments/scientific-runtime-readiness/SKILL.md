---
name: scientific-runtime-readiness
description: "Check scientific runtime compatibility before execution, including Python, engine versions, libraries, hardware, model caches and isolated write locations."
---

# Scientific runtime readiness

1. Read the chosen scientific skill's input/output contracts and its linked tested profile. List the actual executable or interpreter, engine/library versions, force field or checkpoint revision, data formats and required CPU/GPU features.
2. Use an existing compatible environment where possible. Import checks and a tiny representative forward pass are different evidence levels: record which was actually checked. Python package names alone do not establish runtime readiness.
3. Check Python ABI, compiled dependencies, CUDA/driver compatibility where relevant, dtype, CPU instruction requirements, memory and storage. Set cache, temporary and bytecode destinations inside the authorized write root or disable writes when checking.
4. Retain separate environments for incompatible tools. Never upgrade a shared environment as an incidental repair. An isolated install still needs authorization where the current workflow does not already cover it.
5. Pin the environment and model/data revisions in the runtime profile. Keep access credentials outside receipts, retain upstream licenses and gate/terms requirements, and distinguish a cached checkpoint from an available paid hosted service.
6. Stage downloads, index construction and file conversion as CPU preparation. Allocate a GPU only when model execution is ready. Do not infer GPU work from allocated memory.
7. Record a bounded readiness result with known limits. Recheck compatibility when the interpreter, binary, hardware, model weights or scientific settings change.

New source-backed guidance from the existing offline-PLM and structure-runtime provenance skills and the user's isolation/compute policies. It supplies a checklist and no claim of universal tool compatibility.

## Scope and reuse decisions

For an inventory or status-only request, report declared availability and what has actually been checked; do not launch a forward pass, download or install merely to turn an unknown capability into a pass. A later authorized smoke should match the specific operation and intended host, using an isolated writable attempt.

## Release-sensitive applicability review (2026-11-29)

When porting a NumPy1.x profile to2.x, check compiled-extension ABI compatibility separately from successful Python package discovery. An ABI import error is an environment failure, not evidence that the scientific input is invalid. NumPy2 also changes scalar/type-promotion and copy=False behavior; declare intended dtypes and compare representative numerical outputs and serialized artifacts before reusing old tolerances or feature caches. Retain the validated1.x environment for its original profile when appropriate; do not repair a shared environment by an incidental upgrade.

Sources: [official source 1](https://numpy.org/doc/2.0/numpy_2_0_migration_guide.html) · [official source 2](https://api.github.com/repos/numpy/numpy/releases/tags/v2.0.0)

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-runtime-readiness.md)
