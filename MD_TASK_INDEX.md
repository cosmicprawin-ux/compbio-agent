# Molecular dynamics skills by task

Find the task closest to your question, then choose the scientific skill that matches your inputs and intended result. Add portable execution guidance when running a tool, auditing an attempt, or handing off artifacts. Add the Palmetto profile when the work uses that site. Each skill link opens its cataloged `SKILL.md`, including when the skill appears in several rows.

[Prepare a system](#prepare-a-system) · [Run or resume a simulation](#run-or-resume-a-simulation) · [Analyze trajectories](#analyze-trajectories) · [Estimate thermodynamics or kinetics](#estimate-thermodynamics-or-kinetics) · [Interpret results](#interpret-results) · [Validate and compare](#validate-and-compare) · [Shared execution and Palmetto](#shared-execution-and-palmetto)

The index covers all **74 scientific skills in the MD branch**, with selected links into experimental biophysics, scientific evidence, and visualization. Read across a row for the scientific method, the portable operation, and the optional site guidance. For an interpretation question, the scientific links are usually sufficient. The execution and site columns include shared guidance where a task has no dedicated counterpart.

## Prepare a system

| Task | Scientific skills | General execution, when applicable | Palmetto, when applicable |
| --- | --- | --- | --- |
| Identify the engine and stage from existing files | [MD stage intake][md-stage-intake] | [Stage evidence reconciliation][stage-evidence-reconciliation] for existing artifacts and attempts | [Result handoff][palmetto-result-handoff] for archived cluster results |
| Build an engine-specific system | [Amber system preparation][amber-system-preparation], [GROMACS system preparation][gromacs-system-preparation], or [NAMD system preparation][namd-system-preparation] | [Runtime readiness][scientific-runtime-readiness] and [run receipts][scientific-run-receipts] for the chosen engine | [Slurm jobs][palmetto-slurm-jobs] for a cluster run |
| Prepare a complete solvated complex with a ligand, cofactor, metal, or nonstandard residue | [Complete-complex parameter compatibility][complete-complex-parameter-compatibility] and [native preparation handoff][complex-preparation-native-handoff]. Add [metal-site intake][metal-site-parameterization-intake], [nonstandard residue parameters][nonstandard-residue-parameterization], or [covalent adduct topology][covalent-adduct-topology-handoff] as needed. | [Complex preparation execution][complex-preparation-execution] | [Complex preparation profile][palmetto-complex-preparation] for bounded CPU checks |
| Orient a membrane protein, build its bilayer, or assess initial relaxation | [Membrane orientation][membrane-protein-orientation-intake], [bilayer construction][membrane-protein-bilayer-construction], and [membrane relaxation][membrane-relaxation-equilibration-review] for their respective stages | [Membrane preparation execution][membrane-protein-preparation-execution] for bounded build and readback checks. Use [job lifecycle][scientific-job-lifecycle] for an authorized relaxation run. | [Membrane preparation profile][palmetto-membrane-preparation-profile] for the preparation checks. Use [Slurm jobs][palmetto-slurm-jobs] for a relaxation run. |
| Build a coarse-grained system or check elastic network modes | [Martini preparation][martini-protein-preparation] for a mapped molecular system, or [elastic network modes][protein-elastic-network-modes] for the normal-mode task | [Runtime readiness][scientific-runtime-readiness] and [run receipts][scientific-run-receipts] | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] for cluster runs |
| Define an Amber QM/MM region | [QM/MM region preparation][amber-qmmm-region-preparation] for region, embedding, and boundary readback | [Runtime capability checks][scientific-runtime-capability-contracts] for the exact engine and operation | [Slurm jobs][palmetto-slurm-jobs] if running a native check on the cluster |

## Run or resume a simulation

