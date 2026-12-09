# CompBio Agent skills

CompBio Agent bundles a catalog of 65 general execution skills (including 7 setup and licensing guides) and 32 optional Clemson Palmetto skills. These operational guides cover environment setup, host readiness, job and file procedures, and artifact verification. Scientific methods come from the separately pinned CompBio Skills checkout.

| Guidance | Where to start |
| --- | --- |
| General execution | [Execution skills](execution/README.md) |
| Clemson Palmetto | [Site skill index](sites/palmetto/INDEX.md) |
| All operational skills | [Complete skill tree](TREE.md) |
| Scientific and execution workflows | [Workflow maps](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/WORKFLOWS.md) and [MD task index](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/MD_TASK_INDEX.md) |

The Agent searches its [operational catalog](catalog.json) with the external scientific catalog. Enable the Palmetto profile to include Clemson guidance during chat. The [skills contract](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/skills.md) describes the two pins and how to verify them.

## Operate the Agent

Use these three `SKILL.md` files directly for commands and behavior specific to the Agent. The executable CLI and its checks live in the [repository source](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/src/compbio_agent).

| Operating task | Start here |
| --- | --- |
| Check both catalogs and choose a local, generic Slurm, or Clemson Palmetto configuration | [Set up CompBio Agent](compbio-agent-setup/SKILL.md) |
| Start or resume a named session and inspect project evidence | [Run a project session](compbio-agent-project-session/SKILL.md) |
| Prepare, approve, or verify a CPU smoke plan through the Agent | [Work with a smoke plan](compbio-agent-smoke-plan/SKILL.md) |
