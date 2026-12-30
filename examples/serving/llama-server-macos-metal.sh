#!/usr/bin/env bash
# Starter script for serving a user-supplied stock GGUF on macOS Apple Silicon (Metal).
# Obtain your GGUF directly from the official upstream model card and verify its SHA-256.
# Size --ctx-size and model quantization to your Mac's unified memory.
set -euo pipefail

: "${COMPBIO_GEMMA_MODEL:?Set COMPBIO_GEMMA_MODEL to the path of your verified GGUF file}"
LLAMA_SERVER="${LLAMA_SERVER:-llama-server}"
PORT="${COMPBIO_LLM_PORT:-8080}"
CTX_SIZE="${COMPBIO_CTX_SIZE:-16384}"
MODEL_ALIAS="${COMPBIO_MODEL_ALIAS:-gemma-4-31b-it}"

unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy

EXTRA_ARGS=()
if [[ -n "${COMPBIO_API_KEY_FILE:-}" ]]; then
  EXTRA_ARGS+=(--api-key-file "$COMPBIO_API_KEY_FILE")
fi
if [[ -n "${COMPBIO_KV_CACHE_TYPE:-}" ]]; then
  case "${COMPBIO_KV_CACHE_TYPE}" in
    f16|q8_0|f8_e4m3)
      EXTRA_ARGS+=(--cache-type-k "$COMPBIO_KV_CACHE_TYPE" --cache-type-v "$COMPBIO_KV_CACHE_TYPE")
      ;;
    *)
      echo "Unsupported COMPBIO_KV_CACHE_TYPE=${COMPBIO_KV_CACHE_TYPE} (expected f16, q8_0, or f8_e4m3)" >&2
      exit 2
      ;;
  esac
fi

exec "$LLAMA_SERVER" \
  --model "$COMPBIO_GEMMA_MODEL" \
  --alias "$MODEL_ALIAS" \
  --host 127.0.0.1 \
  --port "$PORT" \
  --jinja \
  --ctx-size "$CTX_SIZE" \
  --parallel 1 \
  --flash-attn on \
  --no-context-shift \
  --metrics \
  --n-gpu-layers 999 \
  ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}
