"""Automated retrieval regression suite across all 16 scientific branches, execution, and Palmetto.

Runs deterministically against the sibling CompBio Skills checkout and bundled Agent skills
when available (or COMPBIO_TEST_SKILLS), plus pure synthetic unit checks for BM25/chunking.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from compbio_agent.catalog import SkillCatalog


def _locate_catalog_roots() -> tuple[Path | None, Path | None]:
    agent_repo = Path(__file__).resolve().parents[1]
    agent_skills = agent_repo / "skills"
    env_sci = os.environ.get("COMPBIO_TEST_SKILLS")
    if env_sci:
        sci_root = Path(env_sci).expanduser().resolve()
    else:
        candidate = agent_repo.parent / "compbio-skills"
        sci_root = candidate if (candidate / "catalog.json").is_file() else None
    if sci_root is not None and not (sci_root / "catalog.json").is_file():
        sci_root = None
    ops_root = agent_skills if (agent_skills / "catalog.json").is_file() else None
    return sci_root, ops_root


# (query, expected_any_ids, top_k) — 92 curated queries covering all 16 scientific branches + execution + Palmetto.
RETRIEVAL_CASES: list[tuple[str, set[str], int]] = [
    # --- Molecular Dynamics (19) ---
    ("gmx mdrun -cpi checkpoint continuation", {"gromacs-continuation"}, 1),
    ("How do I safely continue a GROMACS MD run from a checkpoint?", {"gromacs-continuation"}, 2),
    ("GROMACS system preparation solvation and ions", {"gromacs-system-preparation"}, 2),
    ("GROMACS equilibration NVT NPT restraints", {"gromacs-equilibration"}, 2),
    ("Why is my MD simulation exploding with LINCS warnings?", {"gromacs-minimization", "gromacs-equilibration"}, 2),
    ("Amber pmemd production dynamics and restart", {"amber-production", "amber-restart"}, 2),
    ("OpenMM system preparation PDBFixer solvation Amber14 forcefield", {"openmm-system-preparation"}, 1),
    ("OpenMM energy minimization and NVT NPT equilibration restraints", {"openmm-minimization-equilibration"}, 1),
    ("OpenMM production MD simulation LangevinMiddleIntegrator barostat GPU", {"openmm-production"}, 1),
    ("OpenMM restart checkpoint state XML", {"openmm-restart"}, 2),
    ("PLUMED collective variable metadynamics biased MD audit", {"plumed-collective-variable-audit"}, 1),
    ("Compute MM-PBSA / MM-GBSA binding free energy in Amber", {"endpoint-mmpbsa-mmgbsa-review"}, 1),
    ("Run umbrella sampling and WHAM for PMF", {"umbrella-overlap-reweighting"}, 1),
    ("MBAR and PyMBAR overlap uncertainty and u_kn reduced potentials", {"free-energy-bar-audit"}, 1),
    ("Run FEP free energy perturbation Lomap for a point mutation", {"alchemical-free-energy-setup", "relative-binding-cycle-validation"}, 2),
    ("Absolute binding free energy ABFE restraint correction", {"absolute-binding-restraint-validation"}, 1),
    ("Analyze trajectory RMSD and contacts with CPPTRAJ", {"trajectory-analysis", "trajectory-contact-occupancy"}, 2),
    ("Analyze continuum electrostatics Poisson-Boltzmann solvation energy", {"continuum-electrostatics-energy-review"}, 1),
    ("Equilibrate a membrane protein bilayer in CHARMM-GUI", {"membrane-protein-bilayer-construction", "membrane-protein-orientation-intake"}, 2),
    ("Amber constant pH titration validation", {"amber-constant-ph-validation"}, 2),
    # --- Structural Biology (7) ---
    ("Continuum pKa shift calculation with PROPKA and DelPhiPKa", {"continuum-pka-propka-delphi-review"}, 1),
    ("Check protein protonation states and titration sites with PROPKA", {"continuum-pka-propka-delphi-review", "protein-protonation-state-assessment"}, 2),
    ("Structure quality validation with MolProbity clashscore Ramachandran rotamers", {"structure-quality-molprobity-audit"}, 1),
    ("Curate PDB and mmCIF biological assembly coordinates", {"pdb-mmcif-curation", "mmcif-biological-assembly"}, 2),
    ("Validate cryo-EM map resolution and model fit", {"cryoem-map-validation"}, 2),
    ("Check crystallographic R-free and X-ray electron density", {"crystallographic-rfree-audit", "xray-electron-density-validation"}, 2),
    ("Audit metal coordination geometry and disulfide bonds", {"metal-coordination-audit", "disulfide-bond-audit"}, 2),
    # --- Structure Prediction (6) ---
    ("Predict protein complex structure with AlphaFold3 or Boltz-2", {"boltz2-prediction-workflow", "alphafold3-prediction-workflow"}, 2),
    ("Alpha-Fold-3 input review and confidence ipTM", {"alphafold3-input-review", "alphafold3-prediction-workflow"}, 2),
    ("Boltz-2 input stoichiometry and prediction workflow", {"boltz2-input-review", "boltz2-prediction-workflow"}, 2),
    ("Chai-1 structure prediction input review", {"chai1-input-review", "chai1-prediction-workflow"}, 2),
    ("ESMFold vs ColabFold confidence pLDDT PAE", {"colabfold-prediction-workflow", "esmfold-prediction-workflow", "afdb-confidence-review"}, 3),
    ("AFDB AlphaMissense REST API pathogenicity triage with pLDDT", {"afdb-alphamissense-api-lookup"}, 1),
    ("MMseqs2 colabfold_search MSA depth Neff and pairing modes", {"msa-generation-mmseqs2-colabfold"}, 1),
    ("BioEmu conformational ensemble generation", {"bioemu-ensemble-generation", "bioemu2-structure-ensemble-intake"}, 2),
    # --- Protein Design (4) ---
    ("RFdiffusion backbone design for de novo binder", {"rfdiffusion-backbone-design"}, 2),
    ("LigandMPNN sequence design around a binding pocket", {"ligandmpnn-sequence-design"}, 1),
    ("Antibody numbering domain mapping and developability liability", {"antibody-numbering-domain-mapping", "antibody-developability-liability-review"}, 2),
    ("PyRosetta structure scripting and Rosetta pose preparation", {"pyrosetta-structure-scripting", "rosetta-pose-preparation"}, 2),
    # --- Protein Language Models (5) ---
    ("ESM-2 residue embeddings and token pooling", {"esm2-residue-embeddings", "esm2-model-basics", "esm-token-pooling"}, 2),
    ("ESM3 multimodal protein language model basics", {"esm3-model-basics"}, 2),
    ("ESM-IF1 inverse folding model basics", {"esm-if1-model-basics"}, 2),
    ("Protein mutation ddG thermostability dataset curation and evaluation", {"protein-mutation-ddg-curation-and-evaluation"}, 1),
    ("Estimate binding ddG for a protein-protein interface mutation", {"ppi-mutation-affinity-evidence"}, 2),
    # --- Sequence Bioinformatics (4) ---
    ("Foldseek structural homology search 3Di alphabet TM-score", {"foldseek-structural-homology-search"}, 1),
    ("Protein homology search and query-anchored conservation", {"protein-homology-search", "query-anchored-conservation"}, 2),
    ("Biopython FASTA sequence mapping and batch curation", {"biopython-fasta-mapping", "protein-fasta-batch-curation"}, 2),
    ("SIFTS UniProt residue feature projection", {"sifts-uniprot-feature-projection"}, 1),
    # --- Small Molecules (4) ---
    ("Ligand protonation states and tautomers enumeration", {"ligand-protonation-and-tautomers"}, 1),
    ("GAFF2 ligand parameterization and RESP partial charges", {"gaff2-ligand-parameterization", "resp-charge-provenance"}, 2),
    ("Small molecule conformer QC and ligand QM torsion scan", {"small-molecule-conformer-qc", "ligand-qm-torsion-scan"}, 2),
    ("Ligand chemical identity SMILES and scaffolds", {"ligand-chemical-identity", "ligand-similarity-and-scaffolds"}, 2),
    # --- Docking & Screening (4) ---
    ("Run molecular docking with AutoDock Vina and Meeko", {"vina-receptor-intake", "vina-ligand-curation"}, 2),
    ("GNINA ML docking CNNscore CNNaffinity vs Vina physics PoseBusters audit", {"gnina-ml-docking-vs-physics-audit"}, 1),
    ("DiffDock blind ligand docking pose quality", {"diffdock-ligand-docking"}, 2),
    ("Protein-protein docking with HADDOCK3", {"protein-protein-docking-intake"}, 2),
    ("Virtual screening enrichment benchmark and pocket cavity geometry", {"virtual-screening-benchmark", "pocket-cavity-geometry"}, 2),
    # --- Drug Discovery (3) ---
    ("ADME PK exposure validation and clearance", {"adme-pk-exposure-validation"}, 1),
    ("Concentration response IC50 curve fit and assay interference", {"concentration-response-fit", "assay-interference-review"}, 2),
    ("Covalent inhibitor kinetics kinact Ki review", {"covalent-inhibitor-kinetics-review"}, 1),
    ("TxGemma therapeutic ADMET toxicity and binding property triage", {"txgemma-therapeutic-property-triage"}, 1),
    # --- Experimental Biophysics (4) ---
    ("ITC isothermal titration calorimetry binding isotherm review", {"itc-binding-isotherm-review"}, 1),
    ("SAXS small angle X-ray scattering fit review", {"saxs-fit-review"}, 1),
    ("HDX-MS hydrogen deuterium exchange peptide uptake", {"hdx-ms-peptide-uptake-review"}, 1),
    ("NMR chemical shift mapping and ensemble restraints", {"nmr-chemical-shift-mapping", "nmr-ensemble-restraint-review"}, 2),
    # --- RNA Computation (2) ---
    ("RNA secondary structure ensemble with ViennaRNA", {"rna-secondary-structure-ensemble-computation"}, 1),
    ("RNA-FM sequence embeddings and structural formats", {"rnafm-sequence-embeddings", "rna-structural-format-curation"}, 2),
    # --- Transcriptomics (4) ---
    ("Bulk RNA-seq differential expression with DESeq2 or edgeR", {"bulk-rnaseq-differential-expression"}, 1),
    ("Salmon transcript quantification handoff for bulk RNA-seq", {"bulk-rnaseq-quantification-handoff", "bulk-rnaseq-transcript-aware-import"}, 2),
    ("Single-cell RNA-seq clustering and normalization with Scanpy", {"single-cell-normalization-clustering"}, 1),
    ("Single-cell ambient RNA correction with SoupX and CellTypist annotation", {"single-cell-soupx-ambient-correction", "single-cell-celltypist-external-annotation"}, 2),
    ("CellGemma single-cell perturbation prediction delta from control", {"cellgemma-single-cell-perturbation"}, 1),
    # --- Systems Biology (2) ---
    ("Pathway and transcription factor activity from RNA-seq", {"pathway-transcription-factor-activity", "rnaseq-native-pathway-tf-activity"}, 2),
    ("Typed protein interaction and complex networks", {"typed-interaction-complex-networks"}, 1),
    # --- Scientific Computing (3) ---
    ("Conformal calibration for protein candidate uncertainty", {"protein-candidate-uncertainty-calibration"}, 1),
    ("Protein batch active learning and sequential replay", {"protein-batch-active-learning", "sequential-protein-learning-replay"}, 2),
    ("Scientific fit parameter identifiability", {"scientific-fit-identifiability"}, 1),
    ("Experimental and statistical rigor audit data leakage multiple testing BH Bonferroni", {"experimental-and-statistical-rigor-audit"}, 1),
    ("Scientific dataset curation schema validation unit normalization and provenance", {"scientific-dataset-curation-and-provenance"}, 1),
    ("Numerical reproducibility and failure triage NaN explosion OOM CUDA mismatch", {"numerical-reproducibility-and-failure-triage"}, 1),
    # --- Visualization (2) ---
    ("Headless PyMOL publication figure rendering", {"pymol-headless-render"}, 1),
    ("ChimeraX and VMD headless trajectory rendering", {"chimerax-headless-render", "vmd-headless-render"}, 2),
    # --- Scientific Evidence (2) ---
    ("Check STRENDA enzyme kinetics reporting completeness", {"check-strenda-reporting-completeness"}, 1),
    ("Citation relevance and database evidence integration", {"citation-relevance", "database-evidence-integration"}, 2),
    ("Literature and citation verification DOI PMID retraction via OpenAlex CrossRef PubMed", {"literature-and-citation-verification"}, 1),
    ("AlphaGenome regulatory non-coding variant effect review hg38", {"alphagenome-regulatory-variant-review"}, 1),
    ("AlphaFold Kinome Ser/Thr phosphorylation ETD@10 confidence tier kinase substrate", {"alphafold-kinome-phosphorylation-review"}, 1),
    ("BoltzGen all-atom binder design YAML protocol protein-anything nanobody cyclic peptide", {"boltzgen-binder-design"}, 1),
    ("RFdiffusion3 RFD3 RosettaCommons Foundry all-atom diffusion enzyme active site", {"rfdiffusion3-all-atom-design"}, 1),
    ("Biophysics database API lookup RCSB PDB UniProt PubChem ChEMBL ClinVar gnomAD", {"biophysics-database-api-lookup"}, 1),
    # --- Execution & Palmetto Operational (4) ---
    ("Submit a GPU job on Palmetto work1 with A100", {"palmetto-slurm-jobs"}, 1),
    ("Palmetto SSH session access and result handoff", {"palmetto-session-access", "palmetto-result-handoff"}, 2),
    ("Scientific job lifecycle recovery receipts and verification", {"scientific-job-lifecycle", "scientific-job-recovery-receipts"}, 2),
    ("Endpoint binding energy MM-PBSA execution checklist", {"endpoint-binding-energy-execution"}, 2),
]


class SyntheticRetrievalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def _make_catalog(self, entries_spec, nav_skills=None, workflows=None):
        entries = []
        for sid, layer, desc, body, extra in entries_spec:
            rel = f"{sid}/SKILL.md"
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
            row = {
                "id": sid, "name": sid, "layer": layer, "path": rel,
                "description": desc, "sha256": hashlib.sha256(body.encode()).hexdigest(),
                **extra,
            }
            entries.append(row)
        (self.root / "catalog.json").write_text(json.dumps({"schema": 1, "entries": entries}), encoding="utf-8")
        if nav_skills is not None:
            nav = self.root / "navigation"
            nav.mkdir(exist_ok=True)
            (nav / "skills.json").write_text(json.dumps({"schema": 1, "skills": nav_skills}), encoding="utf-8")
        if workflows is not None:
            nav = self.root / "navigation"
            nav.mkdir(exist_ok=True)
            (nav / "workflows.json").write_text(json.dumps({"schema": 1, "workflows": workflows}), encoding="utf-8")
        return SkillCatalog(self.root, include_palmetto=True)

    def test_bm25_idf_beats_common_word_alphabetical_tie(self):
        # Create 22 dummy palmetto skills sharing 'palmetto' + 'job' plus one real slurm skill.
        specs = []
        for idx in range(22):
            specs.append((f"palmetto-aaa-{idx:02d}", "palmetto", f"Palmetto job profile {idx}",
                          f"---\nname: palmetto-aaa-{idx:02d}\n---\n## Overview\nGeneric job guidance.", {}))
        specs.append(("palmetto-slurm-jobs", "palmetto", "Submit Slurm GPU jobs with sbatch and A100 constraints",
                      "---\nname: palmetto-slurm-jobs\n---\n## Slurm GPU\nUse sbatch on work1 with A100 GPUs.",
                      {"keywords": ["slurm", "sbatch", "gpu", "a100", "work1"]}))
        cat = self._make_catalog(specs)
        hits = cat.search("Submit a GPU job on Palmetto work1 with A100", limit=3)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["id"], "palmetto-slurm-jobs")

    def test_heading_aware_evidence_preserves_exact_locators(self):
        body = (
            "---\nname: demo-guide\ndescription: Demo guide\n---\n\n"
            "## Preparation\nLine one of prep.\nLine two of prep.\n\n"
            "## Checkpoints\nVerify the checkpoint step and time before extending a TPR.\n"
            "Confirm matching byte offsets before append.\n"
        )
        cat = self._make_catalog([("demo-guide", "scientific", "Demo guide", body, {})])
        passages = cat.evidence("checkpoint step TPR append", limit=2)
        self.assertEqual(len(passages), 1)
        passage = passages[0]
        self.assertEqual(passage["skill_id"], "demo-guide")
        self.assertIn("## Checkpoints", passage["text"])
        self.assertNotIn("## Preparation", passage["text"])
        lines = body.splitlines()
        loc = passage["locator"]
        sliced = "\n".join(lines[loc["line_start"] - 1:loc["line_end"]])
        self.assertEqual(sliced, passage["text"])
        self.assertEqual(passage["passage_sha256"], hashlib.sha256(passage["text"].encode()).hexdigest())

    def test_navigation_boilerplate_aliases_filtered_while_unique_aliases_kept(self):
        specs = [
            (f"skill-{i}", "scientific", f"Topic {i}", f"## Body\nContent {i}", {})
            for i in range(6)
        ]
        nav_skills = [
            {"id": f"skill-{i}", "display_name": f"Skill {i}",
             "search_aliases": ["Additional decision checks", "UniqueAliasTarget" if i == 5 else f"Other{i}"]}
            for i in range(6)
        ]
        cat = self._make_catalog(specs, nav_skills=nav_skills)
        hits = cat.search("UniqueAliasTarget", limit=3)
        self.assertEqual([h["id"] for h in hits], ["skill-5"])
        self.assertNotIn("Additional decision checks", cat._nav_aliases.get("skill-0", []))


class PairedCatalogRetrievalBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sci_root, cls.ops_root = _locate_catalog_roots()
        if cls.sci_root is None or cls.ops_root is None:
            raise unittest.SkipTest("Paired CompBio Skills and Agent skills catalogs not found")
        cls.catalog = SkillCatalog(cls.sci_root, include_palmetto=True, agent_root=cls.ops_root)
        cls.catalog_no_site = SkillCatalog(cls.sci_root, include_palmetto=False, agent_root=cls.ops_root)

    def test_benchmark_case_count_and_catalog_integrity(self):
        self.assertGreaterEqual(len(RETRIEVAL_CASES), 90)
        report = self.catalog.verify()
        self.assertTrue(report["ok"], f"Catalog integrity failures: {report['failures'][:5]}")
        self.assertEqual(report["catalogs"]["scientific"]["verified"], 375)
        self.assertEqual(report["catalogs"]["agent"]["verified"], 97)
        self.assertEqual(report["total"], 472)

    def test_all_curated_retrieval_queries(self):
        failures = []
        for query, expected_ids, top_k in RETRIEVAL_CASES:
            hits = self.catalog.search(query, limit=max(top_k, 4))
            top_ids = [h["id"] for h in hits[:top_k]]
            if not any(eid in top_ids for eid in expected_ids):
                failures.append(f"Q={query!r} expected one of {sorted(expected_ids)} in top-{top_k}, got {[(h['id'], h['retrieval_score']) for h in hits[:4]]}")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_relevance_floor_blocks_gibberish(self):
        hits = self.catalog.search("xyzzy completely nonexistent gibberish token999", limit=4)
        self.assertEqual(hits, [])

    def test_boost_terms_anchor_ambiguous_followup_to_active_engine(self):
        query = "For that same continuation job, check restart files and output prefixes"
        gromacs_hits = self.catalog.search(query, limit=4, boost_terms=["gromacs"])
        amber_hits = self.catalog.search(query, limit=4, boost_terms=["amber"])
        openmm_hits = self.catalog.search(query, limit=4, boost_terms=["openmm"])
        self.assertEqual(gromacs_hits[0]["id"], "gromacs-continuation")
        self.assertIn("amber-restart", [h["id"] for h in amber_hits[:2]])
        self.assertIn("openmm-restart", [h["id"] for h in openmm_hits[:2]])

    def test_find_workflows_returns_ranked_routes_and_respects_site_scope(self):
        md_wfs = self.catalog.find_workflows("GROMACS checkpoint continuation", limit=3)
        self.assertTrue(md_wfs)
        self.assertEqual(md_wfs[0]["id"], "md-stage-or-restart")
        self.assertIn("palmetto_skill_ids", md_wfs[0])
        self.assertIn("palmetto-slurm-jobs", md_wfs[0]["palmetto_skill_ids"])

        no_site_wfs = self.catalog_no_site.find_workflows("GROMACS checkpoint continuation", limit=3)
        self.assertTrue(no_site_wfs)
        self.assertNotIn("palmetto_skill_ids", no_site_wfs[0])

        rna_wfs = self.catalog.find_workflows("bulk RNA-seq differential expression", limit=3)
        self.assertTrue(rna_wfs)
        self.assertEqual(rna_wfs[0]["id"], "bulk-rnaseq-handoff")

    def test_find_workflows_covers_all_newly_added_branches_and_lifecycles(self):
        workflow_cases = [
            ("Curate and validate experimental protein structures PDB mmCIF MolProbity", "curate-and-validate-structures"),
            ("Prepare and parameterize small molecule ligands GAFF2 protonation tautomers", "prepare-and-parameterize-small-molecules"),
            ("Curate protein sequences FASTA and search structural homologs Foldseek", "curate-sequences-and-search-homologs"),
            ("Calibrate uncertainty conformal prediction and select protein candidates", "calibrate-uncertainty-and-select-candidates"),
            ("Render reproducible molecular figures PyMOL ChimeraX VMD", "render-reproducible-molecular-figures"),
            ("Infer pathway transcription factor and interaction network activity", "infer-pathway-tf-and-network-activity"),
            ("Run OpenMM or MD engine lifecycle preparation equilibration production", "run-openmm-or-engine-md-lifecycle"),
            ("Audit protein mutation ddG stability and continuum electrostatics pKa", "audit-mutation-ddg-and-electrostatics"),
            ("Audit statistical rigor dataset curation provenance and numerical reproducibility", "audit-statistical-rigor-curation-and-reproducibility"),
            ("Query public biophysics databases and open Google DeepMind science models AFDB TxGemma AlphaGenome", "query-public-databases-and-open-google-science-models"),
            ("Run MMseqs2 MSA generation and GNINA ML vs Vina physics docking triage", "run-msa-and-ml-vs-physics-docking-triage"),
        ]
        failures = []
        for query, expected_id in workflow_cases:
            hits = self.catalog.find_workflows(query, limit=3)
            if not hits or hits[0]["id"] != expected_id:
                failures.append(f"WF query={query!r} expected #1 {expected_id}, got {[(h['id'], h['retrieval_score']) for h in hits]}")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_evidence_returns_valid_locators_and_digests_on_real_skills(self):
        passages = self.catalog.evidence("gmx mdrun -cpi checkpoint continuation", limit=3)
        self.assertTrue(passages)
        self.assertEqual(passages[0]["skill_id"], "gromacs-continuation")
        for passage in passages:
            self.assertEqual(passage["passage_sha256"], hashlib.sha256(passage["text"].encode()).hexdigest())
            self.assertGreaterEqual(passage["locator"]["line_start"], 1)
            self.assertGreaterEqual(passage["locator"]["line_end"], passage["locator"]["line_start"])


if __name__ == "__main__":
    unittest.main()
