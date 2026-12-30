#!/usr/bin/env bash
# Starter script for serving a user-supplied EmbeddingGemma 2 GGUF on loopback CPU via llama-server.
# Obtain the Apache 2.0 GGUF directly from https://huggingface.co/ggml-org/embeddinggemma-2-GGUF
# (base model: https://huggingface.co/google/embeddinggemma-2) and verify its SHA-256 before serving.
set -euo pipefail

: "${COMPBIO_EMBEDDINGS_MODEL:?Set COMPBIO_EMBEDDINGS_MODEL to the path of your verified EmbeddingGemma 2 GGUF file}"
LLAMA_SERVER="${LLAMA_SERVER:-llama-server}"
PORT="${COMPBIO_EMBEDDINGS_PORT:-8081}"
CTX_SIZE="${COMPBIO_EMBEDDINGS_CTX_SIZE:-8192}"
BATCH_SIZE="${COMPBIO_EMBEDDINGS_BATCH_SIZE:-8192}"
UBATCH_SIZE="${COMPBIO_EMBEDDINGS_UBATCH_SIZE:-2048}"
THREADS="${COMPBIO_EMBEDDINGS_THREADS:-4}"
MODEL_ALIAS="${COMPBIO_EMBEDDINGS_ALIAS:-embeddinggemma-2}"

unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy

EXTRA_ARGS=()
if [[ -n "${COMPBIO_EMBEDDINGS_KEY_FILE:-}" ]]; then
  EXTRA_ARGS+=(--api-key-file "$COMPBIO_EMBEDDINGS_KEY_FILE")
fi

exec "$LLAMA_SERVER" \
  --model "$COMPBIO_EMBEDDINGS_MODEL" \
  --alias "$MODEL_ALIAS" \
  --embedding \
  --pooling mean \
  --host 127.0.0.1 \
  --port "$PORT" \
  --ctx-size "$CTX_SIZE" \
  --batch-size "$BATCH_SIZE" \
  --ubatch-size "$UBATCH_SIZE" \
  --threads "$THREADS" \
  ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}
