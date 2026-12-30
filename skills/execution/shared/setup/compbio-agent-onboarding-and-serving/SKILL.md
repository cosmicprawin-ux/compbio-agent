---
name: compbio-agent-onboarding-and-serving
description: "Install CompBio Agent, verify paired catalog SHA-256 pins with init and doctor, and serve a local OpenAI-compatible LLM (llama.cpp CUDA/Metal, Ollama, LM Studio, MLX-LM, vLLM) without proxies or redistributed weights."
---

# CompBio Agent Onboarding and Local LLM Serving

## Bootstrap and Host Verification

1. Create a fresh Python 3.11+ virtual environment and install CompBio Agent from its source checkout (`python -m pip install .`).
2. Pair a matching `compbio-skills` checkout and run the host onboarding commands (scanning existing tools read-only first so `init` wires `environments.json` directly):

```sh
compbio-agent discover-envs --output environments.json
compbio-agent init --mode local --skills-root ../compbio-skills --environments-file environments.json --output compbio.local.json
compbio-agent verify-skills --skills-root ../compbio-skills
compbio-agent doctor --config compbio.local.json
```

3. Use `--mode slurm` or `--mode palmetto` on HPC clusters (replacing placeholder account and partition fields before enabling submission), and run `compbio-agent demo` for an offline check with zero model or GPU requirements.

## Local Model Serving and Runtime Compatibility

CompBio Agent connects strictly to a user-started loopback OpenAI-compatible server (`http://127.0.0.1:PORT/v1` or `http://[::1]:PORT/v1`, no redirects, no proxies). Users obtain stock model weights directly from official upstream model cards and verify file SHA-256 digests before serving.

| Serving runtime | Hardware target | Key config flag |
| --- | --- | --- |
| `llama-server` (`llama.cpp` CUDA) | Linux single-GPU or HPC Slurm node | `send_chat_template_kwargs: true` (default for Gemma 4) |
| `llama-server` (`llama.cpp` Metal) | macOS Apple Silicon unified memory | `send_chat_template_kwargs: true`; size `--ctx-size` to RAM |
| Ollama, LM Studio, MLX-LM, vLLM | Local workstation or compute node | Set `"send_chat_template_kwargs": false` (or `init --no-chat-template-kwargs`) |

For long-context `llama-server` runs, set `COMPBIO_KV_CACHE_TYPE=q8_0` or `COMPBIO_KV_CACHE_TYPE=f8_e4m3` to quantize KV cache memory without changing model weights. Starter serving scripts live under `examples/serving/`.

## Opt-In Local Workspace RAG (EmbeddingGemma 2)

Core skill retrieval always runs on zero-dependency local BM25. For semantic search over local project notes, scripts, logs, and Markdown docs inside `readable_roots`, users may optionally serve **EmbeddingGemma 2** (`google/embeddinggemma-2` or `ggml-org/embeddinggemma-2-GGUF`, Apache 2.0; downloaded directly from Hugging Face and SHA-256 verified) via `llama-server --embedding` on loopback `127.0.0.1:8081`:

```sh
COMPBIO_EMBEDDINGS_MODEL=/path/to/embeddinggemma-2-BF16.gguf bash examples/serving/llama-server-embeddings-cpu.sh
compbio-agent index-docs --config compbio.local.json
```

Add an opt-in `"embeddings"` block (`"enabled": true`, `"base_url": "http://127.0.0.1:8081/v1"`, `"model": "embeddinggemma-2"`) to `compbio.local.json` to expose the read-only `search_workspace_docs` hybrid BM25 + cosine tool.

## Proxy Hygiene and Security Boundaries

- Unset `HTTP_PROXY`, `HTTPS_PROXY`, `http_proxy`, `https_proxy`, and `ALL_PROXY` inside cluster serving scripts, or include `127.0.0.1` in `NO_PROXY`.
- On shared hosts, enable the server's key-file option and pass the matching token to the CLI only via `COMPBIO_MODEL_TOKEN` in the process environment; never store tokens or secrets inside JSON config files.
- CompBio Agent never runs unattended installations, never supplies or redistributes GGUF/checkpoint weights, and never requires paid cloud APIs.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/compbio-agent-onboarding-and-serving.md)
