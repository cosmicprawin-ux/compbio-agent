---
name: residue-network-analysis-execution
description: "Execute reproducible trajectory imaging, C-alpha extraction, residue contact/correlation network construction, and strict JSON report serialization checks."
---

# Residue Network Analysis Execution

## Trajectory Preprocessing and Extraction

Verify exact topology (`.psf`/`.prmtop`/`.tpr`) and trajectory (`.dcd`/`.nc`/`.xtc`) hashes before computing contacts, mutual information, or shortest paths. Always perform whole-protein periodic imaging before exporting coordinates:

```sh
# CPPTRAJ whole-protein periodic imaging and C-alpha NetCDF export
cpptraj -p system.prmtop <<'CPPEOF'
trajin prod.nc 1 last 10
autoimage
strip :WAT,Na+,Cl-
trajout ca_imaged.nc netcdf onlyframes 1-1000
go
CPPEOF

# Verify strict finite JSON serialization (convert NumPy scalars explicitly)
python -c "import json; json.loads(open('network_report.json').read(), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))"
```

## Validation and Diagnostics Table

| Check | Pass Criterion | Stop / Reject Trigger |
| --- | --- | --- |
| Periodic imaging | Whole chains intact across PBC; zero unphysical `> 5 Å` Cα–Cα jumps | Broken molecules causing artificial correlation/distance spikes |
| Residue mapping | Exact 1-to-1 map from topology residue indices to canonical numbering | Off-by-one shift or dropped terminal/non-standard residues |
| Graph connectivity | Check component count, edge-weight finiteness, and cutoff sensitivity (e.g., `4.5–8.0 Å` heavy-atom or Cα) | Disconnected target–allosteric sites reported without explicit status |
| JSON serialization | Strict RFC 8259 JSON (`allow_nan=False`), native Python `int`/`float` | `NaN`/`Infinity` tokens or `TypeError: int64 is not JSON serializable` |

## Scope Boundary

Network metrics (betweenness centrality, shortest paths, community partitions) demonstrate reproducible geometry/correlation calculations on sampled frames—they do **not** establish thermodynamic equilibrium, physical signaling timescales, or causal allostery without perturbation controls and uncertainty intervals across independent replicates.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/residue-network-analysis-execution.md)
