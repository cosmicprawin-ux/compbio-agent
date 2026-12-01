# Verification

From an installed checkout, run the package tests and the CLI demo.

```console
python -m unittest discover -s tests -v
compbio-agent demo
```

Set `COMPBIO_TEST_SKILLS` to the CompBio Skills checkout to include checks against the companion scientific catalog. The verifier in the [skills contract](skills.md) checks both the companion scientific catalog and the Agent's bundled operational catalog.

The offline demo checks the session, a typed tool read, mock approval and repeat receipt reuse, and the result of looking for a missing artifact. Its scheduler and model are scripted. It requires no model files or GPU and does not measure Gemma performance or scientific accuracy. Use [local setup](setup.md) to check your Gemma endpoint and [Slurm profiles](slurm.md) to exercise the registered CPU smoke plan on a native scheduler.

The [conversation walkthrough](example-conversation.md) records the two conversational turns from the same workflow. Reproduce its text with `python examples/conversation.py` from the checkout.

When checking a real workflow, record the scheduler receipt, verify the expected artifact, and apply the scientific method's acceptance criteria to the result.
