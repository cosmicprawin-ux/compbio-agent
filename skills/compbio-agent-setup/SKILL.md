---
name: compbio-agent-setup
description: Configure or troubleshoot CompBio Agent's scientific and operational catalog pins, init/doctor/discover-envs commands, local LLM endpoint, and local, generic Slurm, or Clemson Palmetto profile. Use when setting up the compbio-agent CLI or resolving a catalog or environment mismatch.
---

# Set up CompBio Agent

1. Optionally scan existing Conda/Mamba/venv/PATH/module tools read-only first so `compbio-agent init` can wire the inventory directly (never probing GPUs on login nodes and never reading secret/license-key variables):
   - `compbio-agent discover-envs --output environments.json`
   - Starter Conda/Mamba YAMLs live in [examples/environments](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/examples/environments/README.md).
2. Identify the CompBio Skills checkout and generate a validated configuration with `compbio-agent init` (pass `--environments-file environments.json` to enable `/env` and read-only `list_environments` lookups immediately):
   - Local workstation or macOS: `compbio-agent init --mode local --skills-root ../compbio-skills --environments-file environments.json --output compbio.local.json`
   - Generic Slurm HPC: `compbio-agent init --mode slurm --skills-root ../compbio-skills --environments-file environments.json --account ACCOUNT --partition PARTITION --output compbio.slurm.json`
   - Clemson Palmetto: `compbio-agent init --mode palmetto --skills-root ../compbio-skills --environments-file environments.json --account ACCOUNT --partition PARTITION --output compbio.palmetto.json`
   - Add `--no-chat-template-kwargs` if serving through Ollama, LM Studio, MLX-LM, or vLLM instead of `llama-server`.
   See the [skills guide](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/skills.md) for both catalog locations and SHA-256 verification (`compbio-agent verify-skills --skills-root SKILLS_ROOT`).
3. Run the one-command health check before starting a session:
   - `compbio-agent doctor --config compbio.local.json`
   - Checks Python 3.11+, paired catalog pins, loopback proxy hygiene, local LLM server reachability, safe GPU/Metal detection, optional Slurm binaries/settings, and optional `environments_file` validity.
4. For an offline check with no model or GPU, run `compbio-agent demo`. For model-backed chat, start your own local OpenAI-compatible server using the starter scripts in [examples/serving](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/examples/serving/README.md) and the [local model setup](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/setup.md). Retrieval-only checks can use `model.kind` set to `none`.

Report the checked catalogs, doctor result, and selected mode. Follow the [Slurm guide](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/slurm.md) for a native Slurm plan. CompBio Agent never executes unattended installs or supplies software binaries, model weights, or license keys.
