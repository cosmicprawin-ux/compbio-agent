# Skills contract

CompBio Agent uses two independently pinned catalogs. Each catalog keeps stable skill IDs, relative entrypoints, and SHA-256 digests. The [workflow maps](../WORKFLOWS.md) and [MD task index](../MD_TASK_INDEX.md) link the guides across the two repositories.

| Catalog | Contents | Location |
| --- | --- | --- |
| Scientific | 353 skills for method choice, assumptions, interpretation, and scientific acceptance | Companion CompBio Skills release, under [`skills/`](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/README.md) |
| Operational | 58 general execution skills and 32 optional Clemson Palmetto skills | Bundled with CompBio Agent, under [`skills/`](../skills/README.md) in the checkout |

General execution skills describe environment checks, job and file procedures, and the evidence to inspect after a run. The Palmetto profile makes Clemson-specific skills discoverable and readable during chat. The Agent implements the executable tools, scheduler adapters, and exact-plan approval. Its [three CLI operating skills](../skills/README.md#operate-the-agent) provide separate guides that users select directly.

## Configure and verify

Use the CompBio Skills `0.2.1` checkout matching the catalog digest below. Set `skills_root` to the directory containing `catalog.json`. The [example configuration](../examples/config/local.example.json) records the digest in `skills_catalog_sha256`. The Agent uses its bundled operational catalog and pin automatically.

Scientific skill packages now live under `skills/`; `skills_root` still points to the repository root containing `catalog.json`. When adopting this layout, update the scientific pin in any existing local configuration and use the matching Agent version.

To update a configuration that points to the earlier combined library, change `skills_root` and `skills_catalog_sha256` to the scientific checkout and its digest. Keep the existing `run_root` and session name to resume the conversation.

From the Agent checkout, run the verifier. Adjust the checkout path if the repositories are in different directories.

```sh
compbio-agent verify-skills --skills-root ../compbio-skills \
  --sha256 af6154aeedc6559612baf3e89a82ee957cb36ad6f937c728d6b4bcf5e280956e
```

The command verifies the supplied scientific digest, the installed operational pin, and every indexed entrypoint in both catalogs. If the scientific digest is omitted, the Agent uses the scientific digest shown above. The bundled operational catalog `0.2.1` has SHA-256 `62eaa55d85f45d5b2784bf8e8094c3b73b29e3f650e026aafd90cd19a8b74690`. Verification includes the optional Palmetto entries.

To use a separately reviewed operational checkout, specify both `agent_skills_root` and `agent_skills_catalog_sha256` in the configuration. The verifier accepts the corresponding `--agent-skills-root` and `--agent-sha256` options.

## Read the retrieved guidance

The graph retrieves bounded excerpts with a skill ID, source path, line range, and passage digest. The model can search by task or read a skill by ID. Discovery uses lexical matches and targeted method aliases. Use the cited primary sources and the task's acceptance criteria to check scientific claims and results. Apply method changes in CompBio Skills and execution or site changes in CompBio Agent. Update each release and pin together when adopting a revised catalog.
