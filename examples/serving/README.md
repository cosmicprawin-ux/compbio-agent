# Starter Local LLM Serving Scripts

Starter loopback (`127.0.0.1`) launch scripts for `llama-server` (`llama.cpp`). CompBio Agent does not bundle or redistribute model weights; obtain stock model files directly from official upstream model cards and verify SHA-256 checksums before serving.

| Script | Target hardware | Notes |
| --- | --- | --- |
| [llama-server-hpc-slurm.sbatch](llama-server-hpc-slurm.sbatch) | HPC Slurm GPU compute node (CUDA) | Replace `--account` and `--partition`; clears cluster proxies automatically |
| [llama-server-linux-gpu.sh](llama-server-linux-gpu.sh) | Single-GPU Linux workstation (CUDA) | Adjust `COMPBIO_CTX_SIZE` to available GPU VRAM |
| [llama-server-macos-metal.sh](llama-server-macos-metal.sh) | macOS Apple Silicon (Metal) | Size quantization and `COMPBIO_CTX_SIZE` to unified memory |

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
