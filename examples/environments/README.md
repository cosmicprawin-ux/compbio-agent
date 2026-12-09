# Starter Scientific Environment Templates

Minimal `conda-forge` and `bioconda` environment definitions you can review and create with `micromamba` or `mamba`. CompBio Agent never executes installations automatically; inspect each YAML before creating an environment.

| Template | Stack | Notes |
| --- | --- | --- |
| [openmm-md.yml](openmm-md.yml) | OpenMM, PDBFixer, MDTraj, MDAnalysis | Verify CUDA/OpenCL platform on a target GPU node after creation |
| [docking-chem.yml](docking-chem.yml) | RDKit, AutoDock Vina, Meeko, OpenBabel, PROPKA | Lean CPU stack for ligand/receptor prep and physics docking |
| [structure-qc.yml](structure-qc.yml) | Biopython, Biotite, Gemmi, MDTraj | Lightweight CPU environment for PDB/mmCIF inspection and QC |
| [transcriptomics-py.yml](transcriptomics-py.yml) | Scanpy, AnnData, Leidenalg, Salmon, fastp, MultiQC | Kept separate from R to avoid `libstdc++` and BLAS solver clashes |
| [transcriptomics-r.yml](transcriptomics-r.yml) | R, DESeq2, edgeR, tximport, apeglm, SoupX, miloR | Run with `R_LIBS_USER=""` so home-directory libraries do not shadow Conda |

## Create an Environment

```sh
micromamba create -f examples/environments/openmm-md.yml -y
# or with mamba:
mamba env create -f examples/environments/openmm-md.yml
```

After creating environments, run a safe read-only scan and wire `environments.json` into your CompBio Agent config:

```sh
compbio-agent discover-envs --output environments.json
```

All packages are fetched directly by your package manager from official `conda-forge` and `bioconda` channels under their upstream licenses.