| Task | Scientific skills | General execution, when applicable | Palmetto, when applicable |
| --- | --- | --- | --- |
| Minimize, equilibrate, or run production with Amber | [Minimization][amber-minimization], [equilibration][amber-equilibration], [production][amber-production] | [Runtime readiness][scientific-runtime-readiness] and [job lifecycle][scientific-job-lifecycle] | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] |
| Minimize, equilibrate, or run production with GROMACS | [Minimization][gromacs-minimization], [equilibration][gromacs-equilibration], [production][gromacs-production] | [Runtime readiness][scientific-runtime-readiness] and [job lifecycle][scientific-job-lifecycle] | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] |
| Minimize, equilibrate, or run production with NAMD | [Minimization][namd-minimization], [equilibration][namd-equilibration], [production][namd-production] | [Runtime readiness][scientific-runtime-readiness] and [job lifecycle][scientific-job-lifecycle] | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] |
| Resume a run or add time | [MD stage intake][md-stage-intake] if the engine is unclear. Otherwise choose [Amber restart][amber-restart], [GROMACS continuation][gromacs-continuation], [NAMD restart][namd-restart], or [OpenMM restart][openmm-restart]. | [Job recovery and receipts][scientific-job-recovery-receipts] and [stage evidence reconciliation][stage-evidence-reconciliation] | [Slurm jobs][palmetto-slurm-jobs] for scheduler state and [result handoff][palmetto-result-handoff] for attempt artifacts |
| Run or continue an enhanced sampling or pulling protocol | [Constant-force SMD][constant-force-smd], [constant-velocity SMD][constant-velocity-smd], [temperature replica exchange][temperature-replica-exchange], [well-tempered metadynamics][well-tempered-metadynamics], or [GaMD staging and restart][gamd-staging-and-restart] | [Job lifecycle][scientific-job-lifecycle] and [run receipts][scientific-run-receipts]. Add [job recovery][scientific-job-recovery-receipts] for a continuation. | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] |

## Analyze trajectories

| Task | Scientific skills | General execution, when applicable | Palmetto, when applicable |
| --- | --- | --- | --- |
| Check topology, imaging, RMSD, or a sequence of trajectory segments | [Trajectory analysis][trajectory-analysis] and [segment stitching][trajectory-segment-stitching] | [Stage evidence reconciliation][stage-evidence-reconciliation] for artifact identity and [run receipts][scientific-run-receipts] for new analysis outputs | [Result handoff][palmetto-result-handoff] for saved cluster artifacts |
| Measure contacts, hydrogen bonds, water bridges, or secondary structure | [Contact occupancy][trajectory-contact-occupancy], [hydrogen bonds and water bridges][trajectory-hydrogen-bonds-water-bridges], or [secondary structure][trajectory-secondary-structure] | [Runtime readiness][scientific-runtime-readiness] and [run receipts][scientific-run-receipts] for a new calculation | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] for cluster runs |
| Analyze hydration, local solvent structure, or membrane lipids | [Solvent RDF][trajectory-solvent-rdf], [hydration grids][hydration-grid-analysis], [hydration shell observables][hydration-shell-observable-review], or [membrane lipid analysis][membrane-lipid-trajectory-analysis] | [Runtime readiness][scientific-runtime-readiness] and [run receipts][scientific-run-receipts] | [Slurm jobs][palmetto-slurm-jobs] for cluster runs and [result handoff][palmetto-result-handoff] for outputs |
| Analyze collective motion or translational diffusion | [Trajectory PCA][trajectory-pca] or [mean-square displacement and diffusion][trajectory-msd-diffusion-review]. Add [membrane lipid analysis][membrane-lipid-trajectory-analysis] for lipid mobility. | [Runtime readiness][scientific-runtime-readiness] and [run receipts][scientific-run-receipts] | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] for cluster runs |
| Construct or compare residue networks | [Network construction][residue-network-construction] and [network comparison][allosteric-network-comparison]. For a mechanism claim, continue to [Interpret results](#interpret-results). | [Residue network analysis execution][residue-network-analysis-execution] for the mapped network operation | [Allostery analysis profile][palmetto-allostery-analysis] for residue-network CPU analysis of existing trajectories |

## Estimate thermodynamics or kinetics

| Task | Scientific skills | General execution, when applicable | Palmetto, when applicable |
| --- | --- | --- | --- |
| Set up or audit an alchemical binding cycle | [Alchemical setup][alchemical-free-energy-setup], [absolute-binding restraint checks][absolute-binding-restraint-validation], or [relative-binding cycle checks][relative-binding-cycle-validation] | [Runtime readiness][scientific-runtime-readiness] for native work. [Ensemble numerical controls][ensemble-numerical-controls] for matching bounded restraint, overlap, or ledger checks. | [Slurm jobs][palmetto-slurm-jobs] for native jobs. [Ensemble controls][palmetto-ensemble-controls] for the bounded checks. |
| Audit BAR/MBAR, TI, solvation, or nonequilibrium work | [BAR/MBAR audit][free-energy-bar-audit], [Amber TI readback][amber-ti-output-review], [equilibrium solvation review][equilibrium-solvation-free-energy-review], or [nonequilibrium work audit][nonequilibrium-work-batch-audit] | [Run receipts][scientific-run-receipts] for a calculation. [Ensemble numerical controls][ensemble-numerical-controls] when checking supported overlap or thermodynamic arithmetic. | [Result handoff][palmetto-result-handoff] for cluster artifacts. [Ensemble controls][palmetto-ensemble-controls] for the bounded checks. |
| Analyze a PMF or infer membrane permeability | [Umbrella overlap and reweighting][umbrella-overlap-reweighting] for umbrella windows, [well-tempered metadynamics][well-tempered-metadynamics] for its bias history, or [membrane permeation PMF][membrane-permeation-pmf-interpretation] for conditional permeability | [Runtime readiness][scientific-runtime-readiness] for new computation. [Ensemble numerical controls][ensemble-numerical-controls] for matching overlap or bias checks. | [Slurm jobs][palmetto-slurm-jobs] for a cluster run. [Ensemble controls][palmetto-ensemble-controls] for the bounded checks. |
| Estimate endpoint binding energy or review PB/GB energies | [MM/PBSA and MM/GBSA review][endpoint-mmpbsa-mmgbsa-review] for endpoint binding, or [continuum electrostatics review][continuum-electrostatics-energy-review] for partner energies and grids | [Endpoint binding energy execution][endpoint-binding-energy-execution] for the supported versioned MMPBSA workflows. Use [runtime readiness][scientific-runtime-readiness] for a separate PB/GB operation. | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] for cluster work |
| Infer kinetics from trajectories, milestones, or weighted ensembles | [Trajectory kinetics checks][trajectory-kinetics-validation] and [Markov state model validation][markov-state-kinetic-validation] for lagged state data. Choose [milestoning][milestoning-kinetic-inference] for milestone statistics or [weighted-ensemble rates][weighted-ensemble-rate-analysis] for weighted flux and lineage. | [Runtime readiness][scientific-runtime-readiness] for the chosen estimator. [Ensemble numerical controls][ensemble-numerical-controls] for the bounded state-count checks. | [Slurm jobs][palmetto-slurm-jobs] for native jobs. [Ensemble controls][palmetto-ensemble-controls] for the bounded state-count checks. |
| Review a QM/MM reaction path, reaction free energy, or rate | [Reaction QM/MM free-energy validation][reaction-qmmm-free-energy-validation], with [QM/MM region preparation][amber-qmmm-region-preparation] when auditing the underlying Amber region | [Runtime capability checks][scientific-runtime-capability-contracts] and [run receipts][scientific-run-receipts] for the exact operation | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] for cluster work |

