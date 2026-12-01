---
name: scientific-skill-artifact-evaluation
description: "Compare scientific skill revisions through bounded model-selected tool tasks, independent artifact checks and matched runtime settings without conflating execution with scientific acceptance."
---

# Evaluate a scientific skill through artifacts

Freeze realistic tasks, input artifacts, method versions, tool implementations and grading criteria before model evaluation. Include accepted, incomplete and malformed cases. Derive numerical expectations from raw illustrative case or an independent reference implementation; keep grading labels out of model messages.

Compare a previous skill with the proposed revision using the same model, decoding settings, allowed tools, illustrative case bytes and output budgets. Supply the full relevant instructions and references for both arms. Record context hashes, prompt tokens and a deterministic context-size guard; do not compact a failing arm after observing its outcomes.

Document each available tool with its purpose, accepted input kind, exact argument schema and returned statuses. Names alone can leave tool selection ambiguous even when the scientific guidance is appropriate. Keep this interface identical across the compared arms.

Run each task in a fresh conversation and isolated output directory. If tool access is constrained, state that scope: a model-selected tool whose arguments are bound to an approved illustrative case is not an unrestricted autonomous agent. Save raw requests, replies, tool results and final artifacts. Preserve invalid requests, missing fields and failed cases; distinguish an environment failure before inference from a scientific or model failure.

Grade artifact content and identity rather than the presence of reassuring wording. Check numeric values with declared tolerances, chemical/parameter declarations against their approved source, and citations against literal source hashes/locators and requested authority/version. Keep native exit, declared receipt consistency, scientific acceptance and biological validity distinct.

Preserve failures and measured cost even if a previous revision wins. Use demonstrated failures to justify a narrow revision, then test changed behavior on fresh cases. A replay of the same authored set measures regression, not new generalization evidence.

Read [the evaluation contract](../../../../references/guide-2269ba75d8a2af43.md) for control and reporting details. Environment, scheduling, cache placement and measured run evidence belong in a separate execution profile.

## Scope and reuse decisions

A request to inspect or regrade already saved artifacts does not require new inference. Preserve original grades and clearly label posthoc criteria, source scope and missing observations. For a new comparison, keep pre-inference freezing and fresh-case requirements; replaying the authored panel remains regression evidence.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/scientific-skill-artifact-evaluation.md)
