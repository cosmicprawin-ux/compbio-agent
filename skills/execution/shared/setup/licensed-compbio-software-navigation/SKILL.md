---
name: licensed-compbio-software-navigation
description: "Navigate commercial, academic-licensed, and EULA-gated computational biology software (Amber pmemd, NAMD, VMD, Rosetta, PyRosetta, Schrodinger, Maestro, MOE, Gaussian, ORCA, MODELLER, AlphaFold 3) via official portals and open-source alternatives."
---

# Licensed Computational Biology Software Navigation

## Strict Legal and Security Policy

- CompBio Agent never supplies, hosts, or redistributes commercial binaries, EULA-gated model weights, academic license files, or registration keys.
- Never paste or store license keys (`KEY_MODELLER`, `SCHRODINGER_LICENSE`, `api_key`, `token`, `secret`, `password`, `license_key`) in CompBio Agent configs, `environments.json`, or tracked workspace scripts.
- Users obtain licensed software and gated weights directly from official upstream vendors or academic portals under upstream license terms, or load an authorized institutional HPC module (`module avail`).

## Official Upstream Portals and Open-Source Equivalents

| Licensed / EULA-gated tool | Official upstream portal | Practical open-source alternative |
| --- | --- | --- |
| Amber (`pmemd` / `pmemd.cuda`) | `https://ambermd.org/GetAmber.php` | OpenMM, GROMACS, AmberTools (`conda-forge`) |
| NAMD / VMD | `https://www.ks.uiuc.edu/Development/Download/` | OpenMM / GROMACS (MD); Open-Source PyMOL, ChimeraX, Mol* (viz) |
| Rosetta / PyRosetta | `https://rosettacommons.org/software/licensing-faq/` | RFdiffusion, LigandMPNN, ProteinMPNN, OpenMM, FoldX-free workflows |
| Schrodinger Suite / Maestro / Glide | `https://www.schrodinger.com/` | AutoDock Vina + Meeko + GNINA + RDKit + OpenMM + PoseBusters |
| MOE (Chemical Computing Group) | `https://www.chemcomp.com/` | RDKit + OpenBabel + PROPKA + OpenMM + ChimeraX |
| MODELLER | `https://salilab.org/modeller/registration.html` | Boltz-2, Chai-1, ColabFold, ESMFold |
| AlphaFold 3 weights | Official Google DeepMind GitHub repo & academic weights request form | Boltz-2, Chai-1, ColabFold (check per-release license terms) |
| Gaussian / ORCA | `https://gaussian.com/` and `https://orcaforum.kofo.mpg.de/` | Psi4, PySCF, xTB (`conda-forge`) |

## Workflow When a User Requests a Licensed Tool

1. Check `list_environments` or suggest `module avail` on HPC to see if an institutional installation is already available.
2. Point directly to the official upstream registration or licensing portal (never unofficial mirrors).
3. Offer a complete open-source equivalent workflow and draft a reviewable `environment.yml` or starter script via `write_workspace_file` if the user wants an immediately reproducible open-source path.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/licensed-compbio-software-navigation.md)