## Interpret results

| Task | Scientific skills | General execution, when applicable | Palmetto, when applicable |
| --- | --- | --- | --- |
| Decide what a network change says about allostery | [Allosteric mechanism evidence][allosteric-mechanism-evidence] and [network comparison][allosteric-network-comparison]. Return to [network construction][residue-network-construction] if the graph itself needs checking. | [Residue network analysis execution][residue-network-analysis-execution] only if rebuilding or checking the network numerically | [Allostery analysis profile][palmetto-allostery-analysis] only for the cluster network operation. Existing experimental evidence can be interpreted directly. |
| Compare observables to data or refine ensemble weights | [Experimental ensemble backcalculation][experimental-ensemble-backcalculation], [SAXS fit review][saxs-fit-review] for supplied SAXS data, and [Bayesian ensemble refinement][bayesian-ensemble-refinement] for a reweighting task | [Observable fit review execution][observable-fit-review-execution] for the supplied fit, [native BME execution][native-bme-execution] for a supported optimizer, or [ensemble numerical controls][ensemble-numerical-controls] for bounded checks | [Ensemble controls][palmetto-ensemble-controls] for the matching checks. Use [Slurm jobs][palmetto-slurm-jobs] for an authorized optimizer run with its runtime verified separately. |
| Interpret a generated protein ensemble or compare peptide ensembles across solvents | [Generative ensemble validation][generative-ensemble-validation] or [solvent-dependent peptide ensemble validation][solvent-dependent-peptide-ensemble-validation] | [Peptide method execution][peptide-method-execution] for its bounded peptide artifact controls. Use [runtime capability checks][scientific-runtime-capability-contracts] for other native operations. | [Peptide profile][peptide-palmetto-profile] for those controls. Use [Slurm jobs][palmetto-slurm-jobs] for other cluster runs. |
| Compare a binding free-energy estimate with experiments | [Experiment-matched free-energy benchmarking][experiment-matched-free-energy-benchmarking]. Reuse [relative-binding cycle checks][relative-binding-cycle-validation] if reviewing network estimates. | [Run receipts][scientific-run-receipts] to preserve matched cases, outputs, and every attempt | [Result handoff][palmetto-result-handoff] when retrieving cluster evidence |
| Find archived simulation evidence or prepare a figure from it | [MD archive discovery][md-archive-discovery], [MD protocol evidence][md-protocol-evidence], or [trajectory figure provenance][trajectory-figure-provenance] | [Archived result reuse][archived-scientific-result-reuse] for identified prior artifacts | [Result handoff][palmetto-result-handoff] for cluster artifacts |

