# How execution skills were built

## Sources and decisions

The library began with procedures drawn from primary papers, books, software manuals, official documentation, and earlier computational workflows. Authors turned selected material into task-specific instructions with explicit assumptions, inputs, outputs, interpretation limits, and checks. Portable execution and Palmetto-specific responsibilities were separated so the scientific methods could be reused on other systems.

1. **Select source material.** Record the edition, relevant method, and source locator. Keep general bibliography references distinct from works actually inspected for a scientific decision.
2. **Write or refine the skill.** Use the existing ID where it covers the task. Check equations, units, versioned interfaces, and artifact requirements against applicable sources. Add related routes by link.
3. **Review the procedure.** Reviewers worked by scientific method family and examined assumptions, plausible counterexamples, and missing evidence. Independent reviewers checked selected high-consequence material.
4. **Check application.** Use focused examples to review interpretation, missing inputs, reproducibility, and handoffs. Distinguish source review, numerical controls, native execution, and agent behavior.
5. **Prepare the library.** Link public sources and the material review ledger. Validate skill packages, the catalog, workflow routing, and file hashes. Preserve original sources and raw execution records in their respective archives.

The [workflow verification guide](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/docs/WORKFLOW_EVIDENCE.md) explains the practical checks used across the library. The [public source index](citations/refinement-review.json) links the instructions to public references and locators. [Validation](VALIDATION.md) describes the available release checks.

## Authoring and review tools

| Tool or guidance | How it was used |
| --- | --- |
| [OpenAI Codex skill-creator](https://github.com/openai/skills/tree/main/skills/.system/skill-creator) | Initial packaging conventions and validation for task-focused instructions with progressively loaded references. |
| [Anthropic skill-creator](https://github.com/anthropics/skills/tree/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/skill-creator) | Guided refinement of existing skills and comparison design. The upstream validator, aggregation, and static review tools ran locally. Independent Codex contexts supplied responses. |
| [Superpowers](https://github.com/obra/superpowers/tree/22f0b463e7a5e579904dd6211a520321035526f7) | Guided targeted skill revisions, missing-input tests, and counterexamples. |
| [K-Dense Science Superpowers](https://github.com/K-Dense-AI/science-superpowers/tree/0374bdf82c2372bdf1667e3c762146c3a29215f5) | Informed scientific authoring and the choice to freeze evaluation expectations before collecting answers. |
| [K-Dense scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e) | Selected reference patterns and scientific-critical-thinking checks for assumptions, independence, uncertainty, and interpretation. |
| [Skill Seekers 3.11.0](https://github.com/yusufkaraaslan/Skill_Seekers/tree/4aed91194d309e0323d5a5904f09a3ef0a3bf07e) | Extracted selected official Slurm and GROMACS documentation locally. A small adaptation preserved ordinary HTML prose for comparison against the manuals. |
| [book-to-skill 2.0.1](https://github.com/virgiliojr94/book-to-skill/tree/79b3fa66d249635453f8e9bc517fe033ac9d5a91) | Extracted versioned PyMBAR documentation and a Bayesian ensemble refinement chapter. Reviewers checked the technical extraction against original source locators before folding applicable guidance into existing skills. |

Contributors can reproduce the package checks with `python3 scripts/validate_skill_libraries.py --scientific-root ../compbio-skills` from the Agent root. Reviewers can follow the [per-skill citations](citations/README.md) to inspect the original works. Individual sources and authoring tools remain under their respective terms.
