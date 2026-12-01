---
name: native-bme-execution
description: "Run the pinned BME source on a controlled noisy-mean with an isolated dependency overlay and recorded execution scope."
---

## BME execution and readback procedure

Choose a separately authorized licensed BME implementation and pin its actual source/API/runtime. Declare prior frame weights, calculated observables, experimental targets and uncertainty, units, regularization parameter and optimization settings. Check normalized nonnegative weights and compatible array axes; reject posterior mass outside zero prior support and nonfinite inputs/outputs. Keep fit and validation observations separate.

Establish the prior weights from the producing ensemble. Frames from biased or enhanced sampling need the appropriate prior reweighting before experimental refinement. Declare each observable's forward calculation and averaging operator, including nonlinear transformations where applicable. The uncertainty supplied to the independent-Gaussian formulation includes the experimental and forward-model error assumptions. Keep those assumptions visible when the errors are uncertain or correlated. [BME original methods, Sections 2 and 3](https://doi.org/10.1007/978-1-0716-0270-6_15)

For the pinned BME array API, calculated observables have frame rows and observable columns; the experimental array has observable rows with target, standard deviation and bound flag, and prior weights have one entry per frame. Require positive standard deviations and preserve these identities across dataset concatenation. For this implementation, distinguish its mean squared standardized residual from a degrees-of-freedom adjusted reduced chi-squared. The reported phi uses exp(-D_KL(w||w0)); for a uniform prior it is the entropy-effective fraction of the frame count. For a nonuniform prior, retain phi as a relative-entropy diagnostic. Kish ESS uses 1/sum(w^2). Record the formulas and prior, and keep these measures separate from temporal statistical independence. [Pinned statistic and relative-entropy definitions](https://github.com/KULL-Centre/BME/blob/314d3b5bb8cd400c1a9eee984acdb903a03c3da4/BME_tools.py)

If execution is authorized, write new attempt outputs and preserve convergence/error diagnostics and the actual objective/statistic definitions. Reopen posterior weights and independently check normalization, weighted residuals, KL/prior support, entropy-effective fraction and Kish ESS. Compare like-for-like observables; a scalar arithmetic control is not a native optimizer result. Successful optimization does not establish ensemble adequacy, independent validation or experimental kinetics. This instruction package contains neither BME source nor historical execution outputs.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/native-bme-execution.md)
