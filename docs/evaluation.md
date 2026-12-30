# Verification

From an installed checkout, run the package tests and the CLI demo.

```console
python -m unittest discover -s tests -v
compbio-agent demo
```

Set `COMPBIO_TEST_SKILLS` to the CompBio Skills checkout to run all `144` automated tests across 14 test modules, including companion-catalog integration checks and the paired BM25 retrieval benchmark (`tests/test_retrieval_benchmark.py`, verifying `472/472` skills, `94/94` curated scientific queries, and `11/11` scientific workflow queries at Rank #1) plus onboarding, environment discovery, non-Slurm boundaries, setup skill retrieval, and adversarial scientific regression checks (`tests/test_onboarding_and_setup.py`). The test suite also covers context-budget eviction, KV-cache stability, SSE streaming, Project Brief compaction, human-communication handling, and colored/plain terminal UI (`tests/test_context_budget.py`, `tests/test_graph_and_runtime.py`, `tests/test_conversational_ux.py`, `tests/test_human_communication.py`, `tests/test_cli_ui.py`), local biophysics/sandboxed calculator/recipe tools (`tests/test_bio_tools_and_recipes.py`), AlphaFold Kinome, Slurm `--requeue`, `<think>` streaming suppression, and opt-in local workspace RAG (`tests/test_late2026_features.py`), isolated session workspace file creation and inline script staging (`tests/test_workspace_files.py`), native job and Slurm safeguards (`tests/test_scientific_jobs.py`, `tests/test_execution_hardening.py`), and operational/release contracts (`tests/test_operational.py`, `tests/test_release.py`). The verifier in the [skills contract](skills.md) checks both the companion scientific catalog (`375` entries) and the Agent's bundled operational catalog (`97` entries).

The offline tests and demo use scripted models and mock or unit-tested scheduler runners. They require no model files or GPU and do not establish live Gemma reasoning accuracy, end-to-end autonomous submission, or biological validity. Use [local setup](setup.md) to check your Gemma endpoint and [Slurm profiles](slurm.md) to exercise approved plans on a native scheduler.

The [conversation walkthrough](example-conversation.md) records the two conversational turns from the same workflow. Reproduce its text with `python examples/conversation.py` from the checkout.

When checking a real workflow, record the scheduler receipt, verify the expected artifact, and apply the scientific method's acceptance criteria to the result.
