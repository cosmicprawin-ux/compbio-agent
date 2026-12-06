---
name: palmetto-single-cell-raw-read-count-handoff
description: "Palmetto high-CPU/high-RAM profile for single-cell FASTQ-to-matrix quantification (`STARsolo`, `alevin-fry`, `Cell Ranger`) and sparse-matrix handoff."
---

# Palmetto Single-Cell Raw Read-to-Count Handoff

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1`)
- **Typical sizing:** 8–16 CPUs, 48–128 GiB RAM, 2–8 h per library; use `--array=0-(N-1)%6` for multi-library runs
- **Staging & isolation:** Keep raw FASTQs and chemistry whitelists read-only; direct all temp BAM/RAD files to `${SCRATCH:-/tmp}` and preserve both raw (unfiltered) and filtered count matrices for ambient-RNA QC.

## Output Verification & Stop Conditions

- **Required checks:** Verify barcode whitelist match rate, valid-UMI fraction, non-empty sparse `.mtx`/`.h5ad` matrix, and preserved raw droplet matrix alongside filtered cells.
- **Stop / reject:** Stop if chemistry version (e.g., 10x v2 vs v3) or whitelist is mismatched, or if raw unfiltered counts are discarded before ambient correction.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-single-cell-raw-read-count-handoff.md)
