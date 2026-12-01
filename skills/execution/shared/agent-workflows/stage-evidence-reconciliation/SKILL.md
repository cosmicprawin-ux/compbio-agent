---
name: stage-evidence-reconciliation
description: "Reconcile attempt-specific plans, scheduler/process outcomes and scientific acceptance before releasing a workflow stage."
---

# Reconcile attempt evidence and scientific stage gates

Identify the exact attempt, inputs/configuration and expected acceptance evidence before interpreting status. Folder READMEs can describe an earlier milestone; in-flight allocation snapshots can legitimately say RUNNING inside a later final result. Reconcile those scopes instead of choosing a filename or timestamp alone.

Keep native command exit, batch outcome, exported artifacts and scientific acceptance separate. Require verified artifacts before making a scientific rejection/acceptance claim.

Bind any next-stage authorization to the applicable frozen plan and current user scope, including authorization already supplied for that workflow. A failed required scientific gate stays closed despite successful commands. When a submission receipt is ambiguous, inspect the existing owned job/receipt before considering another dispatch. A reconciliation receipt records evidence and eligibility. The consuming runtime supplies authentication and execution permissions.

## Helper and output

Apply the plan/receipt/authorization reconciliation checks described above to exact attempts, inputs and verified artifacts. Report unmet scientific gates independently of process exit; evidence review neither dispatches work nor grants release permission.

## Related methods and tested scope

[scientific-job-recovery-receipts](../../jobs/scientific-job-recovery-receipts/SKILL.md), [scientific-run-receipts](../../provenance/scientific-run-receipts/SKILL.md), [archived-scientific-result-reuse](../../provenance/archived-scientific-result-reuse/SKILL.md).

## Scope and reuse decisions

Evidence reconciliation produces a plan-bound eligibility receipt only; it performs no dispatch. Apply actual user/site authorization at any effect boundary. Reconcile a missing/ambiguous submission receipt with authoritative current ownership/status before repeating submission; an older status snapshot cannot prove a new attempt ran.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/stage-evidence-reconciliation.md)
