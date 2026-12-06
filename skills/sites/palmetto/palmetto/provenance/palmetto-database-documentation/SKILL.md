---
name: palmetto-database-documentation
description: "Palmetto CPU-only bounded intake profile for local mirror inspection, versioned biological database checksums, and provenance manifests."
---

# Palmetto Database Documentation

## Palmetto Resource Profile

- **Compute tier:** CPU-only (`work1` or bounded read-only inspection)
- **Typical sizing:** 1–4 CPUs, 4–16 GiB RAM, 15–60 min walltime (0 GPUs)
- **Staging & isolation:** Treat shared cluster mirrors (PDB/mmCIF, UniRef, Swiss-Prot, CCD) as strictly read-only; write extracted subsets, release dates, and SHA-256 receipts into attempt output folders.

## Output Verification & Stop Conditions

- **Required checks:** Record database release tag/date, exact accession/query parameters, row counts, byte sizes, and digest receipts without truncating silent failures.
- **Stop / reject:** Stop if a query attempts unauthorized network downloads on compute nodes or mixes records across mismatched database snapshots.

## Site Playbooks

Apply [Palmetto Slurm Jobs](../../../sites/jobs/palmetto-slurm-jobs/SKILL.md) for `#SBATCH` preflight, CPU-before-GPU dependency chaining, and the 1,200 s GPU watchdog, and [Palmetto Result Handoff](../../../sites/results/palmetto-result-handoff/SKILL.md) for `sacct`, SHA-256 digests, and NFS readback handling.

[Usage and qualification](../../../../../USAGE.md) · [Sources and attribution](../../../../../citations/by-skill/palmetto-database-documentation.md)
