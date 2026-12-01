---
name: ensemble-numerical-controls
description: "Run bounded overlap, data-role and thermodynamic-ledger controls alongside inherited ensemble numerics."
---

## Numerical procedures and input contracts

- Sampling: accept a finite 1-D series with at least two samples and positive integer block widths in samples. For each width, partition into complete nonoverlapping blocks, record excluded tails and compute the SEM of block means. A curve does not select a universal block width or establish stationarity.
- BME diagnostics: require normalized nonnegative prior/posterior frame weights, a frames×observables calculated array, target vector and strictly positive sigma vector. Reject posterior mass outside prior support. Compute weighted residuals and KL divergence with declared zero-weight handling. Record phi=exp(-D_KL(w||w0)); it is an entropy-effective fraction of the stored frame count only for a uniform prior. For nonuniform priors keep it as a relative-entropy diagnostic. Record Kish ESS=1/sum(w^2) separately; neither statistic establishes temporal independence. Mean squared standardized residual has denominator N_observables; it is not fitted-degree-of-freedom reduced chi square. Range support per observable is necessary for an exact mean but does not establish joint/noisy-data adequacy.
- ABFE: explicitly declare exactly six external restraint coordinates, no extra restraints, K/2*(x-x0)^2, radian angles and matching distance/volume units. Integrate with r² sin(theta_A) sin(theta_B) Jacobians and compare the harmonic approximation only when eligible. Convert every kcal/mol energy factor by 4.184 to kJ/mol; reject absent/unsupported units. Preserve attachment/release sign, standard volume, symmetry and cycle accounting. This is correction arithmetic, not sampled binding free energy.
- Well-tempered bias: declare positive T and deltaT, gamma=(T+deltaT)/T, molar-energy units and R; a finite bias value does not establish a converged free-energy surface.
- MSM counts: require integer state IDs, positive integer lag and state count, frame spacing and time units. Count within each declared continuous segment only; never create transitions across boundaries. Counts are not a fitted estimator or validated kinetics.
- Membrane geometry: require an N×3 ring with at least three points and two Cartesian bond endpoints in one resolved image/unit/frame. A plane/polygon crossing test cannot recover missing topology, periodic unwrapping or protein surfaces.
- Overlap graph: validate a nonempty square symmetric boolean support matrix with true diagonal; graph connectivity describes caller-declared support, not estimated overlap. Preserve separate before/after-equilibration graphs and the support-definition method/threshold.
- Independent validation: require nonempty unique non-whitespace fit/validation observation IDs and report literal overlap. Reject leading/trailing whitespace instead of silently merging identity. Distinct IDs can remain experimentally correlated.
- Thermodynamic ledger: require positive temperature, explicit standard state, unique species and signed nonzero stoichiometry (products positive). For each species retain E, zpe, thermal_H excluding zpe, already-signed minus_TS, solvation and standard-state correction with units and provenance. Convert kcal/mol by 4.184; check finite conversion, per-species sums, products and aggregate. Explicit zero is a declared omission, not proof the omitted term is physically zero. Prevent double counting and incompatible temperatures/conventions. No electronic-structure calculation is performed.

Check derived as well as input finiteness. Preserve exact statistic definitions, units, roles, semantic identities and input/output hashes; native BME/engine execution and scientific sampling acceptance remain separate from these arithmetic procedures.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/ensemble-numerical-controls.md)
