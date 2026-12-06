"""Unit and security tests for bio_tools, recipes, public_docs helper, and tools wiring."""
from __future__ import annotations

import getpass
import json
import math
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from compbio_agent import bio_tools
from compbio_agent.policy import Policy, PolicyError
from compbio_agent.recipes import RecipeRegistry
from compbio_agent.scheduler import MockScheduler, SlurmExecutor
from compbio_agent.tools import build_tools, make_tools


class RecordingRunner:
    def __init__(self, handler=None):
        self.calls = []
        self.handler = handler

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if self.handler is not None:
            return self.handler(args, **kw)
        return subprocess.CompletedProcess(args, 0, "99999\n", "")


class CalcSandboxTests(unittest.TestCase):
    def test_sandbox_blocks_code_execution_and_dos_attacks(self):
        attacks = [
            "__import__('os').system('id')",
            "().__class__.__mro__",
            "open('/etc/passwd').read()",
            "10**10**10",
            "2**5000",
            "exp(1000)",
            "(lambda x: x + 1)(2)",
            "[x for x in [1, 2, 3]]",
            "__builtins__",
            "_hidden + 1",
            "'string_literal'",
            "sqrt.__globals__",
            "1 + " * 130 + "1",
        ]
        for expr in attacks:
            with self.subTest(expr=expr[:40]), self.assertRaises(ValueError):
                bio_tools.calc(expr)

    def test_exact_conformal_biophysics_and_stats_math(self):
        c1 = bio_tools.calc("conformal_quantile_index(19, 0.10)")["result"]
        self.assertEqual(c1["k"], 18)
        self.assertEqual(c1["index_0based"], 17)
        self.assertFalse(c1["unbounded"])

        c2 = bio_tools.calc("conformal_quantile_index(9, 0.05)")["result"]
        self.assertEqual(c2["k"], 10)
        self.assertIsNone(c2["index_0based"])
        self.assertTrue(c2["unbounded"])
        self.assertEqual(c2["threshold"], "+inf")

        self.assertAlmostEqual(bio_tools.calc("kj_to_kcal(4.184)")["result"], 1.0, places=6)
        self.assertAlmostEqual(bio_tools.calc("kcal_to_kj(1.0)")["result"], 4.184, places=6)
        self.assertAlmostEqual(bio_tools.calc("nm_to_angstrom(1.25)")["result"], 12.5, places=6)
        self.assertAlmostEqual(bio_tools.calc("angstrom_to_nm(12.5)")["result"], 1.25, places=6)
        self.assertAlmostEqual(bio_tools.calc("kbt_kcal(298.15)")["result"], 0.592485, places=4)
        self.assertAlmostEqual(bio_tools.calc("kbt_kj(298.15)")["result"], 2.478957, places=4)
        self.assertAlmostEqual(bio_tools.calc("boltzmann_ratio(0.0, 298.15)")["result"], 1.0, places=6)
        self.assertAlmostEqual(bio_tools.calc("boltzmann_ratio(-1.3642, 298.15)")["result"], 10.0, delta=0.05)

        r = bio_tools.calc("pearson_r(xs, ys)", {"xs": [1, 2, 3, 4], "ys": [2, 4, 6, 8]})["result"]
        self.assertAlmostEqual(r, 1.0, places=6)
        rmse = bio_tools.calc("rmse(xs, ys)", {"xs": [1, 2, 3], "ys": [1, 2, 4]})["result"]
        self.assertAlmostEqual(rmse, math.sqrt(1.0 / 3.0), places=6)
        self.assertAlmostEqual(bio_tools.calc("percentile([10, 20, 30, 40], 50)")["result"], 25.0, places=6)
        self.assertAlmostEqual(bio_tools.calc("std([2, 4, 4, 4, 5, 5, 7, 9])")["result"], 2.0, places=6)


class FileInspectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.outside = self.root / "outside"
        self.outside.mkdir()
        self.policy = Policy(self.root / "runs", (self.inputs,), frozenset({"inspect", "prepare", "status"}))

    def test_inspect_structure_pdb_mmcif_and_path_escape(self):
        pdb_text = "\n".join([
            "TITLE     SYNTHETIC TEST PROTEIN",
            "EXPDTA    X-RAY DIFFRACTION",
            "REMARK   2 RESOLUTION.    1.85 ANGSTROMS.",
            "ATOM      1  N   ALA A   1       1.000   2.000   3.000  1.00 10.00           N",
            "ATOM      2  CA  ALA A   2       2.000   2.000   3.000  1.00 10.00           C",
            "ATOM      3  CA BALA A   5       3.000   2.000   3.000  0.50 10.00           C",
            "HETATM    4  PG  ATP A 201       5.000   5.000   5.000  1.00 20.00           P",
            "HETATM    5  O   HOH A 301       8.000   8.000   8.000  1.00 30.00           O",
            "END",
        ]) + "\n"
        pdb_file = self.inputs / "sample.pdb"
        pdb_file.write_text(pdb_text, encoding="utf-8")
        res = bio_tools.inspect_structure(self.policy, "sample.pdb")
        self.assertEqual(res["format"], "pdb")
        self.assertEqual(res["header"]["resolution_angstrom"], 1.85)
        self.assertEqual(res["chains"][0]["chain_id"], "A")
        self.assertEqual(res["chains"][0]["missing_internal_gaps"], [[3, 4]])
        self.assertEqual(res["heteroatoms"], {"ATP": 1})
        self.assertEqual(res["water_count"], 1)
        self.assertEqual(res["altloc_count"], 1)
        self.assertIn("no_hydrogens_detected", res["qc_flags"])
        self.assertIn("internal_sequence_gaps", res["qc_flags"])
        self.assertIn("altlocs_present", res["qc_flags"])

        cif_text = "\n".join([
            "data_TEST",
            "_struct.title 'Synthetic CIF'",
            "_refine.ls_d_res_high 2.10",
            "loop_",
            "_atom_site.group_PDB",
            "_atom_site.id",
            "_atom_site.type_symbol",
            "_atom_site.label_atom_id",
            "_atom_site.label_alt_id",
            "_atom_site.label_comp_id",
            "_atom_site.label_asym_id",
            "_atom_site.label_entity_id",
            "_atom_site.label_seq_id",
            "_atom_site.pdbx_PDB_ins_code",
            "_atom_site.Cartn_x",
            "_atom_site.Cartn_y",
            "_atom_site.Cartn_z",
            "_atom_site.occupancy",
            "_atom_site.B_iso_or_equiv",
            "_atom_site.auth_seq_id",
            "_atom_site.auth_comp_id",
            "_atom_site.auth_asym_id",
            "_atom_site.auth_atom_id",
            "_atom_site.pdbx_PDB_model_num",
            "ATOM 1 N N . ALA A 1 1 ? 1.0 2.0 3.0 1.0 15.0 1 ALA A N 1",
            "ATOM 2 C CA . GLY A 1 2 ? 2.0 2.0 3.0 1.0 15.0 2 GLY A CA 1",
            "HETATM 3 O O . HOH B 2 . ? 5.0 5.0 5.0 1.0 25.0 101 HOH A O 1",
        ]) + "\n"
        (self.inputs / "sample.cif").write_text(cif_text, encoding="utf-8")
        cif_res = bio_tools.inspect_structure(self.policy, "sample.cif")
        self.assertEqual(cif_res["format"], "mmcif")
        self.assertEqual(cif_res["header"]["resolution_angstrom"], 2.10)
        self.assertEqual(cif_res["chains"][0]["residue_count"], 2)

        # Reject path escape & symlink outside readable_roots
        (self.outside / "secret.pdb").write_text(pdb_text, encoding="utf-8")
        with self.assertRaises(PolicyError):
            bio_tools.inspect_structure(self.policy, str(self.outside / "secret.pdb"))
        (self.inputs / "link.pdb").symlink_to(self.outside / "secret.pdb")
        with self.assertRaises(PolicyError):
            bio_tools.inspect_structure(self.policy, "link.pdb")

    def test_inspect_md_log_gromacs_amber_and_openmm(self):
        gmx_log = "\n".join([
            "GROMACS version:    2025.1-CUDA",
            "1 GPU selected for this run.",
            "           Step           Time",
            "              0        0.00000",
            "      Potential    Temperature",
            "   -1.23450e+05    3.00100e+02",
            "Step 500: LINCS WARNING relative constraint deviation after LINCS:",
            "           Step           Time",
            "         100000      200.00000",
            "      Potential    Temperature",
            "   -1.23500e+05    2.99800e+02",
            "               Core t (s)   Wall t (s)        (%)",
            "       Time:      480.000      120.500      398.3",
            "Performance:      143.402        0.167",
        ]) + "\n"
        (self.inputs / "md.log").write_text(gmx_log, encoding="utf-8")
        g = bio_tools.inspect_md_log(self.policy, "md.log")
        self.assertEqual(g["engine"], "gromacs")
        self.assertTrue(g["gpu_offload_detected"])
        self.assertEqual(g["step_range"], [0, 100000])
        self.assertEqual(g["issue_counts"]["lincs_warning"], 1)
        self.assertAlmostEqual(g["performance"]["ns_per_day"], 143.402, places=3)
        self.assertAlmostEqual(g["performance"]["wall_seconds"], 120.5, places=2)

        amber_out = "\n".join([
            "          Amber 24 PMEMD                              2024",
            "| GPU ID 0 NVIDIA A100 CUDA",
            " NSTEP =      100   TIME(PS) =       0.200  TEMP(K) =   300.12  PRESS =     0.0",
            " Etot   =    -50000.0  EKtot   =     10000.0  EPtot      =    -60000.5",
            " NSTEP =      200   TIME(PS) =       0.400  TEMP(K) =   299.88  PRESS =     0.0",
            " Etot   =    -50010.0  EKtot   =     10000.0  EPtot      =    -60010.2",
            " NaN detected in coordinates ********",
            "| Average timings: ns/day = 210.5",
            "| Total wall time: 45.2 seconds",
        ]) + "\n"
        (self.inputs / "prod.mdout").write_text(amber_out, encoding="utf-8")
        a = bio_tools.inspect_md_log(self.policy, "prod.mdout")
        self.assertEqual(a["engine"], "amber")
        self.assertTrue(a["gpu_offload_detected"])
        self.assertEqual(a["step_range"], [100, 200])
        self.assertEqual(a["issue_counts"]["nan"], 1)
        self.assertAlmostEqual(a["energy_summary"]["last"], -60010.2, places=2)

        omm_csv = "\n".join([
            '#"Step","Time (ps)","Potential Energy (kJ/mole)","Temperature (K)","Speed (ns/day)"',
            "100,0.2,-12000.5,298.4,180.0",
            "200,0.4,-12050.0,300.1,182.5",
        ]) + "\n"
        (self.inputs / "state.csv").write_text(omm_csv, encoding="utf-8")
        o = bio_tools.inspect_md_log(self.policy, "state.csv")
        self.assertEqual(o["engine"], "openmm")
        self.assertEqual(o["step_range"], [100, 200])
        self.assertAlmostEqual(o["performance"]["ns_per_day"], 182.5, places=2)

    def test_inspect_table_and_fasta(self):
        (self.inputs / "ddg.tsv").write_text(
            "mutation\tddg_kcal\tconfidence\nA12G\t1.5\t0.9\nK34E\tNaN\t0.8\nL50V\t-0.5\t0.95\n",
            encoding="utf-8",
        )
        t = bio_tools.inspect_table(self.policy, "ddg.tsv", max_rows=2)
        self.assertEqual(t["delimiter"], "\t")
        self.assertEqual(t["row_count"], 3)
        self.assertEqual(len(t["head"]), 2)
        self.assertEqual(t["nan_inf_counts"], {"ddg_kcal": 1})
        self.assertEqual(t["numeric_summary"]["ddg_kcal"]["min"], -0.5)
        self.assertEqual(t["numeric_summary"]["ddg_kcal"]["max"], 1.5)

        (self.inputs / "msa.a3m").write_text(
            ">seq1 query\nMQIFV--KTLTG\n>seq2 hit\nMQIFV--KTLZB\n",
            encoding="utf-8",
        )
        f = bio_tools.inspect_fasta(self.policy, "msa.a3m")
        self.assertEqual(f["sequence_count"], 2)
        self.assertEqual(f["length_stats"], {"min": 10, "median": 10.0, "max": 10})
        self.assertGreater(f["gap_fraction"], 0.1)
        self.assertEqual(f["non_standard_residue_counts"], {"B": 1, "Z": 1})
        self.assertEqual(f["first_ids"], ["seq1", "seq2"])


class ClusterBioApiAndRecipeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        (self.inputs / "run_openmm.py").write_text("print('ok')\n", encoding="utf-8")
        (self.inputs / "1ubi.pdb").write_text("ATOM      1  N   ALA A   1\n", encoding="utf-8")
        self.policy = Policy(self.root / "runs", (self.inputs,), frozenset({"inspect", "prepare", "status"}))

    def test_check_cluster_resources_mock_and_slurm(self):
        mock_exec = SlurmExecutor(self.policy, "acct", "mock", runner=MockScheduler())
        mock_res = bio_tools.check_cluster_resources(mock_exec, gpu_type="a100")
        self.assertEqual(mock_res["status"], "mock-skipped")
        self.assertTrue(mock_res["ok"])

        user = getpass.getuser()

        def handler(args, **kw):
            if args[0] == "sinfo":
                return subprocess.CompletedProcess(args, 0, "work1|up|8|idle|gpu:a100:2(S:0-1)\n", "")
            if args[0] == "sacctmgr":
                return subprocess.CompletedProcess(args, 0, f"acct|{user}|work1|normal\n", "")
            if args[0] == "squeue":
                return subprocess.CompletedProcess(args, 0, "101|PD|gres/gpu:a100:1\n102|PD|gres/gpu:h100:1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        slurm_exec = SlurmExecutor(self.policy, "acct", "work1", runner=RecordingRunner(handler))
        res = bio_tools.check_cluster_resources(slurm_exec, gpu_type="a100")
        self.assertEqual(res["status"], "observed")
        self.assertTrue(res["ok"])
        self.assertEqual(res["pending_jobs"], 2)
        self.assertEqual(res["pending_gpu_requests"], 1)
        self.assertEqual(len(res["nodes_summary"]), 1)

    def test_fetch_bio_record_default_off_validation_and_mocked_parse(self):
        # Default-off: make_tools omits fetch_bio_record, direct call raises PolicyError
        tools_default = make_tools(self.policy, None, None, None)
        self.assertNotIn("fetch_bio_record", tools_default)
        with self.assertRaisesRegex(PolicyError, "disabled"):
            bio_tools.fetch_bio_record(self.policy, "pdb", "1UBI", enabled=False)

        # Enabled without network permission raises PolicyError
        with self.assertRaisesRegex(PolicyError, "network"):
            bio_tools.fetch_bio_record(self.policy, "pdb", "1UBI", enabled=True)

        net_policy = Policy(self.root / "runs", (self.inputs,), frozenset({"inspect", "status", "network"}))
        with self.assertRaises(ValueError):
            bio_tools.fetch_bio_record(net_policy, "unknown_db", "1UBI", enabled=True)
        with self.assertRaises(ValueError):
            bio_tools.fetch_bio_record(net_policy, "pdb", "../etc/passwd", enabled=True)

        fake_fetch = {
            "source_url": "https://data.rcsb.org/rest/v1/core/entry/1UBI",
            "content_type": "application/json",
            "bytes": 120,
            "sha256": "a" * 64,
            "retrieved_utc": "2026-12-05T00:00:00+00:00",
            "data": json.dumps({
                "rcsb_id": "1UBI",
                "struct": {"title": "STRUCTURE OF HUMAN UBIQUITIN"},
                "exptl": [{"method": "X-RAY DIFFRACTION"}],
                "rcsb_entry_info": {"resolution_combined": [1.8]},
            }).encode(),
        }
        with patch("compbio_agent.bio_tools.pinned_https_get", return_value=fake_fetch) as mock_get:
            res = bio_tools.fetch_bio_record(net_policy, "pdb", "1ubi", enabled=True)
        mock_get.assert_called_once()
        self.assertEqual(res["status"], "fetched")
        self.assertEqual(res["layer"], "public-api")
        self.assertEqual(res["record"]["id"], "1UBI")
        self.assertEqual(res["record"]["resolution"], [1.8])

    def test_recipe_registry_and_prepare_recipe_sealed_plan(self):
        self.assertEqual(RecipeRegistry(None).list_recipes(), [])
        rdir = self.root / "recipes"
        rdir.mkdir()
        recipe = {
            "schema_version": 1,
            "id": "openmm-cpu-minimize",
            "title": "OpenMM CPU Minimization",
            "description": "Minimize a protein PDB on CPU.",
            "domain": "molecular-dynamics",
            "gpu_tiers": [],
            "defaults": {
                "runtime": "/usr/bin/python3",
                "script": str(self.inputs / "run_openmm.py"),
                "cpus": 2,
                "mem_gb": 4,
                "time": "00:15:00",
                "clean_env": True,
                "log_checks": {"must_not_contain": ["NaN"]},
                "outputs": [{"path": "result.json", "format": "json"}],
            },
            "required_params": {"protein_path": {"role": "input", "dest": "protein.pdb"}},
            "optional_params": ["job_name"],
        }
        (rdir / "openmm-cpu-minimize.json").write_text(json.dumps(recipe), encoding="utf-8")

        runner = RecordingRunner()
        slurm_exec = SlurmExecutor(self.policy, "acct", "work1", runner=runner)
        tools = build_tools(self.policy, None, slurm_exec, None, recipes_dir=rdir, bio_api_enabled=True)

        # Every registered tool has a valid layer annotation
        for name, fn in tools.items():
            self.assertIn("layer", getattr(fn, "_tool_meta", {}), f"Missing layer on {name}")
        self.assertIn("calc", tools)
        self.assertIn("inspect_structure", tools)
        self.assertIn("inspect_md_log", tools)
        self.assertIn("inspect_table", tools)
        self.assertIn("inspect_fasta", tools)
        self.assertIn("check_cluster_resources", tools)
        self.assertIn("fetch_bio_record", tools)
        self.assertIn("list_recipes", tools)
        self.assertIn("prepare_recipe", tools)

        listed = tools["list_recipes"](domain="molecular-dynamics")
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["recipes"][0]["id"], "openmm-cpu-minimize")

        with self.assertRaises(ValueError):
            tools["prepare_recipe"]("openmm-cpu-minimize", {})
        with self.assertRaises(ValueError):
            tools["prepare_recipe"]("openmm-cpu-minimize", {"protein_path": str(self.inputs / "1ubi.pdb"), "bogus": 1})

        prepared = tools["prepare_recipe"](
            "openmm-cpu-minimize",
            {"protein_path": str(self.inputs / "1ubi.pdb"), "job_name": "test-omm"},
        )
        self.assertEqual(prepared["status"], "prepared")
        self.assertEqual(prepared["recipe_id"], "openmm-cpu-minimize")
        self.assertTrue(prepared["plan"]["clean_env"])
        self.assertEqual(prepared["plan"]["resources"]["minutes"], 15)
        self.assertEqual(prepared["submission_status"], "not-submitted")
        self.assertEqual(runner.calls, [])


if __name__ == "__main__":
    unittest.main()
