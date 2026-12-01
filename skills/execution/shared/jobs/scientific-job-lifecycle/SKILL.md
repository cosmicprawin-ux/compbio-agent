---
name: scientific-job-lifecycle
description: "Coordinate a scientific job from method selection and preflight through an authorized submission, monitoring, validation and result handoff on a selected compute site."
---

# Scientific job lifecycle

1. Select a scientific skill and retain its version, evidence scope and acceptance criteria. The scientific method defines valid inputs, parameters and interpretation; this execution skill handles the run lifecycle.
2. Freeze input identities and SHA256 digests, parameter files, tool versions and requested outputs. Reuse a compatible archived result before scheduling duplicate work.
3. Select a runtime/site profile. Establish an allowed write root, explicit executable/environment, resource estimate, dependency graph and authorization scope. Resolve missing inputs and CPU preparation before requesting accelerators.
4. Create a handoff record using the consuming runtime's declared schema. Separate preflight, submit-ready, submitted, running, scheduler-complete, scientifically-validated and failed states. A valid record is a planning receipt, not permission to submit.
5. Submit only when the current user instruction or recorded approval covers that exact action. Use the site's access and scheduler skills. Capture the scheduler ID and immutable attempt directory, and monitor actual work as required by that site.
6. Validate both scheduler outcome and scientific criteria. Save commands, versions, timing scope, logs, failures, output digests and validator results. A zero exit code does not establish a scientifically correct result.
7. Hand results back as files and a concise evidence receipt. Keep unsupported conclusions and untested portability explicit. Creating a handoff file does not authorize sending a message to anyone.

## Runtime selection

Use a site profile for access, account/partition, modules, container paths and job policies. Another cluster can add another site profile without changing the scientific procedure. Local execution would need its own profile and user authorization.

Apply the current user and host authorization policy to each exact action. This guide itself supplies no scheduler execution or scientific validation.

## Scope and reuse decisions

Use the exact vocabulary of the selected schema. This procedure distinguishes preflight, submit-ready, submitted, running, scheduler-complete, scientifically-validated and failed states. If a selected recovery adapter uses planned/preflight-ok/authorized or another vocabulary, record the explicit translation and preserve each state's evidence requirements. Archive-review and preparation actions can finish without a submission stage. Existing user authorization persists when it covers the unchanged action/plan.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-job-lifecycle.md)
