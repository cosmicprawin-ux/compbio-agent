# Local setup

## Install and select skills

Install `compbio-agent` from this source tree in a fresh Python 3.11+ virtual environment. Use the matching CompBio Skills checkout for scientific methods and verify both catalogs using the [skills contract](skills.md). The Agent supplies its pinned operational catalog by default.

Copy `examples/config/local.example.json` to `examples/config/local.local.json`. Set `skills_root` to the scientific checkout and keep the corresponding `skills_catalog_sha256` value. Set `run_root` to a private directory for the project. Configuration paths resolve relative to the JSON file. Use distinct `--session` names for independent conversations.

## Start the reference model

The reference model is stock Gemma 4 31B Instruct Q8_0 served with CUDA-enabled `llama.cpp`. Provide your own model files and separately installed compatible server. Verify the source and checksum of your GGUF. Recent `llama-server` builds expose OpenAI-compatible chat completions and can parse native tool calls with the model's compatible chat template. For a CUDA build with enough device memory, a starting command is:

```sh
llama-server --model "$COMPBIO_GEMMA_MODEL" --alias gemma-4-31b-it \
  --host 127.0.0.1 --port 8080 --jinja --ctx-size 16384 --n-gpu-layers 999
```

Choose `--ctx-size` and offload for your hardware. On a shared host, restrict access to the service and use the server's key-file option. If configured there, supply the matching `COMPBIO_MODEL_TOKEN` to the CLI through your environment. Keep credentials out of configuration and shared configuration files. The reference CUDA configuration uses an H200. Device VRAM and host RAM are separate resources. Install/run model serving inside an authorized compute allocation on HPC. The public CLI connects to the server you start on the same host.

- Supported endpoint URL shape is `http://127.0.0.1:PORT/v1` or `http://[::1]:PORT/v1`, without redirects or proxies.
- The adapter requests native function calls and `enable_thinking: false`. Use a server that parses tool calls into structured JSON and accepts tool feedback. Provider compatibility is limited to this contract.
- Controller prompt limits measure character counts. Configure a serving window with room for the input and output. See [architecture](architecture.md) for context behavior.

## Start a conversation

```sh
compbio-agent chat --config examples/config/local.local.json --session my-project
```

Terminal labels distinguish input from answers. Long interactive turns show elapsed time at 12-second intervals. Exit with `:quit`. Reuse the same configuration and session name to resume. For scripted runs, add `--message "What do I check before comparing RMSD traces?" --json`. Set `NO_COLOR=1` to disable color.

When `model.kind` is `none`, skill retrieval can run without a model. Use `compbio-agent demo` to exercise an end-to-end scripted turn. Configuring `readable_roots` makes bounded text reads available. Leave them empty for skill-only sessions, and choose specific project input directories when needed.

[Gemma model card](https://huggingface.co/google/gemma-4-31B-it) · [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/tree/master/tools/server)
