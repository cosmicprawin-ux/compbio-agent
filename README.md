# CompBio Agent

**A local-first LangGraph research assistant for computational biology, biophysics, and bioinformatics, powered by stock Gemma 4 31B Instruct.**

[![CI](https://github.com/cosmicprawin-ux/compbio-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/cosmicprawin-ux/compbio-agent/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square)
![Skills: 462 Pinned](https://img.shields.io/badge/skills-462%20pinned-2ea043?style=flat-square)
![Tests: 120 Passing](https://img.shields.io/badge/tests-120%20passing-2ea043?style=flat-square)
![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)

Work through scientific questions in a clean local terminal, retrieve SHA-256-verified methods from [CompBio Skills](https://github.com/cosmicprawin-ux/compbio-skills), inspect structures and simulation logs directly, and manage reviewed Slurm jobs, all with stock local weights and zero paid APIs.

CompBio Agent cleanly separates three layers so scientific methods stay portable while cluster operations remain explicit and auditable:

1. **Scientific methods ([CompBio Skills](docs/skills.md)):** `372` pinned scientific skills across `16` branches and `35` workflows in the companion repository.
2. **General execution skills ([`skills/execution/`](skills/execution/README.md)):** `58` portable skills for artifact inspection, job receipts, environment checks, and reproducible execution.
3. **Clemson Palmetto skills ([`skills/sites/palmetto/`](skills/sites/palmetto/INDEX.md)):** `32` opt-in site skills for Palmetto Slurm partitions, GPU tiers (`A100`, `H100`, `H200`), and cluster hygiene.

[Example Session](#example-session) · [How a Turn Works](#how-a-turn-works) · [Features & Toolbelt](#features--toolbelt) · [Quickstart](#quickstart) · [Slurm Submission](#slurm-job-submission) · [Layout](#repository-layout) · [Docs](docs/README.md)

---

## Example Session

![CompBio Agent interactive terminal preview](docs/assets/terminal-preview.svg)

*Representative session based on a live Gemma 4 31B run showing colored `You ›` / `CompBio` output, live bio-database lookups (`P00374`, `1U72`, `CID 126941`), workspace folder and script creation (`prepare.py`, `minimize.py`), a sealed Slurm Plan Summary Card, and host-only `/approve` confirmation. Run `compbio-agent demo` for a zero-GPU offline walkthrough.*

## How a Turn Works

![CompBio Agent architecture overview](docs/assets/architecture.svg)

1. **Retrieve:** Rank scientific, execution, and optional Palmetto skills via BM25/IDF scoring and session context while keeping the base system prompt byte-identical for `llama.cpp` KV-cache reuse.
2. **Act & observe:** Gemma calls bounded workspace, biophysics, and cluster tools, or stages a reviewed `prepare_job` / `prepare_recipe` plan without direct submission authority.
3. **Save & resume:** Persist dialogue, receipts, active engine hints, and a rolling `Project Brief` in atomic local session snapshots so long research sessions stay coherent.

See [docs/architecture.md](docs/architecture.md) for context budgets, KV-cache layout, and security invariants.

## Features & Toolbelt

- **Verified RAG & workflow routing:** Searches `462` SHA-256-pinned skills (`372` scientific + `90` operational) with follow-up query expansion and curated workflow routes (`find_workflows`).
- **Interactive terminal UX:** Live SSE token streaming, colored `You ›` / `CompBio` output (`--no-color`/`NO_COLOR` supported), automatic plain-Unicode math formatting, and zero-LLM REPL commands (`/help`, `/status`, `/plans`, `/approve`, `/job`, `/compact`, `/think`, `/quit`).
- **Local biophysics parsers & sandboxed math:** Read PDB/mmCIF structures, MD logs, tables, and FASTA files locally alongside an AST-sandboxed scientific calculator (`calc`).
- **Opt-in public bio APIs (off by default):** Optional exact-URL [documentation reading](docs/browsing.md) and `fetch_bio_record` across 14 hardcoded public bio-database hosts over IP-pinned TLS.

| Category | Tools | Safety Boundary |
| --- | --- | --- |
| **Skills & Workspace** | `find_skills`, `read_skill`, `find_workflows`, `list_readable_files`, `create_workspace_folder`, `write_workspace_file`, `inspect_artifact`, `list_plans`, `inspect_plan`, `list_recipes` | Reads confined to `readable_roots` + workspace (`O_NOFOLLOW`); writes confined strictly to session workspace or `--workdir` |
| **Biophysics & Math** | `inspect_structure`, `inspect_md_log`, `inspect_table`, `inspect_fasta`, `calc` | Local read-only parsers; `calc` uses a strict AST allowlist (no `eval`/`exec`/imports) |
| **Opt-In Bio APIs** | `fetch_bio_record` (UniProt, PDB, AFDB, PubChem, ChEMBL, ClinVar, gnomAD, Ensembl, STRING, Reactome, OpenAlex, PubMed, DOI), `download_bio_file` (PDB/mmCIF/FASTA/SDF), `read_public_doc` | **Disabled by default**; hardcoded host allowlist, public-IP-pinned TLS, no redirects, byte-capped |
| **Cluster & Slurm** | `check_cluster_resources`, `prepare_job`, `prepare_recipe`, `scheduler_status`, `read_job_logs`, `verify_plan_artifact` | Model stages sealed plans only; submission requires explicit host `/approve <id>` (`yes/no`) or CLI `approve` |

## Quickstart

Requires Python 3.11+ on Linux or macOS, a matching [CompBio Skills](https://github.com/cosmicprawin-ux/compbio-skills) checkout, and a [local Gemma server](docs/setup.md#start-the-reference-model) (`127.0.0.1:8080`):

```sh
git clone https://github.com/cosmicprawin-ux/compbio-agent.git
cd compbio-agent
python3 -m venv .venv && source .venv/bin/activate
python -m pip install .
cp examples/config/local.example.json examples/config/local.local.json
compbio-agent verify-skills --skills-root ../compbio-skills
compbio-agent chat --config examples/config/local.local.json --session my-project
# Optional: write agent-created folders and scripts directly into a chosen project directory
compbio-agent chat --config examples/config/local.local.json --session my-project --workdir ./my-project
```

**Verify offline (no model, GPU, or network needed):**

```sh
compbio-agent demo
```

- **Local Gemma (16K–65K+ context):** [docs/setup.md](docs/setup.md)
- **Catalog pinning & verification:** [docs/skills.md](docs/skills.md)
- **Slurm & Clemson Palmetto setup:** [docs/slurm.md](docs/slurm.md)

## Slurm Job Submission

With native Slurm enabled, the model stages reviewed single-node scripts, job arrays, or typed recipes into content-addressed sealed plans and prints a **Plan Summary Card**. Submission always requires explicit host approval:

- **In chat:** `/approve <plan-prefix>` (handled strictly by the host REPL with typed `yes/no` confirmation)
- **From CLI:** `compbio-agent approve --config CONFIG.json --session SESSION --plan-id <id> --authorize-plan <id>`

Key safeguards (see [docs/slurm.md](docs/slurm.md)):
- **Reproducible staging:** Single-pass streaming SHA-256 input verification, multi-step `after_plan_id` / `inputs_from_plan` chaining, and optional `clean_env` isolation.
- **Native Slurm controls:** Validated `--dependency=afterok`, `--array`, `--qos`, `--signal`, `log_checks`, and NFS readback retry/backoff.
- **GPU idle protection:** Descendant-PID `/proc` SM telemetry watchdog compatible across `A100` (baseline), `H100`, and `H200` tiers.

## Verification

Run the offline test suite (no model, GPU, or network required):

```sh
COMPBIO_TEST_SKILLS=../compbio-skills python -m unittest discover -s tests -v
```

Checks `120` unit, security, UI, workspace, and Slurm tests, `462/462` SHA-256-pinned skills, `92/92` curated skill queries and `11/11` workflow queries at Rank #1, and cross-repository link integrity (`scripts/validate_skill_libraries.py`). See [docs/evaluation.md](docs/evaluation.md).

## Repository Layout

```text
src/compbio_agent/     LangGraph controller, SSE client, BM25 catalog, bio tools, UI, policy, Slurm executor
skills/execution/      58 portable general execution skills and citations
skills/sites/palmetto/ 32 opt-in Clemson Palmetto site skills (plus 3 CLI guides in skills/)
examples/              Local, generic Slurm, and Palmetto example configs and scripted walkthrough
tests/                 Controller, UI, streaming, toolbelt, Slurm safeguards, and retrieval benchmark tests
docs/                  Setup, architecture, skills contract, Slurm, browsing, and verification guides
```

## Contributing, Citation & License

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and testing, and [CITATION.cff](CITATION.cff) when citing CompBio Agent. Original code and operational skills are licensed under the [MIT License](LICENSE); Gemma weights, CompBio Skills, and external tools retain their own terms (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
