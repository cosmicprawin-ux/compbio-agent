---
name: manifest-task-binding
description: "Bind immutable task IDs to array indexes or strided shards before running a scientific batch."
---

# Bind manifests to arrays and shards

Freeze a stable unique task manifest and its order before dispatch. A zero-based array, a one-based line lookup and strided sharding are different contracts.

Verify assignment coverage and uniqueness without executing tasks. Bind manifest content as well as file location; reordering it changes the plan even if the number of tasks stays constant. Use a separate version for changed inputs or sharding and preserve successful/active work.

Keep assignment, resource selection and submission separate. A selected manifest reader resolves records only; site authorization, scheduler policies and duplicate-submission recovery belong to the selected execution profile. A historical launcher is evidence of an earlier mapping, not permission to submit it now.

For a Slurm array, bind each manifest task through SLURM_ARRAY_TASK_ID and the declared index convention. Scheduler job-number order, start order and completion order can differ from array-index order, particularly after requeue. Reconcile results by the array and task IDs plus the frozen manifest version. [Slurm array identity and ordering](https://slurm.schedmd.com/job_array.html#env_vars)

## Helper and output

Apply the manifest/index/shard checks described above to exact caller-supplied task identities and ordered content hashes. Return accepted/rejected records and unmet identity gates; no callable manifest or scheduler helper is provided.

## Related methods and tested scope

[scientific-job-lifecycle](../../jobs/scientific-job-lifecycle/SKILL.md), [palmetto-slurm-jobs](../../../../sites/palmetto/sites/jobs/palmetto-slurm-jobs/SKILL.md).

## Scope and reuse decisions

Return the frozen mapping and coverage/uniqueness audit without dispatch when that is the request. If only pending owned tasks need a new array/shard plan, preserve completed/active task identities and create a new manifest version; assignment checks alone do not approve cancellation or resubmission.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/manifest-task-binding.md)
