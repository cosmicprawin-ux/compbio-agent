---
name: observable-fit-review-execution
description: "Reproduce supplied binding or SAXS evidence reviews with pinned arrays, explicit units and isolated outputs; keep scientific fit interpretation in its method skill."
---

# Execute an observable evidence review

Use the scientific affinity/SAXS skill to select the interpretation and model assumptions. This package handles artifact identity, array readback and controlled arithmetic. It does not fit a new model or validate a sample.

Record input file hashes, original sample/model/assay identifiers, tool/version, column order, units and output location. Keep source arrays unchanged and write all derivatives in the authorized isolated output directory. Prefer a compatible existing Python environment; do not mix unrelated engine-specific library paths.

For supplied SAXS arrays, declare curve columns q/I/sigma and fit columns q/observed-I/sigma/fitted-I with units and uncertainty semantics. Check finite values, ordering, shape/row alignment and intended q ranges before residual/fit diagnostics. Use a separately selected compatible array implementation with explicit new outputs; neither an omitted absolute-source helper nor a source-metadata page is executable evidence.

Require the selected implementation to reject nonfinite values, nonpositive uncertainties, nonincreasing q and ambiguous/unmatched grids. Its configurable q tolerance is an engineering choice tied to archived table precision; adjust it only with an explicit precision/unit justification. It records a mean-square standardized residual over N points and descriptive sign-run length, withholds structural ranking, and does not turn those into reduced chi-squared or CorMap significance. Unknown physical q units may be recorded explicitly for numerical-grid review but must block size/physical-q interpretation.

After q-grid matching, require the fit table's observed intensities and uncertainties to agree with the selected source curve under explicitly declared value tolerances. A q match alone cannot establish those identities. If the selected reader reports either identity check as false, preserve the discrepancy and withhold interpretation of that residual as a fit to the selected source data. Keep the q-grid tolerance distinct from the intensity and uncertainty precision assumptions.

For binding arithmetic, retain the exact stoichiometry, active versus nominal concentrations, free/total convention, signal model and parameter units with the calculation. Controlled mass-balance examples demonstrate depletion/identifiability issues, not an experimental Kd measurement. Do not assign an affinity or nonbinder label from successful script execution.

Do not submit jobs, install software, download models or overwrite source data merely because this execution skill is available. Use the current user's compute and write authorization.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/observable-fit-review-execution.md)
