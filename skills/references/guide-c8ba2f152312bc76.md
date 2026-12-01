<!-- Authored procedural guidance; cited sources retain their own rights. -->

# Solubility intake contract

Use a table or JSON appropriate to the supplied artifacts. Missing fields remain null/unknown, not defaults.

| Field group | Minimum useful content |
|---|---|
| Identity | compound/source ID, submitted structure, stereo/charge, salt/free form, counterion, hydrate/solvate, parent mapping and its policy |
| Quantity | author's endpoint label and definition, measured versus predicted, raw value/relation/units, log base/scale, total versus un-ionized/free monomer or operationally counted species |
| Conditions | solvent/buffer composition, pH initially and at equilibrium if reported, temperature, additives/cosolvent fraction, nominal load and actual dissolved concentration when available |
| Time and phase | delivery from solid or stock, observation/incubation time, documented equilibrium evidence, starting/residual phase and method of characterization, phase conversions |
| Measurement | separation/filtration/centrifugation, detector, calibration/recovery, detection/quantification limits, adsorption/degradation or particle controls if supplied |
| Uncertainty | replicates and independent batch/lab/source, raw dispersion and its definition, bounds/censoring, unknown uncertainty explicitly retained |
| Prediction | model/release and chemical-state policy, target endpoint/conditions, training relationship, applicability domain and uncertainty meaning |
| Provenance | artifact path/URL, version/access date, SHA256, exact page/section/table/row, rights, primary versus secondary, raw versus derived value |
| Compatibility | endpoint/condition group, conversion derivation and mass basis, duplicate source/experiment group, include/exclude/defer reason |

Example decisions: a DMSO-dilution turbidity threshold at 10 minutes remains kinetic/protocol-specific; a filtrate concentration with unknown colloid exclusion is operationally defined; a pH 7 total concentration cannot be silently relabeled S0. A censored <1 microgram/mL result remains an upper bound after a documented conversion.

The useful intake artifact is traceable to the source and supports a specific comparison. It is not necessary to fill every column before reporting the portions that are known. No one universal concentration, detergent response or filter size certifies solubility or assay compatibility.
