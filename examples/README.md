# Examples

Use the configuration matching your environment. Copy it to a local configuration before editing paths, account details, or model settings.

| Example | Use |
| --- | --- |
| [Local configuration](config/local.example.json) | Chat with a local Gemma service using the scientific and execution libraries. |
| [Generic Slurm configuration](config/slurm.example.json) | Connect an existing Slurm environment and review its job settings. |
| [Clemson Palmetto configuration](config/palmetto.example.json) | Enable Clemson site guidance and configure its scheduler connection. |
| [Starter scientific environments](environments/README.md) | Minimal `conda-forge`/`bioconda` YAMLs for OpenMM MD, docking, structure QC, and Python/R transcriptomics. |
| [Starter local LLM serving scripts](serving/README.md) | Loopback `llama-server` scripts for HPC Slurm, Linux GPU workstations, macOS Apple Silicon Metal, and optional EmbeddingGemma 2 CPU embeddings. |
| [Starter CellGemma perturbation recipe](recipes/cellgemma-perturb.example.json) | Typed single-GPU Slurm recipe template for local `google/cellgemma-e4b` inference (user-supplied Apache 2.0 weights). |
| [Scripted conversation](conversation.py) | Reproduce the offline skill-read and follow-up exchange. |

Start with [local setup](../docs/setup.md) or the [Slurm guide](../docs/slurm.md). The [conversation walkthrough](../docs/example-conversation.md) records the example script's output and explains its scope.
