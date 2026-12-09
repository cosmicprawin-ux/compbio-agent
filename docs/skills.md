# Skills contract

CompBio Agent uses two independently pinned catalogs. Each catalog keeps stable skill IDs, relative entrypoints, and SHA-256 digests. The [workflow maps](../WORKFLOWS.md) and [MD task index](../MD_TASK_INDEX.md) link the guides across the two repositories.

| Catalog | Contents | Location |
| --- | --- | --- |
| Scientific | 372 skills across 35 curated workflows for method choice, assumptions, interpretation, and scientific acceptance | Companion CompBio Skills release, under [`skills/`](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/README.md) |
| Operational | 65 general execution skills (including 7 setup and licensing guides) and 32 optional Clemson Palmetto skills | Bundled with CompBio Agent, under [`skills/`](../skills/README.md) in the checkout |

General execution skills describe environment checks, job and file procedures, and the evidence to inspect after a run. The Palmetto profile makes Clemson-specific skills discoverable and readable during chat. The Agent implements the executable tools, scheduler adapters, and exact-plan approval. Its [three CLI operating skills](../skills/README.md#operate-the-agent) provide separate guides that users select directly.

## Configure and verify

Use the CompBio Skills `0.4.0` checkout matching the catalog digest below. Set `skills_root` to the directory containing `catalog.json`. The [example configuration](../examples/config/local.example.json) records the digest in `skills_catalog_sha256`. The Agent uses its bundled operational catalog and pin automatically.

Scientific skill packages now live under `skills/`; `skills_root` still points to the repository root containing `catalog.json`. When adopting this layout, update the scientific pin in any existing local configuration and use the matching Agent version.

To update a configuration that points to the earlier combined library, change `skills_root` and `skills_catalog_sha256` to the scientific checkout and its digest. Keep the existing `run_root` and session name to resume the conversation.

From the Agent checkout, run the verifier. Adjust the checkout path if the repositories are in different directories.

```sh
compbio-agent verify-skills --skills-root ../compbio-skills \
  --sha256 ee9f828c37c6eff10711c9dd4101c54e04e7c2f663f634646511b5f3ccf43f24
```

The command verifies the supplied scientific digest, the installed operational pin, and every indexed entrypoint in both catalogs (`469` combined entries: `372` scientific + `97` operational). If the scientific digest is omitted, the Agent uses the scientific digest shown above. The bundled operational catalog has SHA-256 `7044ca67412ceeaeea0b75eb5a47232bbdb9bc5b27add494e52a296f6619d8c2`. Verification includes the optional Palmetto entries.

To use a separately reviewed operational checkout, specify both `agent_skills_root` and `agent_skills_catalog_sha256` in the configuration. The verifier accepts the corresponding `--agent-skills-root` and `--agent-sha256` options.

## Read the retrieved guidance

The graph retrieves bounded, frontmatter-stripped skill excerpts and Markdown `##`-heading-aware evidence passages with a skill ID, source path, line range, and passage digest. Discovery uses field-weighted BM25/IDF scoring across catalog metadata, curated `keywords`, optional `navigation/skills.json` aliases, and cached body tokens, combined with compound normalization, domain aliases, a minimum relevance floor, and session engine-hint anchoring across follow-up turns. The model can search skills (`find_skills`), read a skill by ID (`read_skill`), or query curated multi-skill routes (`find_workflows` over `navigation/workflows.json`). Use the cited primary sources and the task's acceptance criteria to check scientific claims and results. Apply method changes in CompBio Skills and execution or site changes in CompBio Agent. Update each release and pin together when adopting a revised catalog.
