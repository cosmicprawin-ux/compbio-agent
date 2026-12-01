---
name: checked-scientific-handoff
description: "Use typed scientific receipts to resolve an identity, verify a workflow handoff, and cite only matching archive evidence."
---

# Checked scientific handoff

Treat the user's request, the source file, and the verified observations as separate inputs. Confirm which receipt is bound to the latest request. Retain the producing path, exact identifiers, and checksums.

- For a chain selection, resolve the author and label namespaces against the current coordinate evidence. Ask a focused question only when the same text refers to different chains. A supplied namespace resolves the saved choice.
- For an Amber handoff, compare the topology and coordinate pair and state the verified energy and box information. A coordinate file without dynamics velocities may need initialization and an explicit equilibration protocol.
- For embeddings, compare the requested accession to the artifact's accession before reporting any results. Record the model layer, physical output path and residue dimensions from the successful run.
- For a citation, select compatible edition evidence and include its exact URL in the displayed answer. When lookup produced no usable evidence, state the gap. Limit statements to the verified observations and separate any proposed next step.

## Scope and reuse decisions

Once an explicit namespace or exact artifact identity resolves a choice, carry it into the receipt instead of asking the same clarification again. When comparing a displayed answer against a receipt, check the actual accession/path/version and stated observation, not merely a valid envelope or reassuring wording.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/checked-scientific-handoff.md)
