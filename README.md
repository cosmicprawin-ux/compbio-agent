# CompBio Agent

**A local-first research assistant for computational biology, biophysics, and bioinformatics, powered by Gemma 4 31B.**

[![CI](https://github.com/cosmicprawin-ux/compbio-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/cosmicprawin-ux/compbio-agent/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square)
![Skills: 472 Pinned](https://img.shields.io/badge/skills-472%20pinned-2ea043?style=flat-square)
![Tests: 144 Passing](https://img.shields.io/badge/tests-144%20passing-2ea043?style=flat-square)
![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)

Work through scientific questions in a clean local terminal, retrieve SHA-256-verified methods from [CompBio Skills](https://github.com/cosmicprawin-ux/compbio-skills), inspect structures and simulation logs directly, and manage reviewed Slurm jobs, all with stock local weights and zero paid APIs.

CompBio Agent cleanly separates three layers so scientific methods stay portable while cluster operations remain explicit and auditable:

1. **Scientific methods ([CompBio Skills](docs/skills.md)):** `375` verified scientific skills across `16` domains and `35` workflows in the companion repository.
2. **General execution skills ([`skills/execution/`](skills/execution/README.md)):** `65` portable skills for artifact inspection, environment setup and license navigation, job receipts, readiness checks, and reproducible execution.
3. **Clemson Palmetto skills ([`skills/sites/palmetto/`](skills/sites/palmetto/INDEX.md)):** `32` opt-in site skills for Palmetto Slurm partitions, GPU tiers (`A100`, `H100`, `H200`), and cluster hygiene.

[Example Session](#example-session) · [How a Turn Works](#how-a-turn-works) · [Features & Toolbelt](#features--toolbelt) · [Quickstart](#quickstart) · [Slurm Submission](#slurm-job-submission) · [Layout](#repository-layout) · [Docs](docs/README.md)

---

## Example Session

![CompBio Agent interactive terminal preview](docs/assets/terminal-preview.svg)

*Representative session based on a live Gemma 4 31B run showing colored `You ›` / `CompBio` output, live bio-database lookups (`P00374`, `1U72`, `CID 126941`), workspace folder and script creation (`prepare.py`, `minimize.py`), a sealed Slurm Plan Summary Card, and host-only `/approve` confirmation. Run `compbio-agent demo` for a zero-GPU offline walkthrough.*

## How a Turn Works

![CompBio Agent architecture overview](docs/assets/architecture.svg)

1. **Retrieve:** Finds relevant scientific, execution, and optional cluster skills (verifying each file's checksum) while keeping the prompt layout cache-friendly for fast local inference.
2. **Act & observe:** Gemma inspects local structures, logs, and optional bio databases, writes workspace scripts, or stages a sealed Slurm job plan without ever submitting jobs on its own.
3. **Save & resume:** Saves dialogue, tool outputs, and a rolling `Project Brief` locally so multi-day sessions pick up cleanly where you left off.

See [docs/architecture.md](docs/architecture.md) for BM25 retrieval scoring, KV-cache layout, and security invariants.

## Features & Toolbelt

- **Verified skill search & workflow routing:** Searches `472` checksum-verified skills (`375` scientific + `97` operational) and recommends curated multi-step workflows (`find_workflows`).
- **Interactive terminal UX:** Live streamed answers, colored `You ›` / `CompBio` output (`--no-color`/`NO_COLOR` supported), clean Unicode math formatting, and instant local commands (`/help`, `/status`, `/env`, `/plans`, `/approve`, `/job`, `/compact`, `/think`, `/quit`).
- **Host onboarding & environment awareness:** Generate validated local or Slurm configs (`compbio-agent init`), run one-command diagnostics (`compbio-agent doctor`), and scan existing Conda/Mamba/venv/module/PATH tools read-only (`compbio-agent discover-envs` + `list_environments`). Drafts reviewable setup scripts and YAMLs while never running unattended installs or supplying software binaries, model weights, or license keys.
- **Local biophysics parsers & workspace tools:** Inspect PDB/mmCIF structures, MD logs, tables, and FASTA files locally, create project folders and scripts inside your workspace (`--workdir`), and run sandboxed unit and math calculations (`calc`).
- **Opt-in public bio databases (off by default):** Query 15 public bio databases (`fetch_bio_record`, including AlphaFold Kinome Ser/Thr predictions), download structures and ligands directly into your workspace (`download_bio_file`), or read exact documentation URLs (`read_public_doc`) over allowlisted connections.
- **Opt-in local workspace RAG (off by default):** Index local plain-text project notes and scripts (`compbio-agent index-docs`) for hybrid BM25 + semantic search (`search_workspace_docs`) over loopback `llama-server /v1/embeddings` (e.g., Apache 2.0 EmbeddingGemma 2), while core skill lookup stays zero-dependency BM25.

| Category | Tools | Safety Boundary |
| --- | --- | --- |
| **Skills & Workspace** | `find_skills`, `read_skill`, `find_workflows`, `list_environments`, `list_readable_files`, `search_workspace_docs`, `create_workspace_folder`, `write_workspace_file`, `inspect_artifact`, `list_plans`, `inspect_plan`, `list_recipes` | Reads confined to `readable_roots` + workspace (`O_NOFOLLOW`); writes confined strictly to session workspace or `--workdir` |
| **Biophysics & Math** | `inspect_structure`, `inspect_md_log`, `inspect_table`, `inspect_fasta`, `calc` | Local read-only parsers; `calc` uses a strict AST allowlist (no `eval`/`exec`/imports) |
| **Opt-In Bio APIs** | `fetch_bio_record` (UniProt, PDB, AFDB, AlphaFold Kinome, PubChem, ChEMBL, ClinVar, gnomAD, Ensembl, STRING, Reactome, OpenAlex, PubMed, DOI), `download_bio_file` (PDB/mmCIF/FASTA/SDF), `read_public_doc` | **Disabled by default**; hardcoded host allowlist, public-IP-pinned TLS, no redirects, byte-capped |
| **Cluster & Slurm** | `check_cluster_resources`, `prepare_job`, `prepare_recipe`, `scheduler_status`, `read_job_logs`, `verify_plan_artifact` | Model stages sealed plans only; submission requires explicit host `/approve <id>` (`yes/no`) or CLI `approve` |

## Quickstart

Requires Python 3.11+ on Linux or macOS, a matching [CompBio Skills](https://github.com/cosmicprawin-ux/compbio-skills) checkout, and a [local Gemma server](docs/setup.md#start-the-reference-model) (`127.0.0.1:8080`):

```sh
git clone https://github.com/cosmicprawin-ux/compbio-agent.git
cd compbio-agent
python3 -m venv .venv && source .venv/bin/activate
python -m pip install .
compbio-agent discover-envs --output environments.json
compbio-agent init --mode local --skills-root ../compbio-skills --environments-file environments.json --output compbio.local.json
compbio-agent doctor --config compbio.local.json
compbio-agent chat --config compbio.local.json --session my-project
# Optional: write agent-created folders and scripts directly into a chosen project directory
compbio-agent chat --config compbio.local.json --session my-project --workdir ./my-project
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
- **Reproducible staging & chaining:** Verifies input checksums before staging, chains multi-step jobs via `after_plan_id` / `inputs_from_plan`, and supports clean-environment runs.
- **Native Slurm controls:** Supports job dependencies (`--dependency=afterok`), job arrays, QoS, signals, output log checks, and filesystem readback retries.
- **GPU idle protection:** Monitors live GPU utilization across `A100`, `H100`, and `H200` nodes to catch stalled jobs before cluster idle timeouts.

## Verification

Run the offline test suite (no model, GPU, or network required):

```sh
COMPBIO_TEST_SKILLS=../compbio-skills python -m unittest discover -s tests -v
```

Checks `144` unit, security, onboarding, UI, workspace, and Slurm tests, `472/472` SHA-256-pinned skills, `94/94` curated scientific queries, `7/7` setup queries, and `13/13` workflow queries at Rank #1, plus cross-repository link and compliance checks (`scripts/validate_skill_libraries.py`). See [docs/evaluation.md](docs/evaluation.md).

## Repository Layout

```text
src/compbio_agent/     LangGraph controller, SSE client, BM25 catalog, bio tools, UI, policy, Slurm executor
skills/execution/      65 portable general execution, setup, and licensing skills and citations
skills/sites/palmetto/ 32 opt-in Clemson Palmetto site skills (plus 3 CLI guides in skills/)
examples/              Local/Slurm/Palmetto configs, starter environment YAMLs, serving scripts, and walkthrough
tests/                 Controller, UI, streaming, toolbelt, Slurm safeguards, and retrieval benchmark tests
docs/                  Setup, architecture, skills contract, Slurm, browsing, and verification guides
```

## Contributing, Citation & License

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and testing, and [CITATION.cff](CITATION.cff) when citing CompBio Agent. Original code and operational skills are licensed under the [MIT License](LICENSE); Gemma weights, CompBio Skills, and external tools retain their own terms (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
