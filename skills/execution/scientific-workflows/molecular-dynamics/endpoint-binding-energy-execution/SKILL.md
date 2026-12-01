---
name: endpoint-binding-energy-execution
description: "Prepare, run when authorized, and audit version-bound Amber MMPBSA.py or pinned gmx_MMPBSA endpoint workflows with explicit inputs, frame identity, generated writes and output semantics."
---

# Execute or audit an endpoint binding-energy workflow

Start by choosing the requested mode: read-only archive review; configuration generation; native serial calculation; or explicitly supported native parallel calculation. Inspect an existing result without re-running it. `-make-mdins` and output rewriting write files even when no native energy evaluation is requested.

Require the [scientific endpoint decision receipt](https://github.com/cosmicprawin-ux/compbio-skills/blob/main/skills/molecular-dynamics/04-estimate-thermodynamics-or-kinetics/endpoint-mmpbsa-mmgbsa-review/SKILL.md), the input identities and the target program's version-specific interface before running. Amber 2026 manual semantics and gmx_MMPBSA v1.6.3 documentation are separate contracts. Reconcile the actual installed version rather than treating the archived Amber24 evidence as Amber2026 compatibility.

1. Freeze a manifest containing topology/parameter and ordered trajectory hashes, species atom maps/masks, exact frame selection, solvent/entropy choices and intended output names. Record `AMBERHOME`, resolved tool versions and solver dependencies only when observed. Do not infer availability from source documentation.
2. Work in a fresh writable run directory with immutable source inputs referenced or staged under an approved copy policy. Topology preparation, trajectory extraction, generated MDINs, logs, temporary trajectories and result rewriting all produce files. Read-only archives must stay read-only. Reserve space for retained intermediates, especially pairwise decomposition.
3. Use the [public source metadata](../../../../citations/by-skill/endpoint-binding-energy-execution.md). Review generated native inputs and guessed masks before a full run. A configuration-only command is not a native smoke test. No engine was invoked to qualify this documentation.
4. Collect command, environment/version evidence, exit status, stdout/stderr, final statistics, frame-energy CSV, generated inputs and warnings. An exit code or final file alone is insufficient: compare expected versus observed frames, component identities/units and chemical selections. Keep failed intermediates and the first failed native output.
5. For an authorized MPI run, first establish serial correctness for the same inputs and verify the compatible MPI executable/runtime. Amber2026 documents `MMPBSA.py.MPI`; neither its installation nor Palmetto scaling has been demonstrated here. No gmx parallel command is prescribed from an unverified serial CLI source.
6. Report the exact mode and evidence: archive arithmetic/configuration qualification/native completion/scientific interpretation are different outcomes. Return missing dependencies or incompatible flags as unresolved, preserving earlier results rather than overwriting them.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/endpoint-binding-energy-execution.md)
