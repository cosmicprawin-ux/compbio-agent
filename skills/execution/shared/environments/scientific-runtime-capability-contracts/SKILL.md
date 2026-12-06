---
name: scientific-runtime-capability-contracts
description: "Verify operation-specific scientific runtime capability across CPU/GPU backends, multi-arch CUDA (sm_80 A100 vs sm_90 H100/H200), CPU ISA, proxy hygiene, and environment isolation."
---

# Scientific Runtime Capability Contracts

## Four Distinct Capability Levels & Multi-Arch CUDA Probes

Never infer GPU execution, Hopper (`sm_90`) readiness, or scientific validity from a Python `import` check. Probe the exact target host architecture:

```sh
# 1. OpenMM backend check (CPU-only builds omit CUDA/OpenCL!)
python -c "import openmm; print(openmm.__version__, [openmm.Platform.getPlatform(i).getName() for i in range(openmm.Platform.getNumPlatforms())])"

# 2. Multi-arch CUDA binary audit (verify sm_80 A100 and sm_90 H100/H200 cubin/PTX)
cuobjdump -lelf <cuda-binary> | grep -oE "sm_[0-9a-z]+" | sort | uniq -c
cuobjdump -lptx <cuda-binary> | grep -oE "sm_[0-9a-z]+" | sort | uniq -c

# 3. GROMACS binary & CPU ISA check (must run on target node, e.g., AVX-512)
gmx_mpi --version | grep -E "GROMACS version|SIMD|GPU support"

# 4. Module-based Python isolation check (required for Amber MMPBSA.py; clean_env=true)
env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV PYTHONNOUSERSITE=1 which MMPBSA.py
```

| Evidence level | What is checked | Common failure mode |
| --- | --- | --- |
| L1: Binary / ISA / CUDA arch | Executable path, `--version`, `cuobjdump` (`sm_80`/`sm_90`) | `SIGILL` (AVX-512 mismatch) or missing `sm_90` cubin causing slow JIT warmup on H100/H200 |
| L2: Backend / device / loopback | OpenMM `CUDA` platform, `torch.cuda.is_available()`, direct `127.0.0.1` | CPU-only conda build, or inherited `HTTP_PROXY` hijacking loopback `127.0.0.1` |
| L3: Tiny native operation | 10–100 step minimization or single-frame readback in scratch | Missing shared lib, NumPy ABI mismatch, or polluted `PYTHONPATH` |
| L4: Scientific acceptance | Domain metrics against known fixture/tolerance | Numerically wrong output despite exit code `0` |

## Stop / Reject Conditions

- **Reject** GPU scheduling if L2 shows only `['Reference', 'CPU']` (OpenMM) or `GPU support: disabled` (GROMACS).
- **Flag multi-arch gap** if running an `sm_80`-only binary on H100/H200 without verifying PTX JIT or building `CMAKE_CUDA_ARCHITECTURES="80;90"`.
- **Classify as environment gate** (not invalid scientific input) when `SIGILL`, missing `libcuda`, proxy hijack, or ABI import errors occur.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-runtime-capability-contracts.md)
