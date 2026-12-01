# CompBio Agent

**A LangGraph research assistant for computational biology, biophysics, and bioinformatics, using Gemma 4 31B Instruct.**

Work through scientific questions in a local terminal, retrieve methods from [CompBio Skills](docs/skills.md), and resume project conversations with saved context. The Agent includes [general execution skills](skills/execution/README.md) for checking files and run evidence, plus a [Clemson Palmetto extension](docs/slurm.md) for site guidance and Slurm workflows. It connects to stock Gemma served through a local model endpoint.

[Capabilities](#what-you-can-do) · [How a Turn Works](#how-a-turn-works) · [Quickstart](#quickstart) · [Example Conversation](#example-conversation) · [Documentation](docs/README.md)

## What You Can Do

- 🔎 **Explore scientific methods.** Find relevant guidance and identify the checks and evidence a task requires.
- 📂 **Inspect project evidence.** Read selected parts of text files and logs from folders you choose.
- 💬 **Continue a conversation.** Resume a named session with recent dialogue, the active objective, and evidence records.
- 📖 **Consult documentation.** Enable the [public documentation reader](docs/browsing.md) for selected manual pages.
- 🖥️ **Submit and Monitor Slurm Jobs.** Review and approve a prepared job plan, submit it through Slurm, and inspect scheduler state and output artifacts.

## How a Turn Works

```text
    +------------------------------+
    | Question + Named Session     |
    +------------------------------+
                    v
+-- LangGraph StateGraph ------------------------------------------------+
|                                                                        |
|   +------------------------------+        +------------------------+   |
|   | Initialize                   |        | Scientific Catalog     |   |
|   | Load Session + Task State    |   +----| CompBio Skills         |   |
|   +------------------------------+   |    +------------------------+   |
|                   v                  |                                 |
|   +------------------------------+   |    +------------------------+   |
|   | Retrieve Skills (RAG)        |<--+----| Operational Catalog    |   |
|   | Lexical Search + Hash Checks |        | Execution + Palmetto   |   |
|   | Read Relevant Excerpts       |        | Palmetto When Enabled  |   |
|   +------------------------------+        +------------------------+   |
|                   v                       ReAct-Style Loop             |
|   +------------------------------+        +------------------------+   |
|   | Gemma 4 31B Instruct         |--Call->| Typed Host Tools       |   |
|   | Decide or Answer             |<Result-| Policy + Evidence      |   |
|   +------------------------------+        +------------------------+   |
|                   v                                                    |
|   +------------------------------+        +------------------------+   |
|   | Finalize                     |--Save->| Named Session Store    |   |
|   | Save Answer + Evidence       |        | Turns + Evidence       |   |
|   +------------------------------+        +------------------------+   |
|                                                                        |
+------------------------------------------------------------------------+
                    |
                    v
    +------------------------------+
    | Answer + Saved Session       |
    +------------------------------+
```

Follow the conversation down the left column. The right column shows its skill libraries, tools, and saved session. The Agent checks the skill files before using them and controls which tools can run.

1. **Retrieve.** Find relevant scientific methods and execution guidance. Add Palmetto guidance when that extension is enabled. Give Gemma the selected passages as context; this is retrieval-augmented generation (RAG).
2. **Act and observe.** Gemma can request a tool. The Agent checks the request, runs a permitted operation, and returns its result. LangGraph controls this ReAct-style loop.
3. **Save and resume.** Keep recent dialogue, the active objective, and evidence records with the named session so follow-ups can continue the task.

The [architecture guide](docs/architecture.md) describes state, context and tool limits. Use the [workflow maps](WORKFLOWS.md) or [MD task index](MD_TASK_INDEX.md) to follow a task across the two catalogs.

## Which Repository Do I Need?

- **[CompBio Skills](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/README.md):** find scientific methods, review assumptions, and check analyses.
- **[CompBio Agent](#quickstart):** discuss a project, inspect files, and follow execution or Palmetto procedures.

## Quickstart

🚀 **Open a real Gemma conversation.** Use Python 3.11 or later on Linux or macOS. Keep the CompBio Skills checkout beside this repository, and start your [local Gemma server](docs/setup.md#start-the-reference-model) before opening a conversation. The example configuration connects to `127.0.0.1:8080`.

From the Agent repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
cp examples/config/local.example.json examples/config/local.local.json
compbio-agent verify-skills --skills-root ../compbio-skills
compbio-agent chat --config examples/config/local.local.json --session my-project
```

Ask a scientific question and continue with follow-ups. Type `:quit` to leave. Run the same chat command to resume the project. For a different library location, model endpoint, or project folder, follow [local setup](docs/setup.md). For cluster work, use the [Slurm and Clemson Palmetto guide](docs/slurm.md).

**Check your installation:** run `compbio-agent demo` without a model or GPU. [Details](docs/evaluation.md).

### Choose a Setup

- **Local Gemma:** follow [model and session setup](docs/setup.md).
- **Scientific methods:** connect a [matching CompBio Skills checkout](docs/skills.md); the Agent includes its execution guidance.
- **Slurm or Clemson Palmetto:** follow the [scheduler setup](docs/slurm.md) and enable the site guidance you need.

## Example Conversation

**A reproducible, scripted exchange.** This conversation is recorded from the [offline walkthrough](docs/example-conversation.md). It reads the bundled [synthetic RMSD checklist](src/compbio_agent/demo_skills/scientific/demo/demo-rmsd/SKILL.md) and reopens the same session for a follow-up. Gemma responses will vary.

**You**
> What should I check before comparing RMSD traces?

**CompBio**
> The synthetic RMSD guide recommends checking the alignment selection and reference frame before comparing traces. The guide supplies a procedure, and this demo ran no analysis.

**You**
> Continue with that RMSD task. What should I record?

**CompBio**
> For the same RMSD task, record the alignment selection, RMSD selection, reference frame, units, and trajectory identity.

Skill read: `demo-rmsd`. The reopened session retains both turns. [Reproduce the exchange](docs/example-conversation.md).

## Slurm Job Submission

With native Slurm enabled, the Agent submits approved plans through `sbatch` and records the job receipt. Review the generated script, then approve its exact plan ID with `compbio-agent approve`. Use `status` to inspect the job and `verify-artifact` to check its expected output. Scientific job plans bind the reviewed script, staged inputs, resources, and expected output checks. See the [Slurm guide](docs/slurm.md) for configuration, commands, and supported job scope.

## Repository Layout

| Path | What you’ll find |
| --- | --- |
| [`src/compbio_agent/`](src/compbio_agent/) | Conversation controller, model connection, skill retrieval, sessions, and tool permissions |
| [`examples/`](examples/) | Local and cluster configurations, plus the reproducible conversation walkthrough |
| [`skills/`](skills/README.md) | General execution skills, optional Clemson Palmetto profiles, and three guides for operating the Agent CLI |
| [`WORKFLOWS.md`](WORKFLOWS.md) and [`MD_TASK_INDEX.md`](MD_TASK_INDEX.md) | Routes that link relevant scientific, execution, and site skills |
| [`tests/`](tests/) | Controller, artifact, approval, retrieval, and package tests |
| [`docs/`](docs/README.md) | Setup, architecture, skill integration, and verification guides |

## Contributing and Citing

See the [contribution guide](CONTRIBUTING.md) for development and testing. Use the [citation metadata](CITATION.cff) when citing the Agent in research.

## License

CompBio Agent and its original operational skills are licensed under the [MIT License](LICENSE). Gemma weights, the companion scientific library, and external tools have their own distribution terms. See [third-party notices](THIRD_PARTY_NOTICES.md) for details.
