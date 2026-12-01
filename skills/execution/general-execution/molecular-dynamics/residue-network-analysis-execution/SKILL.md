---
name: residue-network-analysis-execution
description: "Reproduce mapped residue-network CPU checks while separating native trajectory processing, numerical algorithms and biological interpretation."
---

# Residue-network analysis execution

Use an isolated output directory, bytecode disabled and owned cache/temp paths. Inspect the actual interpreter/package versions; existing NumPy/SciPy/NetworkX are sufficient for these checks. Do not install a full AlloViz stack merely to qualify a simpler descriptor.

Check the independently chosen analysis against controlled coupled/uncoupled/zero-variance, rigid-transform, periodic-contact, mapping/shape/finiteness/mask and disconnected-path cases. Native package replication and valid experimental controls remain separate from algorithm/metadata consistency; no analysis helper or package reproduction is bundled.

Before trajectory processing, verify the actual PSF/DCD identities and hashes. If CPPTRAJ is chosen, declare whole-protein periodic imaging before Cα export, then inspect the returned NetCDF units/cells and residue mapping. Preserve topology identity, representative atom order, image/reference choices and saved-frame spacing; do not infer completed processing from this procedure.

Preflight strict JSON serialization of any numeric report, including supported NumPy scalar counts; convert those values to the intended standard Python numeric types without hiding nonfinite or unsupported data. Record calculation and report-serialization status separately. For a report-only repair, verify unchanged scientific inputs/settings and reopen the resulting artifacts before acceptance; no earlier computation or repair is implied.

Compare artifacts, source hashes, logs and metrics—not only scheduler success. Results demonstrate parser/geometry/algorithm mechanics, not equilibrium, stable MI, physical communication time or causal allostery. Report graph-threshold sensitivity and uncertainty limits with any path or centrality output.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/residue-network-analysis-execution.md)
