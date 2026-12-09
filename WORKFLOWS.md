# Workflow maps

Use the [MD task index](MD_TASK_INDEX.md) for detailed cross-links across MD tasks.

Start with the question and the artifacts already available. Each route connects selected scientific decisions to portable execution contracts and optional Palmetto profiles. The lists are choices, not a command sequence; enter at the matching branch and keep the scope of each linked skill. Read [usage](skills/USAGE.md) and [qualification](skills/VALIDATION.md) before claiming a calculation or scientific result.

The 22 examples complement the complete [skills tree](skills/TREE.md). The [machine-readable routes](skills/navigation/workflows.json) use stable skill IDs. The Agent catalog resolves execution and Palmetto IDs; the companion scientific catalog resolves scientific IDs.

| Task | Starting question |
| --- | --- |
| [Review existing papers or scientific evidence](#review-existing-evidence) | The deliverable is an evidence review or a checked interpretation of supplied material. |
| [Identify an MD stage or recover a continuation](#md-stage-or-restart) | Existing MD files/logs must be assigned to the right engine, stage or restart. |
| [Prepare a complete complex or membrane system](#prepare-complete-md-system) | A composition/parameter handoff is needed before native construction or relaxation. |
| [Review trajectories, replicas or residue networks](#review-trajectory-or-network) | Supplied topology/trajectory artifacts need physical-identity and observable review. |
| [Audit alchemical, BAR/MBAR or endpoint-binding evidence](#audit-free-energy-data) | Existing energy/work/window artifacts need estimator, sign, support and cycle review. |
| [Review observables or refine a sampled ensemble](#fit-observables-or-refine-ensemble) | Experimental observables and model/ensemble predictions must be paired before interpretation or reweighting. |
| [Choose and review a structure-prediction task](#predict-or-review-structure) | A structure request needs task selection, input identity and sample-matched confidence review. |
| [Carry a protein design through its identity handoffs](#design-backbone-and-sequence) | A new backbone or sequence is requested with fixed motifs/scaffold/context. |
| [Prepare or review docking evidence](#review-docking-artifacts) | The question concerns a supplied receptor/ligand pose, docking result or screening comparison. |
| [Map antibody domains and review structural evidence](#review-antibody-workflow) | Antibody/nanobody sequences, numbering and structures require domain/chain mapping. |
| [Select and audit protein-model representations](#extract-protein-model-features) | Embeddings or residue features are requested from a compatible cached protein model. |
| [Adapt or check continuation of a protein model](#adapt-or-resume-protein-model) | The request concerns a task head/adapter, protected evaluation roles or continuation state. |
| [Curate kinetic evidence or review enzyme prediction](#curate-or-model-enzyme-kinetics) | Enzyme measurements, progress curves or learned kinetic predictors need a matched endpoint/construct contract. |
| [Carry bulk RNA-seq from input audit to a declared comparison](#bulk-rnaseq-handoff) | Bulk read/count/quantification inputs must be connected to a defensible design and selected downstream fit. |
| [Audit single-cell counts, correction and representations](#single-cell-input-and-representation) | Single-cell inputs need capture/feature/donor identity and a representation appropriate to the next question. |
| [Choose a donor-aware single-cell comparison](#single-cell-replicate-comparison) | The question is within-cell-type expression or graph-neighborhood abundance across independent samples. |
| [Choose RNA format, secondary-structure or embedding work](#rna-format-structure-or-embedding) | The task concerns supplied RNA representations, a thermodynamic ensemble or RNA-FM features. |
| [Assemble assay and ADMET evidence for a research decision](#review-assays-and-lead-evidence) | Compound-level observations need comparable endpoints, identities and transparent missingness. |
| [Review target engagement and induced proximity](#review-target-engagement-or-proximity) | Thermal/chemoproteomic measurements or ternary/degradation artifacts need endpoint-specific interpretation. |
| [Collect a bounded set of scientific source records](#collect-bounded-source-records) | Missing documentation or a few public records are explicitly requested before evidence curation. |
| [Bootstrap CompBio Agent and local LLM serving](#bootstrap-agent-and-local-llm) | Installing CompBio Agent, verifying paired catalogs with init/doctor, or starting a local OpenAI-compatible LLM server. |
| [Provision isolated scientific environments and navigate software licenses](#provision-scientific-environment) | Drafting reviewable Conda/Mamba/container setups for MD, structure prediction, docking, or transcriptomics, or finding official portals and open-source alternatives for licensed tools. |

## Shared execution and site boundaries

For an authorized operation, select only the applicable [runtime readiness](skills/execution/shared/environments/scientific-runtime-readiness/SKILL.md), [run receipts](skills/execution/shared/provenance/scientific-run-receipts/SKILL.md) and [artifact evaluation](skills/execution/shared/validation/scientific-skill-artifact-evaluation/SKILL.md) contracts. They do not implement the scientific method. On Palmetto, apply [session access](skills/sites/palmetto/sites/access/palmetto-session-access/SKILL.md) and [Slurm policy](skills/sites/palmetto/sites/jobs/palmetto-slurm-jobs/SKILL.md) using current user/site authority. A site profile is unnecessary for local or read-only scientific review.

<a id="review-existing-evidence"></a>
## Review existing papers or scientific evidence

The deliverable is an evidence review or a checked interpretation of supplied material.

**Scientific choices:** [scientific-citation-lookup](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/citations-and-memory/scientific-citation-lookup/SKILL.md), [citation-relevance](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/citations-and-memory/citation-relevance/SKILL.md), [database-evidence-integration](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/database-integration/database-evidence-integration/SKILL.md)

**Portable execution, when needed:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

**Optional Palmetto profiles:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

| Choose this branch when | Read |
| --- | --- |
| Locate and verify a supplied source passage | [scientific-citation-lookup](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/citations-and-memory/scientific-citation-lookup/SKILL.md), [citation-relevance](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/citations-and-memory/citation-relevance/SKILL.md) |
| Reconcile observations across existing records | [database-evidence-integration](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/database-integration/database-evidence-integration/SKILL.md) |

**Handoff evidence:** Exact source edition and inspected passage/row; Claim supported, qualified or unsupported, with unresolved context.

**Boundary:** Scientific-only route. It can end with a reviewed interpretation; no execution or cluster step is needed.

[Back to workflow choices](#workflow-maps)

<a id="md-stage-or-restart"></a>
## Identify an MD stage or recover a continuation

Existing MD files/logs must be assigned to the right engine, stage or restart.

**Scientific choices:** [md-stage-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/md-stage-intake/SKILL.md), [gromacs-continuation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/gromacs-continuation/SKILL.md), [amber-restart](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/amber-restart/SKILL.md), [namd-restart](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/namd-restart/SKILL.md)

**Portable execution, when needed:** [scientific-job-recovery-receipts](skills/execution/shared/jobs/scientific-job-recovery-receipts/SKILL.md), [stage-evidence-reconciliation](skills/execution/shared/agent-workflows/stage-evidence-reconciliation/SKILL.md)

**Optional Palmetto profiles:** [palmetto-session-access](skills/sites/palmetto/sites/access/palmetto-session-access/SKILL.md), [palmetto-slurm-jobs](skills/sites/palmetto/sites/jobs/palmetto-slurm-jobs/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| GROMACS checkpoint continuation | [gromacs-continuation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/gromacs-continuation/SKILL.md) |
| Amber restart | [amber-restart](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/amber-restart/SKILL.md) |
| NAMD restart | [namd-restart](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/namd-restart/SKILL.md) |

**Handoff evidence:** Producing topology/run identity and requested stage; Matched state/checkpoint/log artifacts and preserved failed attempts.

**Boundary:** Choose one engine branch. Receipt reconciliation is not a native continuation; Palmetto access/job policy is optional and supplies no launch authorization.

[Back to workflow choices](#workflow-maps)

<a id="prepare-complete-md-system"></a>
## Prepare a complete complex or membrane system

A composition/parameter handoff is needed before native construction or relaxation.

**Scientific choices:** [complete-complex-parameter-compatibility](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/complete-complex-parameter-compatibility/SKILL.md), [complex-preparation-native-handoff](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/complex-preparation-native-handoff/SKILL.md), [membrane-protein-orientation-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/membrane-protein-orientation-intake/SKILL.md), [membrane-protein-bilayer-construction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/membrane-protein-bilayer-construction/SKILL.md)

**Portable execution, when needed:** [complex-preparation-execution](skills/execution/general-execution/molecular-dynamics/complex-preparation-execution/SKILL.md), [membrane-protein-preparation-execution](skills/execution/general-execution/molecular-dynamics/membrane-protein-preparation-execution/SKILL.md)

**Optional Palmetto profiles:** [palmetto-complex-preparation](skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-complex-preparation/SKILL.md), [palmetto-membrane-preparation-profile](skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-membrane-preparation-profile/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Complete soluble complex | [complete-complex-parameter-compatibility](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/complete-complex-parameter-compatibility/SKILL.md), [complex-preparation-native-handoff](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/complex-preparation-native-handoff/SKILL.md), [complex-preparation-execution](skills/execution/general-execution/molecular-dynamics/complex-preparation-execution/SKILL.md), [palmetto-complex-preparation](skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-complex-preparation/SKILL.md) |
| Membrane orientation and construction | [membrane-protein-orientation-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/membrane-protein-orientation-intake/SKILL.md), [membrane-protein-bilayer-construction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/membrane-protein-bilayer-construction/SKILL.md), [membrane-protein-preparation-execution](skills/execution/general-execution/molecular-dynamics/membrane-protein-preparation-execution/SKILL.md), [palmetto-membrane-preparation-profile](skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-membrane-preparation-profile/SKILL.md) |

**Handoff evidence:** Retained components, chemical states, atom/residue maps and parameter versions; Stage-bound topology/coordinates, box, counts, charge and unresolved assignments.

**Boundary:** Soluble-complex and membrane paths are alternatives with possible shared inputs, not an instruction to construct every system twice.

[Back to workflow choices](#workflow-maps)

<a id="review-trajectory-or-network"></a>
## Review trajectories, replicas or residue networks

Supplied topology/trajectory artifacts need physical-identity and observable review.

**Scientific choices:** [trajectory-analysis](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-analysis/SKILL.md), [md-replica-uncertainty](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/md-replica-uncertainty/SKILL.md), [residue-network-construction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/residue-network-construction/SKILL.md), [allosteric-network-comparison](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/allosteric-network-comparison/SKILL.md)

**Portable execution, when needed:** [scientific-run-receipts](skills/execution/shared/provenance/scientific-run-receipts/SKILL.md), [residue-network-analysis-execution](skills/execution/general-execution/molecular-dynamics/residue-network-analysis-execution/SKILL.md)

**Optional Palmetto profiles:** [palmetto-allostery-analysis](skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-allostery-analysis/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Trajectory identity and observable uncertainty | [trajectory-analysis](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-analysis/SKILL.md), [md-replica-uncertainty](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/md-replica-uncertainty/SKILL.md), [scientific-run-receipts](skills/execution/shared/provenance/scientific-run-receipts/SKILL.md) |
| Residue network comparison requested | [residue-network-construction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/residue-network-construction/SKILL.md), [allosteric-network-comparison](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/allosteric-network-comparison/SKILL.md), [residue-network-analysis-execution](skills/execution/general-execution/molecular-dynamics/residue-network-analysis-execution/SKILL.md), [palmetto-allostery-analysis](skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-allostery-analysis/SKILL.md) |

**Handoff evidence:** Topology/atom order, frame/segment/time identities and actual observable settings; Replica/selection provenance and checked outputs, with unperformed scientific checks.

**Boundary:** The network executor/site profile applies to the network branch, not every trajectory analysis; network change is not automatically an allosteric mechanism.

[Back to workflow choices](#workflow-maps)

<a id="audit-free-energy-data"></a>
## Audit alchemical, BAR/MBAR or endpoint-binding evidence

Existing energy/work/window artifacts need estimator, sign, support and cycle review.

**Scientific choices:** [alchemical-free-energy-setup](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/alchemical-free-energy-setup/SKILL.md), [free-energy-bar-audit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/free-energy-bar-audit/SKILL.md), [relative-binding-cycle-validation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/relative-binding-cycle-validation/SKILL.md), [endpoint-mmpbsa-mmgbsa-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/endpoint-mmpbsa-mmgbsa-review/SKILL.md)

**Portable execution, when needed:** [ensemble-numerical-controls](skills/execution/general-execution/scientific-analysis/ensemble-numerical-controls/SKILL.md), [endpoint-binding-energy-execution](skills/execution/scientific-workflows/molecular-dynamics/endpoint-binding-energy-execution/SKILL.md)

**Optional Palmetto profiles:** [palmetto-ensemble-controls](skills/sites/palmetto/palmetto/scientific-analysis/palmetto-ensemble-controls/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Set up or audit chemical-state/cycle identities | [alchemical-free-energy-setup](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/alchemical-free-energy-setup/SKILL.md), [relative-binding-cycle-validation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/relative-binding-cycle-validation/SKILL.md) |
| Inspect estimator inputs and diagnostics | [free-energy-bar-audit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/free-energy-bar-audit/SKILL.md) |
| The requested operation is an MM/PBSA or MM/GBSA endpoint calculation/review | [endpoint-mmpbsa-mmgbsa-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/endpoint-mmpbsa-mmgbsa-review/SKILL.md), [endpoint-binding-energy-execution](skills/execution/scientific-workflows/molecular-dynamics/endpoint-binding-energy-execution/SKILL.md) |

**Handoff evidence:** State/leg/repeat roles, Hamiltonians, units, temperature and retained sample indices; Signed estimates, uncertainties, missing data and separate arithmetic/sampling decisions.

**Boundary:** Choose the estimator/protocol branch before execution. Ensemble execution/site entries support bounded controls; the endpoint executor has its own version-bound native contract. None is a bundled engine launcher.

[Back to workflow choices](#workflow-maps)

<a id="fit-observables-or-refine-ensemble"></a>
## Review observables or refine a sampled ensemble

Experimental observables and model/ensemble predictions must be paired before interpretation or reweighting.

**Scientific choices:** [experimental-ensemble-backcalculation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/ensembles/experimental-ensemble-backcalculation/SKILL.md), [saxs-fit-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/scattering/saxs-fit-review/SKILL.md), [bayesian-ensemble-refinement](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/05-interpret-results/bayesian-ensemble-refinement/SKILL.md)

**Portable execution, when needed:** [observable-fit-review-execution](skills/execution/scientific-workflows/scientific-analysis/observable-fit-review-execution/SKILL.md), [native-bme-execution](skills/execution/general-execution/scientific-analysis/native-bme-execution/SKILL.md)

**Optional Palmetto profiles:** [palmetto-ensemble-controls](skills/sites/palmetto/palmetto/scientific-analysis/palmetto-ensemble-controls/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Review a supplied SAXS fit | [saxs-fit-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/scattering/saxs-fit-review/SKILL.md), [observable-fit-review-execution](skills/execution/scientific-workflows/scientific-analysis/observable-fit-review-execution/SKILL.md) |
| Refine existing ensemble weights after forward-model pairing | [experimental-ensemble-backcalculation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/ensembles/experimental-ensemble-backcalculation/SKILL.md), [bayesian-ensemble-refinement](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/05-interpret-results/bayesian-ensemble-refinement/SKILL.md), [native-bme-execution](skills/execution/general-execution/scientific-analysis/native-bme-execution/SKILL.md) |

**Handoff evidence:** Observation/sample/frame identity, units, uncertainties, forward model and prior; Fit versus validation roles, paired arrays and model/weight diagnostics.

**Boundary:** SAXS supplied-fit review and BME optimization are different operations. The Palmetto profile covers bounded ensemble controls and does not qualify an optimizer or experimental model.

[Back to workflow choices](#workflow-maps)

<a id="predict-or-review-structure"></a>
## Choose and review a structure-prediction task

A structure request needs task selection, input identity and sample-matched confidence review.

**Scientific choices:** [structure-generation-task-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/intake/structure-generation-task-intake/SKILL.md), [alphafold3-input-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/inputs/alphafold3-input-review/SKILL.md), [alphafold3-prediction-workflow](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/predictors/alphafold3-prediction-workflow/SKILL.md), [structure-confidence-pairing](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/confidence/structure-confidence-pairing/SKILL.md)

**Portable execution, when needed:** [structure-runtime-and-parameter-provenance](skills/execution/shared/model-runtimes/structure-runtime-and-parameter-provenance/SKILL.md)

**Optional Palmetto profiles:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

| Choose this branch when | Read |
| --- | --- |
| Identify the requested object and generation stage first | [structure-generation-task-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/intake/structure-generation-task-intake/SKILL.md) |
| AlphaFold3 is the selected compatible predictor | [alphafold3-input-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/inputs/alphafold3-input-review/SKILL.md), [alphafold3-prediction-workflow](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/predictors/alphafold3-prediction-workflow/SKILL.md) |
| Review existing predicted samples | [structure-confidence-pairing](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/structure-prediction/confidence/structure-confidence-pairing/SKILL.md) |

**Handoff evidence:** Sequence/composition/chemistry and requested output; Compatible source/checkpoint/input assets and same-sample coordinate/confidence pairing.

**Boundary:** AlphaFold3 is an example selected branch, not a default for every input. Use the full catalog for other predictors; no dedicated predictor site profile is implied.

[Back to workflow choices](#workflow-maps)

<a id="design-backbone-and-sequence"></a>
## Carry a protein design through its identity handoffs

A new backbone or sequence is requested with fixed motifs/scaffold/context.

**Scientific choices:** [backbone-sequence-design-handoff](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/sequence-design/backbone-sequence-design-handoff/SKILL.md), [rfdiffusion-backbone-design](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/diffusion-and-generation/rfdiffusion-backbone-design/SKILL.md), [ligandmpnn-sequence-design](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/sequence-design/ligandmpnn-sequence-design/SKILL.md), [backbone-sequence-constraint-validation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/sequence-design/backbone-sequence-constraint-validation/SKILL.md)

**Portable execution, when needed:** [structure-runtime-and-parameter-provenance](skills/execution/shared/model-runtimes/structure-runtime-and-parameter-provenance/SKILL.md)

**Optional Palmetto profiles:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

| Choose this branch when | Read |
| --- | --- |
| Generate a backbone when required by the task | [rfdiffusion-backbone-design](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/diffusion-and-generation/rfdiffusion-backbone-design/SKILL.md) |
| Choose LigandMPNN only for its compatible context/model branch | [ligandmpnn-sequence-design](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/sequence-design/ligandmpnn-sequence-design/SKILL.md) |
| Validate retained identities and constraints | [backbone-sequence-design-handoff](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/sequence-design/backbone-sequence-design-handoff/SKILL.md), [backbone-sequence-constraint-validation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/sequence-design/backbone-sequence-constraint-validation/SKILL.md) |

**Handoff evidence:** Fixed-site/motif, residue/atom and chemical-context mappings; Backbone/sequence identities, stage selection and independent validation requirements.

**Boundary:** Composition of existing design contracts, not a qualified end-to-end runtime. Constraint satisfaction and refolding are not experimental function.

[Back to workflow choices](#workflow-maps)

<a id="review-docking-artifacts"></a>
## Prepare or review docking evidence

The question concerns a supplied receptor/ligand pose, docking result or screening comparison.

**Scientific choices:** [docking-evidence-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/docking-and-screening/intake/docking-evidence-review/SKILL.md), [vina-receptor-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/docking-and-screening/preparation/vina-receptor-intake/SKILL.md), [small-molecule-pose-qa](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/docking-and-screening/pose-validation/small-molecule-pose-qa/SKILL.md), [virtual-screening-benchmark](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/docking-and-screening/screening/virtual-screening-benchmark/SKILL.md)

**Portable execution, when needed:** [generated-ligand-artifact-intake](skills/execution/general-execution/drug-discovery/generated-ligand-artifact-intake/SKILL.md)

**Optional Palmetto profiles:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

| Choose this branch when | Read |
| --- | --- |
| Receptor intake for a compatible Vina task | [vina-receptor-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/docking-and-screening/preparation/vina-receptor-intake/SKILL.md) |
| Existing pose identity/frame review | [small-molecule-pose-qa](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/docking-and-screening/pose-validation/small-molecule-pose-qa/SKILL.md), [generated-ligand-artifact-intake](skills/execution/general-execution/drug-discovery/generated-ligand-artifact-intake/SKILL.md) |
| A labeled screening comparison is actually requested | [virtual-screening-benchmark](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/docking-and-screening/screening/virtual-screening-benchmark/SKILL.md) |

**Handoff evidence:** Chemical graph/stereochemistry, receptor state, atom map and coordinate frame; Raw/processed stage and rank identity, comparison labels and failure denominator.

**Boundary:** Generated-artifact intake organizes supplied artifacts; it is not a docking executor. Pose, screening and affinity questions remain distinct.

[Back to workflow choices](#workflow-maps)

<a id="review-antibody-workflow"></a>
## Map antibody domains and review structural evidence

Antibody/nanobody sequences, numbering and structures require domain/chain mapping.

**Scientific choices:** [antibody-numbering-domain-mapping](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/antibodies/antibody-numbering-domain-mapping/SKILL.md), [antibody-structure-uncertainty-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/antibodies/antibody-structure-uncertainty-review/SKILL.md), [antibody-antigen-interface-audit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/antibodies/antibody-antigen-interface-audit/SKILL.md)

**Portable execution, when needed:** [antibody-workflow-execution](skills/execution/general-execution/protein-models/antibody-workflow-execution/SKILL.md)

**Optional Palmetto profiles:** [palmetto-antibody-workflow](skills/sites/palmetto/palmetto/protein-models/palmetto-antibody-workflow/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Resolve numbering/domain and query boundaries | [antibody-numbering-domain-mapping](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/antibodies/antibody-numbering-domain-mapping/SKILL.md) |
| Inspect structure uncertainty or a claimed interface | [antibody-structure-uncertainty-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/antibodies/antibody-structure-uncertainty-review/SKILL.md), [antibody-antigen-interface-audit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-design/antibodies/antibody-antigen-interface-audit/SKILL.md) |

**Handoff evidence:** Original sequence, domain/chain pairing and numbering scheme; Observed residue maps, selected structural artifacts and qualified checks.

**Boundary:** The execution contract distinguishes native parsing from synthetic numbering controls; it does not bundle or qualify numbering/inference engines.

[Back to workflow choices](#workflow-maps)

<a id="extract-protein-model-features"></a>
## Select and audit protein-model representations

Embeddings or residue features are requested from a compatible cached protein model.

**Scientific choices:** [protein-model-selection](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/foundations/protein-model-selection/SKILL.md), [plm-representation-contracts](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/representations/plm-representation-contracts/SKILL.md), [residue-embedding-handoff](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/representations/residue-embedding-handoff/SKILL.md)

**Portable execution, when needed:** [plm-offline-runtime-reuse](skills/execution/shared/model-runtimes/plm-offline-runtime-reuse/SKILL.md)

**Optional Palmetto profiles:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

| Choose this branch when | Read |
| --- | --- |
| Choose model/objective and output representation | [protein-model-selection](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/foundations/protein-model-selection/SKILL.md), [plm-representation-contracts](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/representations/plm-representation-contracts/SKILL.md) |
| Hand residue features to another task | [residue-embedding-handoff](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/representations/residue-embedding-handoff/SKILL.md) |

**Handoff evidence:** Checkpoint/tokenizer/code/input/layer/pooling identity; Special-token/residue maps, saved arrays and independent output readback.

**Boundary:** Offline asset reuse is conditional on actual compatible cached assets; it grants no new download and does not establish biological accuracy.

[Back to workflow choices](#workflow-maps)

<a id="adapt-or-resume-protein-model"></a>
## Adapt or check continuation of a protein model

The request concerns a task head/adapter, protected evaluation roles or continuation state.

**Scientific choices:** [plm-adaptation-design](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/training/plm-adaptation-design/SKILL.md), [protein-benchmark-split-audit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/evaluation/protein-benchmark-split-audit/SKILL.md), [native-plm-training-resume](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/training/native-plm-training-resume/SKILL.md), [plm-task-head-checkpoint-resume](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/training/plm-task-head-checkpoint-resume/SKILL.md)

**Portable execution, when needed:** [execute-native-plm-resume-check](skills/execution/shared/model-runtimes/execute-native-plm-resume-check/SKILL.md), [frozen-label-role-guard](skills/execution/shared/provenance/frozen-label-role-guard/SKILL.md)

**Optional Palmetto profiles:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

| Choose this branch when | Read |
| --- | --- |
| Specify adaptation and evaluation roles before fitting | [plm-adaptation-design](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/training/plm-adaptation-design/SKILL.md), [protein-benchmark-split-audit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/evaluation/protein-benchmark-split-audit/SKILL.md), [frozen-label-role-guard](skills/execution/shared/provenance/frozen-label-role-guard/SKILL.md) |
| Check a matched continuation boundary | [native-plm-training-resume](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/training/native-plm-training-resume/SKILL.md), [plm-task-head-checkpoint-resume](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/training/plm-task-head-checkpoint-resume/SKILL.md), [execute-native-plm-resume-check](skills/execution/shared/model-runtimes/execute-native-plm-resume-check/SKILL.md) |

**Handoff evidence:** Task/label/split definition and ordered input identities; Model/optimizer/scheduler/scaler/RNG state, boundary steps and matched comparison outputs.

**Boundary:** Continuation controls qualify the named state contract, not a new trained model or protected-test performance; no training driver or weights are bundled.

[Back to workflow choices](#workflow-maps)

<a id="curate-or-model-enzyme-kinetics"></a>
## Curate kinetic evidence or review enzyme prediction

Enzyme measurements, progress curves or learned kinetic predictors need a matched endpoint/construct contract.

**Scientific choices:** [curate-enzyme-kinetic-parameters](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/enzyme-data/curate-enzyme-kinetic-parameters/SKILL.md), [enzyme-kinetics-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/kinetics/enzyme-kinetics-review/SKILL.md), [kinetic-parameter-inference-identifiability](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/kinetics/kinetic-parameter-inference-identifiability/SKILL.md), [enzyme-substrate-prediction-benchmark](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/evaluation/enzyme-substrate-prediction-benchmark/SKILL.md)

**Portable execution, when needed:** [enzyme-learning-and-inference-execution](skills/execution/general-execution/protein-models/enzyme-learning-and-inference-execution/SKILL.md)

**Optional Palmetto profiles:** [palmetto-enzyme-learning-profile](skills/sites/palmetto/palmetto/protein-models/palmetto-enzyme-learning-profile/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Measurement/rate-model review | [curate-enzyme-kinetic-parameters](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/enzyme-data/curate-enzyme-kinetic-parameters/SKILL.md), [enzyme-kinetics-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/kinetics/enzyme-kinetics-review/SKILL.md), [kinetic-parameter-inference-identifiability](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/kinetics/kinetic-parameter-inference-identifiability/SKILL.md) |
| A learned parameter predictor is requested | [enzyme-substrate-prediction-benchmark](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/protein-language-models/evaluation/enzyme-substrate-prediction-benchmark/SKILL.md) |

**Handoff evidence:** Assayed and predictor-input constructs, substrate, endpoint, units and conditions; Raw observations/fit or prediction identity, identifiability limits and evaluation roles.

**Boundary:** Measured kinetic inference and learned predictions are separate branches; synthetic/ODE/runtime controls are not experimental or model validation.

[Back to workflow choices](#workflow-maps)

<a id="bulk-rnaseq-handoff"></a>
## Carry bulk RNA-seq from input audit to a declared comparison

Bulk read/count/quantification inputs must be connected to a defensible design and selected downstream fit.

**Scientific choices:** [bulk-rnaseq-identity-model-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-identity-model-intake/SKILL.md), [bulk-rnaseq-reference-compatibility](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-reference-compatibility/SKILL.md), [bulk-rnaseq-transcript-aware-import](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-transcript-aware-import/SKILL.md), [bulk-rnaseq-differential-expression](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-differential-expression/SKILL.md)

**Portable execution, when needed:** [bulk-rnaseq-reproducible-execution](skills/execution/general-execution/transcriptomics/bulk-rnaseq-reproducible-execution/SKILL.md), [execute-bulk-rnaseq-transcript-aware-import](skills/execution/general-execution/transcriptomics/execute-bulk-rnaseq-transcript-aware-import/SKILL.md), [bulk-rnaseq-de-execution](skills/execution/general-execution/transcriptomics/bulk-rnaseq-de-execution/SKILL.md)

**Optional Palmetto profiles:** [palmetto-bulk-rnaseq-cpu](skills/sites/palmetto/palmetto/transcriptomics/palmetto-bulk-rnaseq-cpu/SKILL.md), [palmetto-bulk-rnaseq-transcript-aware-import](skills/sites/palmetto/palmetto/transcriptomics/palmetto-bulk-rnaseq-transcript-aware-import/SKILL.md), [palmetto-bulk-rnaseq-de](skills/sites/palmetto/palmetto/transcriptomics/palmetto-bulk-rnaseq-de/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Starting from reads/reference preparation | [bulk-rnaseq-reference-compatibility](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-reference-compatibility/SKILL.md), [bulk-rnaseq-reproducible-execution](skills/execution/general-execution/transcriptomics/bulk-rnaseq-reproducible-execution/SKILL.md), [palmetto-bulk-rnaseq-cpu](skills/sites/palmetto/palmetto/transcriptomics/palmetto-bulk-rnaseq-cpu/SKILL.md) |
| Starting from compatible transcript quantifications | [bulk-rnaseq-transcript-aware-import](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-transcript-aware-import/SKILL.md), [execute-bulk-rnaseq-transcript-aware-import](skills/execution/general-execution/transcriptomics/execute-bulk-rnaseq-transcript-aware-import/SKILL.md), [palmetto-bulk-rnaseq-transcript-aware-import](skills/sites/palmetto/palmetto/transcriptomics/palmetto-bulk-rnaseq-transcript-aware-import/SKILL.md) |
| Starting from an eligible count/design handoff | [bulk-rnaseq-identity-model-intake](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-identity-model-intake/SKILL.md), [bulk-rnaseq-differential-expression](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/bulk-rna-seq/bulk-rnaseq-differential-expression/SKILL.md), [bulk-rnaseq-de-execution](skills/execution/general-execution/transcriptomics/bulk-rnaseq-de-execution/SKILL.md), [palmetto-bulk-rnaseq-de](skills/sites/palmetto/palmetto/transcriptomics/palmetto-bulk-rnaseq-de/SKILL.md) |

**Handoff evidence:** Sample/library/reference and feature identities; count/abundance/offset representation; Frozen design/contrast, native output identities, missingness and actual checks.

**Boundary:** Enter at the stage matching supplied artifacts; do not rerun quantification to audit existing counts. Listed site profiles retain their own native/tool boundaries.

[Back to workflow choices](#workflow-maps)

<a id="single-cell-input-and-representation"></a>
## Audit single-cell counts, correction and representations

Single-cell inputs need capture/feature/donor identity and a representation appropriate to the next question.

**Scientific choices:** [single-cell-intake-provenance](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-intake-provenance/SKILL.md), [single-cell-cell-calling-qc](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-cell-calling-qc/SKILL.md), [single-cell-soupx-ambient-correction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-soupx-ambient-correction/SKILL.md), [single-cell-normalization-clustering](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-normalization-clustering/SKILL.md), [single-cell-real-batch-integration](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-real-batch-integration/SKILL.md)

**Portable execution, when needed:** [single-cell-qc-execution](skills/execution/general-execution/transcriptomics/single-cell-qc-execution/SKILL.md), [execute-soupx-ambient-correction](skills/execution/general-execution/transcriptomics/execute-soupx-ambient-correction/SKILL.md), [single-cell-representation-execution](skills/execution/general-execution/transcriptomics/single-cell-representation-execution/SKILL.md), [execute-single-cell-real-batch-integration](skills/execution/general-execution/transcriptomics/execute-single-cell-real-batch-integration/SKILL.md)

**Optional Palmetto profiles:** [palmetto-single-cell-qc](skills/sites/palmetto/palmetto/transcriptomics/palmetto-single-cell-qc/SKILL.md), [palmetto-soupx-ambient-correction](skills/sites/palmetto/palmetto/transcriptomics/palmetto-soupx-ambient-correction/SKILL.md), [palmetto-single-cell-representation](skills/sites/palmetto/palmetto/transcriptomics/palmetto-single-cell-representation/SKILL.md), [palmetto-single-cell-real-batch-integration](skills/sites/palmetto/palmetto/transcriptomics/palmetto-single-cell-real-batch-integration/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| QC and representation without optional correction | [single-cell-intake-provenance](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-intake-provenance/SKILL.md), [single-cell-cell-calling-qc](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-cell-calling-qc/SKILL.md), [single-cell-normalization-clustering](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-normalization-clustering/SKILL.md), [single-cell-qc-execution](skills/execution/general-execution/transcriptomics/single-cell-qc-execution/SKILL.md), [single-cell-representation-execution](skills/execution/general-execution/transcriptomics/single-cell-representation-execution/SKILL.md) |
| Ambient correction is justified and suitable raw droplets exist | [single-cell-soupx-ambient-correction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-soupx-ambient-correction/SKILL.md), [execute-soupx-ambient-correction](skills/execution/general-execution/transcriptomics/execute-soupx-ambient-correction/SKILL.md), [palmetto-soupx-ambient-correction](skills/sites/palmetto/palmetto/transcriptomics/palmetto-soupx-ambient-correction/SKILL.md) |
| Batch integration is justified | [single-cell-real-batch-integration](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-real-batch-integration/SKILL.md), [execute-single-cell-real-batch-integration](skills/execution/general-execution/transcriptomics/execute-single-cell-real-batch-integration/SKILL.md), [palmetto-single-cell-real-batch-integration](skills/sites/palmetto/palmetto/transcriptomics/palmetto-single-cell-real-batch-integration/SKILL.md) |

**Handoff evidence:** Capture/sample/donor/barcode/feature keys and original count matrix; Preserved raw/corrected/normalized objects, exclusion flags, source-row maps and correction assumptions.

**Boundary:** Correction/integration are optional scientific decisions, not universal preprocessing. A corrected representation cannot silently replace raw counts.

[Back to workflow choices](#workflow-maps)

<a id="single-cell-replicate-comparison"></a>
## Choose a donor-aware single-cell comparison

The question is within-cell-type expression or graph-neighborhood abundance across independent samples.

**Scientific choices:** [single-cell-pseudobulk-construction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-pseudobulk-construction/SKILL.md), [single-cell-differential-state](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-differential-state/SKILL.md), [single-cell-milo-neighborhood-abundance](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-milo-neighborhood-abundance/SKILL.md)

**Portable execution, when needed:** [single-cell-pseudobulk-execution](skills/execution/general-execution/transcriptomics/single-cell-pseudobulk-execution/SKILL.md), [execute-milo-neighborhood-abundance](skills/execution/general-execution/transcriptomics/execute-milo-neighborhood-abundance/SKILL.md)

**Optional Palmetto profiles:** [palmetto-single-cell-pseudobulk](skills/sites/palmetto/palmetto/transcriptomics/palmetto-single-cell-pseudobulk/SKILL.md), [palmetto-milo-neighborhood-abundance](skills/sites/palmetto/palmetto/transcriptomics/palmetto-milo-neighborhood-abundance/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Within-cell-type expression comparison | [single-cell-pseudobulk-construction](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-pseudobulk-construction/SKILL.md), [single-cell-differential-state](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-differential-state/SKILL.md), [single-cell-pseudobulk-execution](skills/execution/general-execution/transcriptomics/single-cell-pseudobulk-execution/SKILL.md), [palmetto-single-cell-pseudobulk](skills/sites/palmetto/palmetto/transcriptomics/palmetto-single-cell-pseudobulk/SKILL.md) |
| Graph-neighborhood abundance comparison | [single-cell-milo-neighborhood-abundance](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/transcriptomics/single-cell/single-cell-milo-neighborhood-abundance/SKILL.md), [execute-milo-neighborhood-abundance](skills/execution/general-execution/transcriptomics/execute-milo-neighborhood-abundance/SKILL.md), [palmetto-milo-neighborhood-abundance](skills/sites/palmetto/palmetto/transcriptomics/palmetto-milo-neighborhood-abundance/SKILL.md) |

**Handoff evidence:** Independent sample/donor identities, design/contrast and count representation; Keyed aggregate/neighborhood matrices, actual exposure definitions and fit/diagnostic identities.

**Boundary:** Pseudobulk expression and neighborhood abundance answer different questions; choose the branch before its fitting/exposure contract.

[Back to workflow choices](#workflow-maps)

<a id="rna-format-structure-or-embedding"></a>
## Choose RNA format, secondary-structure or embedding work

The task concerns supplied RNA representations, a thermodynamic ensemble or RNA-FM features.

**Scientific choices:** [rna-omics-file-interoperability](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/formats-and-mapping/rna-omics-file-interoperability/SKILL.md), [rna-structural-format-curation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/formats-and-mapping/rna-structural-format-curation/SKILL.md), [rna-secondary-structure-ensemble-computation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/secondary-structure/rna-secondary-structure-ensemble-computation/SKILL.md), [rnafm-sequence-embeddings](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/language-models/rnafm-sequence-embeddings/SKILL.md)

**Portable execution, when needed:** [execute-rna-foundation-formats](skills/execution/general-execution/rna-computation/execute-rna-foundation-formats/SKILL.md), [execute-rna-secondary-structure-ensemble](skills/execution/general-execution/rna-computation/execute-rna-secondary-structure-ensemble/SKILL.md), [execute-rnafm-sequence-embeddings](skills/execution/general-execution/rna-computation/execute-rnafm-sequence-embeddings/SKILL.md)

**Optional Palmetto profiles:** [palmetto-rna-foundation-formats](skills/sites/palmetto/palmetto/rna-computation/palmetto-rna-foundation-formats/SKILL.md), [palmetto-rna-secondary-structure-ensemble](skills/sites/palmetto/palmetto/rna-computation/palmetto-rna-secondary-structure-ensemble/SKILL.md), [palmetto-rnafm-sequence-embeddings](skills/sites/palmetto/palmetto/rna-computation/palmetto-rnafm-sequence-embeddings/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Inspect supplied formats and biological identity | [rna-omics-file-interoperability](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/formats-and-mapping/rna-omics-file-interoperability/SKILL.md), [rna-structural-format-curation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/formats-and-mapping/rna-structural-format-curation/SKILL.md), [execute-rna-foundation-formats](skills/execution/general-execution/rna-computation/execute-rna-foundation-formats/SKILL.md), [palmetto-rna-foundation-formats](skills/sites/palmetto/palmetto/rna-computation/palmetto-rna-foundation-formats/SKILL.md) |
| Compute a selected thermodynamic ensemble | [rna-secondary-structure-ensemble-computation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/secondary-structure/rna-secondary-structure-ensemble-computation/SKILL.md), [execute-rna-secondary-structure-ensemble](skills/execution/general-execution/rna-computation/execute-rna-secondary-structure-ensemble/SKILL.md), [palmetto-rna-secondary-structure-ensemble](skills/sites/palmetto/palmetto/rna-computation/palmetto-rna-secondary-structure-ensemble/SKILL.md) |
| Export RNA-FM features | [rnafm-sequence-embeddings](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/rna-computation/language-models/rnafm-sequence-embeddings/SKILL.md), [execute-rnafm-sequence-embeddings](skills/execution/general-execution/rna-computation/execute-rnafm-sequence-embeddings/SKILL.md), [palmetto-rnafm-sequence-embeddings](skills/sites/palmetto/palmetto/rna-computation/palmetto-rnafm-sequence-embeddings/SKILL.md) |

**Handoff evidence:** Sequence/polymer/format/axis identity and selected model/parameter settings; Native arrays with units/indexing, saved-object readback and represented residue map.

**Boundary:** These are alternative task branches. An embedding is not a thermodynamic secondary-structure calculation; site profiles remain optional.

[Back to workflow choices](#workflow-maps)

<a id="review-assays-and-lead-evidence"></a>
## Assemble assay and ADMET evidence for a research decision

Compound-level observations need comparable endpoints, identities and transparent missingness.

**Scientific choices:** [bioactivity-record-curation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/assays/bioactivity-record-curation/SKILL.md), [concentration-response-fit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/assays/concentration-response-fit/SKILL.md), [selectivity-panel-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/assays/selectivity-panel-review/SKILL.md), [metabolism-and-safety-triage](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/admet-and-pk/metabolism-and-safety-triage/SKILL.md), [lead-series-prioritization](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/lead-optimization/lead-series-prioritization/SKILL.md)

**Portable execution, when needed:** [compound-priority-table-intake](skills/execution/general-execution/drug-discovery/compound-priority-table-intake/SKILL.md), [admet-liability-evidence-intake](skills/execution/general-execution/drug-discovery/admet-liability-evidence-intake/SKILL.md)

**Optional Palmetto profiles:** No dedicated entry selected; use an applicable runtime/site contract only when needed.

| Choose this branch when | Read |
| --- | --- |
| Potency/selectivity evidence is supplied | [bioactivity-record-curation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/assays/bioactivity-record-curation/SKILL.md), [concentration-response-fit](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/assays/concentration-response-fit/SKILL.md), [selectivity-panel-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/assays/selectivity-panel-review/SKILL.md), [compound-priority-table-intake](skills/execution/general-execution/drug-discovery/compound-priority-table-intake/SKILL.md) |
| Metabolism/safety endpoints are supplied | [metabolism-and-safety-triage](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/admet-and-pk/metabolism-and-safety-triage/SKILL.md), [admet-liability-evidence-intake](skills/execution/general-execution/drug-discovery/admet-liability-evidence-intake/SKILL.md) |
| A lead-series comparison is requested after context checks | [lead-series-prioritization](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/lead-optimization/lead-series-prioritization/SKILL.md) |

**Handoff evidence:** Chemical-state/sample identity, assay conditions, endpoint/relation/value/unit and lineage; Long-form observations, conflict/missingness tables and supported comparison criteria.

**Boundary:** Intake does not fit a predictor or rank compounds automatically; scientific comparisons require the selected endpoint/context contract.

[Back to workflow choices](#workflow-maps)

<a id="review-target-engagement-or-proximity"></a>
## Review target engagement and induced proximity

Thermal/chemoproteomic measurements or ternary/degradation artifacts need endpoint-specific interpretation.

**Scientific choices:** [thermal-proteome-target-engagement](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/target-engagement/thermal-proteome-target-engagement/SKILL.md), [competitive-chemoproteomics-analysis](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/target-engagement/competitive-chemoproteomics-analysis/SKILL.md), [induced-proximity-evidence-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/induced-proximity/induced-proximity-evidence-review/SKILL.md)

**Portable execution, when needed:** [target-engagement-analysis-execution](skills/execution/general-execution/scientific-analysis/target-engagement-analysis-execution/SKILL.md), [ternary-complex-evidence-intake](skills/execution/general-execution/chemical-analysis/ternary-complex-evidence-intake/SKILL.md)

**Optional Palmetto profiles:** [palmetto-target-engagement-profile](skills/sites/palmetto/palmetto/scientific-analysis/palmetto-target-engagement-profile/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Thermal or chemoproteomic analysis requested | [thermal-proteome-target-engagement](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/target-engagement/thermal-proteome-target-engagement/SKILL.md), [competitive-chemoproteomics-analysis](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/target-engagement/competitive-chemoproteomics-analysis/SKILL.md), [target-engagement-analysis-execution](skills/execution/general-execution/scientific-analysis/target-engagement-analysis-execution/SKILL.md), [palmetto-target-engagement-profile](skills/sites/palmetto/palmetto/scientific-analysis/palmetto-target-engagement-profile/SKILL.md) |
| Ternary model/binding/degradation evidence supplied | [induced-proximity-evidence-review](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/drug-discovery/induced-proximity/induced-proximity-evidence-review/SKILL.md), [ternary-complex-evidence-intake](skills/execution/general-execution/chemical-analysis/ternary-complex-evidence-intake/SKILL.md) |

**Handoff evidence:** Construct/partner/compound and sample/channel identity; Raw-versus-fitted/modeled evidence, source/version, dose/time and control provenance.

**Boundary:** The Palmetto profile is for target-engagement analysis, not a generic PROTAC simulation profile. Mapping or packet checks do not establish native proteomics fitting or mechanism.

[Back to workflow choices](#workflow-maps)

<a id="collect-bounded-source-records"></a>
## Collect a bounded set of scientific source records

Missing documentation or a few public records are explicitly requested before evidence curation.

**Scientific choices:** [database-evidence-integration](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/database-integration/database-evidence-integration/SKILL.md), [compound-identity-crosswalk](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/drug-evidence/compound-identity-crosswalk/SKILL.md), [disease-variant-assertion-curation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/variants-and-disease/disease-variant-assertion-curation/SKILL.md)

**Portable execution, when needed:** [database-bounded-public-lookup](skills/execution/general-execution/provenance/database-bounded-public-lookup/SKILL.md), [database-provenance-packaging](skills/execution/general-execution/provenance/database-provenance-packaging/SKILL.md)

**Optional Palmetto profiles:** [palmetto-database-documentation](skills/sites/palmetto/palmetto/provenance/palmetto-database-documentation/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Chemical identifiers/records are the requested subject | [compound-identity-crosswalk](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/drug-evidence/compound-identity-crosswalk/SKILL.md) |
| Condition-specific disease/variant assertions are requested | [disease-variant-assertion-curation](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/variants-and-disease/disease-variant-assertion-curation/SKILL.md) |
| Existing database evidence needs reconciliation | [database-evidence-integration](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/database-integration/database-evidence-integration/SKILL.md) |

**Handoff evidence:** Declared source/query/page/byte/rate budget and actual release/retrieval dates; Source rights, exact record/passage identities, raw/normalized fields and failed/blocked receipts.

**Boundary:** Documentation/few-record collection is not database mirroring. The optional Palmetto profile is documentation collection only; it does not broaden provider or user permissions.

[Back to workflow choices](#workflow-maps)

<a id="bootstrap-agent-and-local-llm"></a>
## Bootstrap CompBio Agent and local LLM serving

Installing CompBio Agent, verifying paired catalogs with `init`/`doctor`, configuring local `llama-server` (CUDA or Apple Silicon Metal) or Ollama/LM Studio/MLX-LM/vLLM, or checking proxy hygiene.

**Scientific choices:** Operational onboarding route only (`scientific_skill_ids: []`).

**Portable execution, when needed:** [compbio-agent-onboarding-and-serving](skills/execution/shared/setup/compbio-agent-onboarding-and-serving/SKILL.md), [environment-isolation-and-packaging-setup](skills/execution/shared/setup/environment-isolation-and-packaging-setup/SKILL.md), [scientific-runtime-readiness](skills/execution/shared/environments/scientific-runtime-readiness/SKILL.md)

**Optional Palmetto profiles:** [palmetto-session-access](skills/sites/palmetto/sites/access/palmetto-session-access/SKILL.md), [palmetto-slurm-jobs](skills/sites/palmetto/sites/jobs/palmetto-slurm-jobs/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Local workstation or macOS Apple Silicon bootstrap | [compbio-agent-onboarding-and-serving](skills/execution/shared/setup/compbio-agent-onboarding-and-serving/SKILL.md), [environment-isolation-and-packaging-setup](skills/execution/shared/setup/environment-isolation-and-packaging-setup/SKILL.md) |
| HPC Slurm compute-node model serving and preflight | [compbio-agent-onboarding-and-serving](skills/execution/shared/setup/compbio-agent-onboarding-and-serving/SKILL.md), [scientific-runtime-readiness](skills/execution/shared/environments/scientific-runtime-readiness/SKILL.md), [palmetto-slurm-jobs](skills/sites/palmetto/sites/jobs/palmetto-slurm-jobs/SKILL.md) |

**Handoff evidence:** Verified `compbio.local.json` and catalog SHA-256 check from `verify-skills` / `doctor`; reachable loopback `127.0.0.1` OpenAI-compatible server with user-supplied weights.

**Boundary:** Operational onboarding route only. CompBio Agent never executes unattended installs or supplies model weights.

[Back to workflow choices](#workflow-maps)

<a id="provision-scientific-environment"></a>
## Provision isolated scientific environments and navigate software licenses

Drafting reviewable Conda/Mamba/container environment YAMLs for MD, structure prediction, docking, or transcriptomics, running `discover-envs`, or finding official portals and open-source alternatives for licensed tools.

**Scientific choices:** Operational environment setup route (`scientific_skill_ids: []`).

**Portable execution, when needed:** [environment-isolation-and-packaging-setup](skills/execution/shared/setup/environment-isolation-and-packaging-setup/SKILL.md), [md-engines-environment-setup](skills/execution/shared/setup/md-engines-environment-setup/SKILL.md), [structure-prediction-and-plm-weights-setup](skills/execution/shared/setup/structure-prediction-and-plm-weights-setup/SKILL.md), [docking-and-cheminformatics-setup](skills/execution/shared/setup/docking-and-cheminformatics-setup/SKILL.md), [transcriptomics-r-python-setup](skills/execution/shared/setup/transcriptomics-r-python-setup/SKILL.md), [licensed-compbio-software-navigation](skills/execution/shared/setup/licensed-compbio-software-navigation/SKILL.md), [scientific-runtime-capability-contracts](skills/execution/shared/environments/scientific-runtime-capability-contracts/SKILL.md)

**Optional Palmetto profiles:** [palmetto-slurm-jobs](skills/sites/palmetto/sites/jobs/palmetto-slurm-jobs/SKILL.md)

| Choose this branch when | Read |
| --- | --- |
| Molecular dynamics engines (OpenMM, GROMACS, AmberTools, PLUMED, NAMD) | [environment-isolation-and-packaging-setup](skills/execution/shared/setup/environment-isolation-and-packaging-setup/SKILL.md), [md-engines-environment-setup](skills/execution/shared/setup/md-engines-environment-setup/SKILL.md), [scientific-runtime-capability-contracts](skills/execution/shared/environments/scientific-runtime-capability-contracts/SKILL.md) |
| Structure prediction and PLM weight caches | [environment-isolation-and-packaging-setup](skills/execution/shared/setup/environment-isolation-and-packaging-setup/SKILL.md), [structure-prediction-and-plm-weights-setup](skills/execution/shared/setup/structure-prediction-and-plm-weights-setup/SKILL.md) |
| Docking and cheminformatics (RDKit, Meeko, AutoDock Vina, GNINA) | [environment-isolation-and-packaging-setup](skills/execution/shared/setup/environment-isolation-and-packaging-setup/SKILL.md), [docking-and-cheminformatics-setup](skills/execution/shared/setup/docking-and-cheminformatics-setup/SKILL.md) |
| Transcriptomics Python (Scanpy/Salmon) and R/Bioconductor (DESeq2/edgeR) | [environment-isolation-and-packaging-setup](skills/execution/shared/setup/environment-isolation-and-packaging-setup/SKILL.md), [transcriptomics-r-python-setup](skills/execution/shared/setup/transcriptomics-r-python-setup/SKILL.md) |
| Commercial, academic-licensed, or EULA-gated software navigation | [licensed-compbio-software-navigation](skills/execution/shared/setup/licensed-compbio-software-navigation/SKILL.md) |

**Handoff evidence:** Reviewable environment YAML or container build definition written to workspace; post-install backend verification on target host (compute node for GPU tools).

**Boundary:** Operational environment setup route. Users review and run setup commands themselves and obtain licensed tools or gated weights directly from official upstream portals.

[Back to workflow choices](#workflow-maps)
