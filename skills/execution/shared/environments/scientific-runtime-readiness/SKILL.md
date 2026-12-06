---
name: scientific-runtime-readiness
description: "Check scientific environment compatibility before execution, including interpreter ABI, NumPy 1.x/2.x migration, multi-arch CUDA builds on CPU nodes, proxy/cache isolation, and offline asset readiness."
---

# Scientific Runtime Readiness

## Pre-Execution Readiness Probe

Run read-only environment verification with caches redirected locally and proxy/Python leaks cleared so shared environments and loopback services remain isolated:

```sh
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy
export PYTHONDONTWRITEBYTECODE=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/cache-check" MPLCONFIGDIR="${TMPDIR:-/tmp}/mpl-check"

python -c "
import sys, numpy
print('python:', sys.version.split()[0], 'exe:', sys.executable)
print('numpy:', numpy.__version__)
"
```

## Readiness Matrix and Isolation Rules

| Check | Requirement | Failure / Gate Policy |
| --- | --- | --- |
| Interpreter identity | Invoke explicit env path (`<env>/bin/python`), never system `python3` | Stop if path resolves to wrong base Python or broken symlink |
| Compiled ABI (NumPy 1.x vs 2.x) | Test compiled C/Cython imports (`scipy`, `mdanalysis`, `rdkit`, `xgboost`) | Treat ABI error as environment gate; keep separate envs instead of upgrading in place |
| Multi-arch CUDA builds | Compile `CMAKE_CUDA_ARCHITECTURES="80;90"` in a **CPU-only** build job | Never hold a GPU allocation during long CMake/`nvcc` compilation (idle-kill risk) |
| Loopback & proxy hygiene | Clear `HTTP_PROXY`/`HTTPS_PROXY` before starting or querying local `127.0.0.1` servers | Inherited login-node proxy breaks local model-server health/inference calls |
| Offline caches & licenses | Verify local weights/DBs exist and respect upstream terms | Prevent silent Hub downloads on compute nodes; never embed credentials in receipts |

## Release-Sensitive Applicability Review (2026-11-29)

When porting a NumPy 1.x profile to 2.x, test compiled-extension ABI compatibility separately from package discovery. NumPy 2 also alters scalar type promotion and `copy=False` semantics; verify explicit dtypes and numerical agreement against reference outputs before reusing feature caches or tolerances. Retain validated 1.x environments for legacy tools rather than mutating shared installations.

Sources: [NumPy 2.0 Migration Guide](https://numpy.org/doc/2.0/numpy_2_0_migration_guide.html) · [NumPy v2.0.0 Release Notes](https://api.github.com/repos/numpy/numpy/releases/tags/v2.0.0)

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-runtime-readiness.md)
