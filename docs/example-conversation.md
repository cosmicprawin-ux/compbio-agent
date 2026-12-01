# Conversation walkthrough

This reproducible offline walkthrough uses the real Agent controller with scripted replies and the bundled synthetic RMSD checklist. It shows a skill read, a saved session, and a follow-up. It does not measure Gemma performance or run a trajectory analysis.

## Reproduce the exchange

Install the Agent as described in [local setup](setup.md), then run this command from the repository root:

```sh
python examples/conversation.py
```

The [example script](../examples/conversation.py) uses a temporary session and prints only the conversational output. It requires no model server or cluster allocation. The same workflow is exercised by `compbio-agent demo`.

## Recorded output

```text
Scripted offline walkthrough
Skill read: demo-rmsd

You: What should I check before comparing RMSD traces?
CompBio: The synthetic RMSD guide recommends checking the alignment selection and reference frame before comparing traces. The guide supplies a procedure, and this demo ran no analysis.

You: Continue with that RMSD task. What should I record?
CompBio: For the same RMSD task, record the alignment selection, RMSD selection, reference frame, units, and trajectory identity.

Session: 2 saved turns
```

The controller reads [`demo-rmsd`](../src/compbio_agent/demo_skills/scientific/demo/demo-rmsd/SKILL.md) through the skill tool before returning the first answer. The second turn opens the same saved session and continues the RMSD topic. The example skill is a small test fixture; normal Gemma sessions retrieve scientific methods from CompBio Skills and execution guidance from the Agent's own catalog.

## Try the questions with Gemma

Follow the [real-chat quickstart](../README.md#quickstart) to start a named session with your local model service and the full scientific library. Ask the two questions above, inspect the selected skills, and compare the answer with their instructions. The model's wording and choices can differ from the scripted exchange.

For package tests and evidence checks, see [verification](evaluation.md).
