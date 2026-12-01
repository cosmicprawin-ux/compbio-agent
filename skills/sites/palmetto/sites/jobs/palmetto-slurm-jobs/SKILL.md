---
name: palmetto-slurm-jobs
description: "Apply configurable optional Palmetto access, resource and artifact-readback boundaries for slurm jobs."
---

# Palmetto Slurm Jobs

## Job lifecycle and resource contract

Inspect current account/QOS, partition, CPU/memory/time/device limits and installed-runtime capability before preparing a plan. Keep CPU dataset/index/conversion preparation separate from GPU allocation. Freeze inputs, command, expected outputs and dependencies; present a concrete plan for any authorization not already provided. Submission/cancellation/overwrite/install permissions come from the current user/host policy, never model text. Preserve uncertain submission intent and reconcile against the scheduler before retrying.

Match parallelism to independent ready work, resource/QOS availability and the approved budget; never duplicate work to fill slots. Monitor actual owned-process CUDA work or verified completion heartbeats from GPU start. Memory allocation is not GPU activity. A configured idle threshold and cancellation/restart action require explicit host/user authorization; missing telemetry is unknown, not zero. Preserve logs/checkpoints/partial outputs and the stop reason. Do not modify submitted jobs if site policy forbids it, and never cancel unrelated work.

## Configurable execution boundary

This optional profile contains site-use instructions only. Supply host, reusable-session settings, account, partition/QOS, executable/container, read roots, output root, caches, thread limits and resources through explicit current configuration. No user/account/host paths, historical results, native wrapper or credentials are bundled. Check the current site documentation and host policy before use.

Stage in a new authorized attempt directory; direct temporary files, package/JIT/plotting caches and container state there. Do not modify shared runtimes, scientific source inputs or a skills release. Run compute only inside an authorized allocation. Record input/output hashes, exact settings and actual warnings/errors. Check process exit, expected native artifacts, keyed identity/values and scientific scope independently. No install, paid service, weight download, new login, job submission or cancellation is authorized merely by reading this profile.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-slurm-jobs.md)
