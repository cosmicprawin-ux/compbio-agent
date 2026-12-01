# Changelog

## 0.3.1

- Bind optional Slurm node constraints into reviewed scientific plans for engine and hardware compatibility.
- Require observed owned-process GPU work when verifying GPU jobs; retain unknown telemetry as unconfirmed.

## 0.3.0

- Submit reviewed scientific scripts to native Slurm with staged input hashes, configurable resources, and exact-plan approval.
- Read plan-linked job logs and verify native completion receipts and declared output checks.
- Add OpenMM minimization and state-readback examples, plus an owned-process GPU activity watchdog.

## 0.2.1

- Connect to the scientific library’s `skills/` layout and refresh both catalog pins.
- Update scientific handoff links while retaining operational skills in `skills/` and Python code in `src/compbio_agent/`.

## 0.2.0

- Bundle 58 portable execution skills and 32 optional Clemson Palmetto profiles with their citations and supporting guides.
- Retrieve scientific methods from the separate 353-entry CompBio Skills catalog.
- Verify both catalog pins independently and resolve each skill within its owning repository.
- Link scientific, execution, and site guidance through the task workflow maps.

## 0.1.0

Initial release with a LangGraph conversation controller, local Gemma transport, version-pinned skill retrieval, scoped text evidence, exact operator approval, mock and Slurm scheduler modes, and an offline example.
