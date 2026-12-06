---
name: scientific-run-receipts
description: "Record and verify reopenable scientific run receipts with relative artifact paths, SHA-256 digests, tool versions, timing scope, and separate scheduler vs scientific status."
---

# Reopenable Scientific Run Receipts

## Receipt Generation and Readback Verification

Store relative paths under an explicit attempt root, exact commands/arguments, executable versions, input/output byte counts and full-file SHA-256 hashes, timing scope (queue vs wall vs solver), and explicit `scientific_status`:

```sh
# Generate and verify an immutable attempt digest manifest
sha256sum result.json *.log > ARTIFACTS.sha256
python -c "
import hashlib, json, pathlib
root = pathlib.Path('.')
receipt = json.loads((root / 'receipt.json').read_text())
for item in receipt['artifacts']:
    p = (root / item['path']).resolve()
    assert p.is_relative_to(root.resolve()), f'Path escape: {p}'
    assert hashlib.sha256(p.read_bytes()).hexdigest() == item['sha256'], f'Digest mismatch: {p}'
print('verified_artifacts:', len(receipt['artifacts']))
"
```

## Required Receipt Fields

| Field | Purpose | Stop / Reject Trigger |
| --- | --- | --- |
| `plan_id` & `inputs` | Content-addressed lineage linking outputs to exact inputs/scripts | Missing input digests or modified source bytes |
| `scheduler_state` vs `scientific_status` | Separate `COMPLETED` (`0:0`) from domain acceptance (`unestablished`/`passed`) | Collapsing exit code `0` into scientific validity |
| `artifacts[]` (`path`, `bytes`, `sha256`) | Confirms every declared file is present, non-empty, and inside attempt root | Symlink escape outside root, 0-byte file, or hash drift |
| `timing_scope` | Distinct queue time, Slurm elapsed time, and internal engine wall time | Mixing queue time with solver throughput |

Preserve failed attempts intact; never reconstruct missing execution outputs from model text.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-run-receipts.md)
