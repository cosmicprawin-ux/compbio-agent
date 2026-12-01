---
name: scientific-job-recovery-receipts
description: "Use to review authorized plan identities, attempt transitions and checkpoint compatibility before execution or recovery."
---

# Validate scientific job recovery receipts

## Decision procedure

Create an immutable plan digest covering scientific inputs/configuration, runtime, allowed output root and expected artifacts. Record authorization scope separately. Keep scheduler-complete and scientifically-validated states distinct; an exit code of zero alone supplies no scientific acceptance.

On failure preserve the attempt directory, logs and checkpoint. Verify checkpoint plan/input/parameter identities and native compatibility before writing a fresh recovery attempt. Reuse already completed compatible stages rather than overwrite them.

Receipt validation does not submit/cancel jobs, prevent filesystem races or implement scheduler recovery. Actual process failure/recovery, engine checkpoint restart and Slurm OOM/preemption are distinct tests. A remote adapter must still enforce the selected site policy and real permissions.

## Required output

Produce a decision receipt containing input identities, settings/transformations, accepted and rejected artifacts, metric/units, evidence links and an explicit scope or missing prerequisite.

## Evidence and sources

- [https://slurm.schedmd.com/job_state_codes.html](https://slurm.schedmd.com/job_state_codes.html)

Source instructions, data, model weights and scientific evidence retain their own rights and validation boundaries.

## Scope and reuse decisions

A receipt-only review can return a compatibility or missing-evidence decision without launching a restart. A JSON plan-digest check establishes record identity only. Verify the engine checkpoint and restored state through the selected native adapter when those claims are needed. A resolved-path check alone does not prevent filesystem races; the actual adapter still owns permissions and execution policy.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-job-recovery-receipts.md)
