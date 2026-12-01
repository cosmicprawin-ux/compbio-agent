---
name: execute-native-plm-resume-check
description: "Run and inspect the bounded native fair-esm CPU checkpoint-continuation in its existing runtime, preserving controls, hashes and raw failures."
---

## Controlled checkpoint continuation procedure

Use a separately authorized compatible model/training implementation and a trusted checkpoint format. Bind model architecture/checkpoint, tokenizer, ordered input batches, optimizer, scheduler, scaler, device/precision and RNG state to one manifest. Reject untrusted executable checkpoint payloads and inspect missing/unexpected keys rather than accepting matching tensor shapes as identity.

Compare an uninterrupted branch against an explicitly interrupted-and-resumed branch under matched data ordering, seeds, updates and numerical settings. Preserve model/optimizer/scheduler/scaler/RNG states and the exact boundary step; distinguish restored training trajectory from inference-only state loading. Check parameter/optimizer identities, loss/update sequence, step counters and all finite outputs under a predeclared tolerance. Device/backend nondeterminism may limit bitwise claims. Freeze failures and timing scope. No model, weights, native checkpoint adapter or benchmark output is bundled.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/execute-native-plm-resume-check.md)
