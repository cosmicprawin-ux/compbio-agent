# Local setup

## Install and select skills

Install `compbio-agent` from this source tree in a fresh Python 3.11+ virtual environment. Core installation depends only on `langgraph`; `langsmith` tracing is optional (`python -m pip install ".[tracing]"`) and disabled by default. Use the matching CompBio Skills checkout for scientific methods and verify both catalogs using the [skills contract](skills.md). The Agent supplies its pinned operational catalog by default.

Scan existing host tools read-only, generate a validated local or Slurm configuration wired to that inventory, and run the host health check:

```sh
compbio-agent discover-envs --output environments.json
compbio-agent init --mode local --skills-root ../compbio-skills --environments-file environments.json --output compbio.local.json
compbio-agent doctor --config compbio.local.json
```

Passing `--environments-file environments.json` wires `"environments_file"` into your config JSON so zero-LLM `/env` inspection and read-only `list_environments` lookups work immediately (omit `--environments-file` if you prefer to configure it later). Starter Conda/Mamba YAMLs live in [`examples/environments/`](../examples/environments/README.md), and you can still copy `examples/config/local.example.json` manually if preferred. Configuration paths resolve relative to the JSON file. Use distinct `--session` names for independent conversations.

## Start the reference model

The reference model is stock Gemma 4 31B Instruct Q8_0 served with CUDA-enabled `llama.cpp`. Provide your own model files and separately installed compatible server. Verify the source and checksum of your GGUF. Recent `llama-server` builds expose OpenAI-compatible chat completions and can parse native tool calls with the model's compatible chat template. For a CUDA build with enough device memory, a starting command is:

```sh
llama-server --model "$COMPBIO_GEMMA_MODEL" --alias gemma-4-31b-it \
  --host 127.0.0.1 --port 8080 --jinja --ctx-size 65536 --parallel 1 \
  --flash-attn on --no-context-shift --metrics --n-gpu-layers 999
```

Choose `--ctx-size` and offload for your hardware (`16384`–`65536` on A100-80GB/H100, or higher on H200 with KV cache quantization). Starter launch scripts for HPC Slurm CUDA, single-GPU Linux workstations, and macOS Apple Silicon Metal live in [`examples/serving/`](../examples/serving/README.md). If you serve through Ollama, LM Studio, MLX-LM, or vLLM and the server rejects `chat_template_kwargs`, set `"send_chat_template_kwargs": false` in `model` (or pass `--no-chat-template-kwargs` to `compbio-agent init`). Clear inherited `HTTP_PROXY`/`HTTPS_PROXY` variables inside cluster serving scripts; the Python client also bypasses environment proxies on strict loopback requests. On a shared host, restrict access to the service and use the server's key-file option. If configured there, supply the matching `COMPBIO_MODEL_TOKEN` to the CLI through your environment. Keep credentials out of configuration and shared configuration files. Device VRAM and host RAM are separate resources. Install/run model serving inside an authorized compute allocation on HPC. The public CLI connects to the server you start on the same host.

- Supported endpoint URL shape is `http://127.0.0.1:PORT/v1` or `http://[::1]:PORT/v1`, without redirects or proxies.
- The adapter requests native function calls, supports SSE token streaming (`stream: true` with `stream_options.include_usage`) in interactive chat, supports mode-aware sampling and opt-in `/think` (`enable_thinking: true`), and records server-reported `usage` and `timings` (`cache_n`, `prompt_ms`, `predicted_ms`) in turn events when available.
- The base system prompt stays byte-identical across turns and tool rounds for KV-cache reuse, while dynamic Markdown context is placed in a trailing context message. Controller limits scale up to `max_prompt_chars=192000` and `max_tokens=8192`. See [architecture](architecture.md) for context behavior.

## Start a conversation

```sh
compbio-agent chat --config compbio.local.json --session my-project
```

Interactive sessions feature distinct colored `You ›` (bold cyan) and `CompBio` (bold green) labels, live SSE token streaming, plain-Unicode math/LaTeX cleanup, dimmed progress updates, `readline` editing, and zero-LLM slash commands (`/help`, `/status`, `/env`, `/files`, `/plans`, `/inspect <id>`, `/approve <id>`, `/job <job_id>`, `/skills`, `/history`, `/compact`, `/think`, `/reset`, `/quit` or `:quit`). Reuse the same configuration and session name to resume. For scripted runs, add `--message "What do I check before comparing RMSD traces?" --json`. Pass `--no-color` (or set `NO_COLOR=1`) to disable ANSI colors.

When `model.kind` is `none`, skill retrieval can run without a model. Use `compbio-agent demo` to exercise an end-to-end scripted turn. Configuring `readable_roots` makes bounded text reads available. Leave them empty for skill-only sessions, and choose specific project input directories when needed. Pass `--workdir <dir>` (or set `workspace_dir` in config) to write agent-created folders and scripts directly into a chosen project directory instead of the default per-session workspace.

[Gemma model card](https://huggingface.co/google/gemma-4-31B-it) · [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/tree/master/tools/server)
