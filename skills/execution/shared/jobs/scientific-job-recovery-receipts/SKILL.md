---
name: scientific-job-recovery-receipts
description: "Verify authorized plan digests, attempt transitions, MD log diagnostics, NFS visibility lag, and native checkpoint compatibility before restarting or recovering a scientific job."
---

# Validate Scientific Job Recovery Receipts

## Pre-Restart Compatibility and Log Triage

Before scheduling a recovery or continuation attempt, inspect logs (`inspect_md_log` / `read_job_logs`), verify input digests, and test native checkpoint readability without mutating the failed attempt directory:

```sh
# GROMACS checkpoint, trajectory, and LINCS/energy triage
gmx check -f run.cpt
gmx check -f run.part0002.xtc -e run.part0002.edr
grep -iE "LINCS WARNING|Step|Fatal error|nan" run.part0002.log | tail -n 20

# Amber NetCDF restart header / step check (isolated env)
env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV PYTHONNOUSERSITE=1 cpptraj -p system.prmtop -y run.rst7 -tl

# OpenMM serialized state/system finite-energy readback
python -c "import openmm; s=openmm.XmlSerializer.deserialize(open('state.xml').read()); print(s.getTime(), s.getPotentialEnergy())"
```

| Recovery check | Pass criterion | Action on failure |
| --- | --- | --- |
| Plan & input digests | Exact SHA-256 match for topology/TPR/prmtop/params | Do not resume across mismatched force-field or topology hashes |
| Checkpoint integrity | Non-zero bytes, readable step/time, finite coordinates/velocities | Fall back to `_prev.cpt` or fresh stage via `inputs_from_plan` |
| NFS visibility lag | Bounded retry (3×2–5 s) confirms file state after `COMPLETED` | Never launch duplicate `sbatch` during transient NFS lag |
| Failure classification | Separate `TIMEOUT`/`OOM`/`NODE_FAIL` vs `LINCS`/NaN blowup | Increase walltime/RAM for scheduler kills; reduce timestep/re-equilibrate for blowups |
| Stage reuse | Reuse verified upstream CPU prep via `inputs_from_plan` | Write recovery into a fresh attempt directory (`-noappend`) |

## Evidence and Sources

- [Slurm Job State Codes](https://slurm.schedmd.com/job_state_codes.html)

## Stop / Reject Conditions

- **Reject** recovery if the checkpoint was truncated mid-write, has `NaN` positions/velocities, or fails topology atom-count parity.
- **Stop** if scheduler state is still `RUNNING`/`COMPLETING` or submission receipt lacks a reconciled `job_id`.
- **Reject** claiming scientific acceptance from receipt identity alone—re-run method-specific checks after continuation completes.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-job-recovery-receipts.md)
