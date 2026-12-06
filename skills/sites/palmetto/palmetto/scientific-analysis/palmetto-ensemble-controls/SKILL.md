---
name: palmetto-ensemble-controls
description: "Palmetto CPU numerical-audit profile for free-energy estimators (BAR/MBAR/TI), Bayesian ensemble reweighting (BME), and observable-fit diagnostics."
---

# Palmetto Ensemble Controls

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 4–8 CPUs, 16–64 GiB RAM, 30–180 min walltime (0 GPUs); use `--array` across independent bootstrap/leave-one-out replicates
- **Staging & isolation:** Keep simulation `.xvg`/`.edr`/`.dhdl`/observable inputs read-only; pin PyMBAR/SciPy/NumPy versions and random seeds in the attempt receipt.

## Output Verification & Stop Conditions

- **Required checks:** Verify finite $\Delta G$ and uncertainty estimates, MBAR overlap matrix off-diagonals (`> 0.03` diagnostic threshold), effective sample size ($N_{\text{eff}}$ / $\phi_{\text{eff}}$), and reduced $\chi^2$ across regularization weights.
- **Stop / reject:** Stop on non-converged MBAR solvers, zero-overlap neighboring lambda windows, or NaN/Inf reweighting weights.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-ensemble-controls.md)
