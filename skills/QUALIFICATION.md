# Skill qualification

Use the skill instructions and their cited sources to judge whether a method fits the inputs, software version, and scientific question. The [source-linked review index](citations/refinement-review.json) records selected published method and implementation references. The [catalog](catalog.json) records each skill ID, layer, file digest, and evidence scope.

## Read evidence at the right level

| Evidence | What it establishes |
| --- | --- |
| Source and contract review | The method, API, file format, or written procedure has been checked against documentation appropriate to the skill. |
| Numerical or artifact check | A named calculation, input identity, or output property has been checked for the stated context. |
| Native execution | The actual software, versions, inputs, and outputs were observed for the specific operation. |
| Scientific interpretation | The result satisfies the acceptance criteria and assumptions for the question and data. |

A new use should check the relevant layers separately. See [validation](VALIDATION.md) for the release checks available from this checkout.

Scientific method qualification is in [CompBio Skills](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/QUALIFICATION.md).

<a id="execution"></a>

## Portable execution

Use the [execution index](execution/README.md) to check tools, versions, inputs, and expected artifacts for a proposed operation.

<a id="palmetto"></a>

## Clemson Palmetto

Use the [site index](sites/README.md) alongside the current site documentation and the authorized operator's configuration. Confirm scheduler state and verify output artifacts separately.