## Validate and compare

| Task | Scientific skills | General execution, when applicable | Palmetto, when applicable |
| --- | --- | --- | --- |
| Check sampling, replica uncertainty, or constant-pH state logs | [MD sampling review][md-sampling-review], [replica uncertainty][md-replica-uncertainty], or [Amber constant-pH validation][amber-constant-ph-validation] | [Run receipts][scientific-run-receipts] for input and replica provenance. [Ensemble numerical controls][ensemble-numerical-controls] for matching block-SEM checks. | [Result handoff][palmetto-result-handoff] for saved results. [Ensemble controls][palmetto-ensemble-controls] for the bounded checks. |
| Compare energies, forces, or a simulation backend | [Cross-engine static energies][cross-engine-static-energy-comparison], [force and energy gradients][force-energy-gradient-validation], and [MD backend qualification][md-backend-qualification-review] | [Runtime capability checks][scientific-runtime-capability-contracts] and [run receipts][scientific-run-receipts] for fixed-input native checks | [Slurm jobs][palmetto-slurm-jobs] and [result handoff][palmetto-result-handoff] for cluster checks |
| Profile accelerator performance | [MD accelerator profiling][md-accelerator-profiling] for matched inputs and timing of completed work | [Runtime capability checks][scientific-runtime-capability-contracts] and [run receipts][scientific-run-receipts] | [Slurm jobs][palmetto-slurm-jobs] for allocations and [result handoff][palmetto-result-handoff] for actual timing and resource evidence |

## Shared execution and Palmetto

- Use [runtime readiness][scientific-runtime-readiness] before invoking software and [runtime capability checks][scientific-runtime-capability-contracts] when verifying that a specific operation works in the chosen environment.
- Use [job lifecycle][scientific-job-lifecycle] for an authorized planned run, [job recovery][scientific-job-recovery-receipts] for retries and continuations, and [run receipts][scientific-run-receipts] to tie results to the inputs and attempt.
- Use [Palmetto session access][palmetto-session-access] for remote access, [Slurm jobs][palmetto-slurm-jobs] when scheduling or checking jobs, and [result handoff][palmetto-result-handoff] when bringing outputs back. Apply a specialized profile where the workload matches its scope. Follow the current workspace access and job authorization rules.
- The ensemble controls links cover specific checks such as block uncertainty, declared overlap, or within-segment state counts. Verify the native engine, simulation, estimator, or optimizer independently when the task calls for one.

For the broader library, see the [full skill tree][library-tree], the [workflow maps][library-workflows], and [qualification records][library-qualification].

