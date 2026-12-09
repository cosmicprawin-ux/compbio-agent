---
name: structure-prediction-and-plm-weights-setup
description: "Configure isolated Python/PyTorch/JAX environments and read-only local model weight caches for AlphaFold 3, ColabFold, Boltz-2, Chai-1, ESMFold, ESM-2, ESM3, RFdiffusion, and LigandMPNN via official upstream portals."
---

# Structure Prediction and Protein Language Model Setup

## Environment Separation and GPU Compatibility

Keep PyTorch-based models (ESM-2, ESM3, Boltz-2, Chai-1, RFdiffusion, LigandMPNN) and JAX-based models (AlphaFold 3, ColabFold/AlphaFold 2) in separate Conda/Mamba or Apptainer environments to avoid conflicting CUDA, cuDNN, and NumPy ABI pins.

1. Match the PyTorch or JAX CUDA runtime (`cu121`/`cu124`/`cuda12`) to the compute node driver version (`nvidia-smi` inside a GPU allocation).
2. Keep structure QC utilities (`biopython`, `biotite`, `gemmi`, `mdtraj`) in a lightweight CPU environment (`examples/environments/structure-qc.yml`) so preprocessing never consumes GPU hours.
3. Size GPU VRAM honestly before scheduling (for example: ESM-2 650M fits comfortably on 16-24 GB GPUs; large multimers in Boltz-2/Chai-1/AlphaFold 3 benefit from 40-80 GB A100/H100/H200 GPUs).

## Official Upstream Model Weight Portals and Cache Hygiene

Users must download model weights directly from official upstream repositories or model cards under upstream license terms:

| Model family | Official upstream channel | License / access note |
| --- | --- | --- |
| AlphaFold 3 | Official Google DeepMind GitHub repo + DeepMind weights request form | Non-commercial academic terms; weights never redistributed |
| Boltz-2 / Chai-1 / ColabFold / MMseqs2 | Official GitHub repositories and official model releases | Verify license terms per release; check MSA database disk budget |
| ESM-2 / ESMFold / ProtT5 / SaProt | Official Hugging Face model cards and upstream repos | Cache locally and set `HF_HUB_OFFLINE=1` on air-gapped compute nodes |
| ESM3 | Official EvolutionaryScale repository and Hugging Face model card | Open weights vs gated checkpoints follow upstream terms |

Configure read-only cache directories via non-secret environment variables (`HF_HOME`, `HUGGINGFACE_HUB_CACHE`, `TORCH_HOME`, `COLABFOLD_DB`, `ALPHAFOLD_DATA_DIR`) on shared cluster storage rather than home directories with tight quotas.

## Stop Conditions

- Never point users to unofficial third-party file-sharing mirrors for model weights.
- Never store Hugging Face access tokens (`HF_TOKEN`) or API keys inside JSON config files, `environments.json`, or workspace scripts.

[Usage and qualification](../../../../USAGE.md) · [Sources and attribution](../../../../citations/by-skill/structure-prediction-and-plm-weights-setup.md)
