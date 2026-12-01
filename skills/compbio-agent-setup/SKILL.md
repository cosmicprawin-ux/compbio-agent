---
name: compbio-agent-setup
description: Configure or troubleshoot CompBio Agent's scientific and operational catalog pins, local Gemma endpoint, and local, generic Slurm, or Clemson Palmetto profile. Use when setting up the compbio-agent CLI or resolving a catalog mismatch.
---

# Set up CompBio Agent

1. Identify the CompBio Skills checkout and the scientific digest expected by the selected Agent configuration. The Agent supplies a separately pinned operational catalog by default. See the [skills guide](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/skills.md) for both catalog locations. Resolve relative config paths from the JSON file's directory.
2. Run `compbio-agent verify-skills --skills-root SKILLS_ROOT --sha256 SCIENTIFIC_SHA` to check the companion scientific catalog and the bundled operational catalog. Check the verification result for each catalog. If either pin differs, check the release and configured path before changing any digest.
3. Select the configuration that matches the environment. The [local example](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/examples/config/local.example.json) uses a mock scheduler. The [generic Slurm example](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/examples/config/slurm.example.json) connects to an existing Slurm environment. The [Palmetto example](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/examples/config/palmetto.example.json) also enables the site skill layer. Site values come from the operator's current allocation and configuration.
4. For an offline check, run `compbio-agent demo`. For model-backed chat, follow the [local model setup](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/setup.md) and use the operator's stock Gemma endpoint. Retrieval and controller checks can use `model.kind` set to `none`.

Report the checked catalogs and selected mode. The demo checks the controller with a scripted model and mock scheduler. Follow the [Slurm guide](https://github.com/cosmicprawin-ux/compbio-agent/blob/main/docs/slurm.md) for a native smoke plan.
