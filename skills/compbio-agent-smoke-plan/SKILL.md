---
name: compbio-agent-smoke-plan
description: Use CompBio Agent to prepare a registered CPU smoke plan, review the exact approval and scheduler receipt, or verify the expected artifact. Applies to the mock scheduler, generic Slurm, and Clemson Palmetto profiles.
---

# Work with a CompBio Agent CPU smoke plan

Use the same `--config CONFIG --session SESSION` for preparation, approval, and verification. Check whether the configuration selects mock or native scheduling before interpreting any receipt. The [Slurm guide](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/slurm.md) covers the generic and Clemson profiles, required site values, and complete commands.

| Operation | CLI subcommand and operation-specific arguments |
| --- | --- |
| Prepare and inspect | `prepare-smoke --job-name JOB_NAME` |
| Approve the reviewed plan | `approve --plan-id PLAN_ID --authorize-plan PLAN_ID` |
| Read scheduler state | `status --job-id JOB_ID` |
| Check the output | `verify-artifact --plan-id PLAN_ID` |

Review the generated script and sealed plan ID before seeking approval. Run native approval only after the operator authorizes that exact plan and the configuration enables native submission. Use the recorded `job_id` for scheduler status. A repeated approval can reuse an existing receipt. If the receipt has no confirmed job ID, reconcile the submission state before any retry.

Report the scheduler receipt and artifact verification separately. This registered CPU template checks the runtime and output handling. For a scientific calculation, combine the applicable [scientific method](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/skills.md) with [general execution guidance](../execution/README.md). Add the [Palmetto site layer](../sites/palmetto/INDEX.md) when using that profile.