[absolute-binding-restraint-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/absolute-binding-restraint-validation/SKILL.md
[alchemical-free-energy-setup]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/alchemical-free-energy-setup/SKILL.md
[allosteric-mechanism-evidence]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/05-interpret-results/allosteric-mechanism-evidence/SKILL.md
[allosteric-network-comparison]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/allosteric-network-comparison/SKILL.md
[amber-constant-ph-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/amber-constant-ph-validation/SKILL.md
[amber-equilibration]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/amber-equilibration/SKILL.md
[amber-minimization]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/amber-minimization/SKILL.md
[amber-production]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/amber-production/SKILL.md
[amber-qmmm-region-preparation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/amber-qmmm-region-preparation/SKILL.md
[amber-restart]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/amber-restart/SKILL.md
[amber-system-preparation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/amber-system-preparation/SKILL.md
[amber-ti-output-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/amber-ti-output-review/SKILL.md
[archived-scientific-result-reuse]: skills/execution/shared/provenance/archived-scientific-result-reuse/SKILL.md
[bayesian-ensemble-refinement]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/05-interpret-results/bayesian-ensemble-refinement/SKILL.md
[complete-complex-parameter-compatibility]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/complete-complex-parameter-compatibility/SKILL.md
[complex-preparation-execution]: skills/execution/general-execution/molecular-dynamics/complex-preparation-execution/SKILL.md
[complex-preparation-native-handoff]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/complex-preparation-native-handoff/SKILL.md
[constant-force-smd]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/constant-force-smd/SKILL.md
[constant-velocity-smd]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/constant-velocity-smd/SKILL.md
[continuum-electrostatics-energy-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/continuum-electrostatics-energy-review/SKILL.md
[covalent-adduct-topology-handoff]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/covalent-adduct-topology-handoff/SKILL.md
[cross-engine-static-energy-comparison]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/cross-engine-static-energy-comparison/SKILL.md
[endpoint-binding-energy-execution]: skills/execution/scientific-workflows/molecular-dynamics/endpoint-binding-energy-execution/SKILL.md
[endpoint-mmpbsa-mmgbsa-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/endpoint-mmpbsa-mmgbsa-review/SKILL.md
[ensemble-numerical-controls]: skills/execution/general-execution/scientific-analysis/ensemble-numerical-controls/SKILL.md
[equilibrium-solvation-free-energy-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/equilibrium-solvation-free-energy-review/SKILL.md
[experiment-matched-free-energy-benchmarking]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/05-interpret-results/experiment-matched-free-energy-benchmarking/SKILL.md
[experimental-ensemble-backcalculation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/ensembles/experimental-ensemble-backcalculation/SKILL.md
[force-energy-gradient-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/force-energy-gradient-validation/SKILL.md
[free-energy-bar-audit]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/free-energy-bar-audit/SKILL.md
[gamd-staging-and-restart]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/gamd-staging-and-restart/SKILL.md
[generative-ensemble-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/05-interpret-results/generative-ensemble-validation/SKILL.md
[gromacs-continuation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/gromacs-continuation/SKILL.md
[gromacs-equilibration]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/gromacs-equilibration/SKILL.md
[gromacs-minimization]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/gromacs-minimization/SKILL.md
[gromacs-production]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/gromacs-production/SKILL.md
[gromacs-system-preparation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/gromacs-system-preparation/SKILL.md
[hydration-grid-analysis]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/hydration-grid-analysis/SKILL.md
[hydration-shell-observable-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/hydration-shell-observable-review/SKILL.md
[library-qualification]: skills/QUALIFICATION.md
[library-tree]: skills/TREE.md
[library-workflows]: WORKFLOWS.md
[markov-state-kinetic-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/markov-state-kinetic-validation/SKILL.md
[martini-protein-preparation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/martini-protein-preparation/SKILL.md
[md-accelerator-profiling]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/md-accelerator-profiling/SKILL.md
[md-archive-discovery]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/simulation-and-quantum/md-archive-discovery/SKILL.md
[md-backend-qualification-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/md-backend-qualification-review/SKILL.md
[md-protocol-evidence]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/scientific-evidence/simulation-and-quantum/md-protocol-evidence/SKILL.md
[md-replica-uncertainty]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/md-replica-uncertainty/SKILL.md
[md-sampling-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/06-validate-and-compare/md-sampling-review/SKILL.md
[md-stage-intake]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/md-stage-intake/SKILL.md
[membrane-lipid-trajectory-analysis]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/membrane-lipid-trajectory-analysis/SKILL.md
[membrane-permeation-pmf-interpretation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/membrane-permeation-pmf-interpretation/SKILL.md
[membrane-protein-bilayer-construction]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/membrane-protein-bilayer-construction/SKILL.md
[membrane-protein-orientation-intake]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/membrane-protein-orientation-intake/SKILL.md
[membrane-protein-preparation-execution]: skills/execution/general-execution/molecular-dynamics/membrane-protein-preparation-execution/SKILL.md
[membrane-relaxation-equilibration-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/membrane-relaxation-equilibration-review/SKILL.md
[metal-site-parameterization-intake]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/metal-site-parameterization-intake/SKILL.md
[milestoning-kinetic-inference]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/milestoning-kinetic-inference/SKILL.md
[namd-equilibration]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/namd-equilibration/SKILL.md
[namd-minimization]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/namd-minimization/SKILL.md
[namd-production]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/namd-production/SKILL.md
[namd-restart]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/namd-restart/SKILL.md
[namd-system-preparation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/namd-system-preparation/SKILL.md
[native-bme-execution]: skills/execution/general-execution/scientific-analysis/native-bme-execution/SKILL.md
[nonequilibrium-work-batch-audit]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/nonequilibrium-work-batch-audit/SKILL.md
[nonstandard-residue-parameterization]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/01-prepare-system/nonstandard-residue-parameterization/SKILL.md
[observable-fit-review-execution]: skills/execution/scientific-workflows/scientific-analysis/observable-fit-review-execution/SKILL.md
[openmm-restart]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/openmm-restart/SKILL.md
[palmetto-allostery-analysis]: skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-allostery-analysis/SKILL.md
[palmetto-complex-preparation]: skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-complex-preparation/SKILL.md
[palmetto-ensemble-controls]: skills/sites/palmetto/palmetto/scientific-analysis/palmetto-ensemble-controls/SKILL.md
[palmetto-membrane-preparation-profile]: skills/sites/palmetto/palmetto/molecular-dynamics/palmetto-membrane-preparation-profile/SKILL.md
[palmetto-result-handoff]: skills/sites/palmetto/sites/results/palmetto-result-handoff/SKILL.md
[palmetto-session-access]: skills/sites/palmetto/sites/access/palmetto-session-access/SKILL.md
[palmetto-slurm-jobs]: skills/sites/palmetto/sites/jobs/palmetto-slurm-jobs/SKILL.md
[peptide-method-execution]: skills/execution/general-execution/scientific-analysis/peptide-method-execution/SKILL.md
[peptide-palmetto-profile]: skills/sites/palmetto/palmetto/scientific-analysis/peptide-palmetto-profile/SKILL.md
[protein-elastic-network-modes]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/protein-elastic-network-modes/SKILL.md
[reaction-qmmm-free-energy-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/reaction-qmmm-free-energy-validation/SKILL.md
[relative-binding-cycle-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/relative-binding-cycle-validation/SKILL.md
[residue-network-analysis-execution]: skills/execution/general-execution/molecular-dynamics/residue-network-analysis-execution/SKILL.md
[residue-network-construction]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/residue-network-construction/SKILL.md
[saxs-fit-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/experimental-biophysics/scattering/saxs-fit-review/SKILL.md
[scientific-job-lifecycle]: skills/execution/shared/jobs/scientific-job-lifecycle/SKILL.md
[scientific-job-recovery-receipts]: skills/execution/shared/jobs/scientific-job-recovery-receipts/SKILL.md
[scientific-run-receipts]: skills/execution/shared/provenance/scientific-run-receipts/SKILL.md
[scientific-runtime-capability-contracts]: skills/execution/shared/environments/scientific-runtime-capability-contracts/SKILL.md
[scientific-runtime-readiness]: skills/execution/shared/environments/scientific-runtime-readiness/SKILL.md
[solvent-dependent-peptide-ensemble-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/05-interpret-results/solvent-dependent-peptide-ensemble-validation/SKILL.md
[stage-evidence-reconciliation]: skills/execution/shared/agent-workflows/stage-evidence-reconciliation/SKILL.md
[temperature-replica-exchange]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/temperature-replica-exchange/SKILL.md
[trajectory-analysis]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-analysis/SKILL.md
[trajectory-contact-occupancy]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-contact-occupancy/SKILL.md
[trajectory-figure-provenance]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/visualization/figures/trajectory-figure-provenance/SKILL.md
[trajectory-hydrogen-bonds-water-bridges]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-hydrogen-bonds-water-bridges/SKILL.md
[trajectory-kinetics-validation]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/trajectory-kinetics-validation/SKILL.md
[trajectory-msd-diffusion-review]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-msd-diffusion-review/SKILL.md
[trajectory-pca]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-pca/SKILL.md
[trajectory-secondary-structure]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-secondary-structure/SKILL.md
[trajectory-segment-stitching]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-segment-stitching/SKILL.md
[trajectory-solvent-rdf]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/03-analyze-trajectories/trajectory-solvent-rdf/SKILL.md
[umbrella-overlap-reweighting]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/umbrella-overlap-reweighting/SKILL.md
[weighted-ensemble-rate-analysis]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/weighted-ensemble-rate-analysis/SKILL.md
[well-tempered-metadynamics]: https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/02-run-or-resume/well-tempered-metadynamics/SKILL.md
