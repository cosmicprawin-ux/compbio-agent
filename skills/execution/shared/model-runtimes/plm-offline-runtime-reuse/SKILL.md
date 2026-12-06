---
name: plm-offline-runtime-reuse
description: "Reuse cached protein language model weights (ESM-2, ESM3, ProtT5, SaProt) offline with explicit namespace isolation, dtype pinning, and bounded forward-pass verification."
---

# Offline Protein Language Model Runtime Reuse

## Offline Environment Verification and Smoke Probe

Prevent compute-node network calls by forcing offline cache mode, verifying the imported package origin (keeping `fair-esm` and newer `esm` SDK namespaces in separate environments), and running a tiny bounded forward pass:

```sh
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TORCH_HOME="${SCRATCH:-/tmp}/torch-cache"
python -c "
import torch, transformers
print('torch:', torch.__version__, 'cuda:', torch.cuda.is_available(), 'transformers:', transformers.__version__)
"
```

Read the [model guide](../../../../references/guide-57e12f75ff7309b6.md) to match model family, tokenization (e.g., SaProt structure-aware 3Di tokens vs sequence-only ESM-2/ProtT5), and objective.

## Validation Matrix

| Check | Requirement | Stop / Reject Trigger |
| --- | --- | --- |
| Namespace & origin | Print `mod.__file__` and version for `esm`/`transformers`/`torch` | `fair-esm` vs `esm` shadowing in same venv |
| Offline cache binding | Local weight & tokenizer directories read-only; `local_files_only=True` | Silent HuggingFace Hub fetch attempt on compute node |
| Output tensor sanity | Finite embeddings/logits (`torch.isfinite(out).all()`), expected `(B, L, D)` shape & dtype (`fp16`/`bf16`/`fp32`) | `NaN` activations, truncated sequence without warning, or missing contact-regression head treated as full contact prediction |
| Device proof | Confirm actual GPU forward pass when GPU allocated | Treating weight load or VRAM allocation as completed inference |

## Scope and Reuse Decisions

Inspect omitted heads explicitly (for example, `EsmModel` hidden-state export does not invoke a separate contact head without compatible weights). Tokenizer readiness, forward-pass execution, and downstream predictive accuracy are distinct claims.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/plm-offline-runtime-reuse.md)
