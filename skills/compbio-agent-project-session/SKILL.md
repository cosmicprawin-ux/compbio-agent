---
name: compbio-agent-project-session
description: Start or resume a named CompBio Agent CLI session and review evidence from a project file or retrieved skill. Use for CompBio follow-ups, session isolation, or provenance checks.
---

# Run a CompBio Agent project session

Use `compbio-agent chat --config CONFIG --session SESSION`. For a single scripted turn, add `--message QUESTION --json`. Resume with the same configured `run_root` and session name. Use a distinct session for unrelated tasks.

- Give the Agent only the project directories needed for the task through `readable_roots`. Use an empty list when the task only needs skill guidance. The [setup guide](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/setup.md) explains config paths, chat modes, and the terminal controls.
- For a follow-up, name the prior objective or the exact file when multiple artifacts are plausible. Ask the Agent to identify which facts came from the skill and which came from the artifact. Check file identity, captured bytes, truncation, and the digest where returned.
- For a software manual, use the [optional documentation reader](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/browsing.md) after the operator reviews the exact public URL. Keep the source URL and returned evidence with any version-sensitive claim.

The session stores bounded recent dialogue and compact evidence records. For a result that depends on a prior run, combine the method and acceptance criteria from the [companion scientific catalog](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/skills.md) with the matching [general execution guidance](../execution/README.md). Use the [Palmetto profile](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/slurm.md) when the work is on that cluster.
