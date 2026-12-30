# Starter Local LLM Serving Scripts

Starter loopback (`127.0.0.1`) launch scripts for `llama-server` (`llama.cpp`). CompBio Agent does not bundle or redistribute model weights; obtain stock model files directly from official upstream model cards and verify SHA-256 checksums before serving.

| Script | Target hardware | Notes |
| --- | --- | --- |
| [llama-server-hpc-slurm.sbatch](llama-server-hpc-slurm.sbatch) | HPC Slurm GPU compute node (CUDA) | Replace `--account` and `--partition`; supports optional `COMPBIO_KV_CACHE_TYPE=f8_e4m3` or `q8_0` |
| [llama-server-linux-gpu.sh](llama-server-linux-gpu.sh) | Single-GPU Linux workstation (CUDA) | Adjust `COMPBIO_CTX_SIZE` and optional `COMPBIO_KV_CACHE_TYPE=f8_e4m3` or `q8_0` to available GPU VRAM |
| [llama-server-macos-metal.sh](llama-server-macos-metal.sh) | macOS Apple Silicon (Metal) | Size quantization, `COMPBIO_CTX_SIZE`, and optional `COMPBIO_KV_CACHE_TYPE` to unified memory |
| [llama-server-embeddings-cpu.sh](llama-server-embeddings-cpu.sh) | Local CPU or HPC compute node | Opt-in loopback `/v1/embeddings` server for EmbeddingGemma 2 (`compbio-agent index-docs` + `search_workspace_docs`) |

## Opt-In Local Workspace RAG with EmbeddingGemma 2

Core skill lookup stays on zero-dependency BM25. To enable hybrid BM25 + semantic search over local plain-text project notes and scripts inside `readable_roots`, download the Apache 2.0 GGUF (`embeddinggemma-2-BF16.gguf` or `embeddinggemma-2-Q8_0.gguf`) from `ggml-org/embeddinggemma-2-GGUF`, start `llama-server-embeddings-cpu.sh` on `127.0.0.1:8081`, enable `"embeddings"` in your config JSON, and run `compbio-agent index-docs --config compbio.local.json`:

```json
"embeddings": {
  "enabled": true,
  "base_url": "http://127.0.0.1:8081/v1",
  "model": "embeddinggemma-2"
}
```

## Using Ollama, LM Studio, MLX-LM, or vLLM

CompBio Agent works with any loopback OpenAI-compatible server (`http://127.0.0.1:PORT/v1`) that supports native tool calling. For backends that reject `chat_template_kwargs`, disable it in your config (or pass `--no-chat-template-kwargs` to `compbio-agent init`):

```json
"model": {
  "kind": "local",
  "base_url": "http://127.0.0.1:11434/v1",
  "name": "gemma4:latest",
  "send_chat_template_kwargs": false
}
```

On shared hosts, restrict server access using `--api-key-file` (or your server's equivalent) and supply the matching token only via the `COMPBIO_MODEL_TOKEN` environment variable. Never store tokens or secrets inside JSON config files.
