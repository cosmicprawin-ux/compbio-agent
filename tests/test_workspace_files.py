"""Unit and security tests for isolated session workspace folders, files, and inline script staging."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from compbio_agent.cli import runtime
from compbio_agent.policy import Policy, PolicyError
from compbio_agent.scheduler import SlurmExecutor
from compbio_agent.ui import format_plan_card

DEMO_LIBRARY = Path(__import__("compbio_agent").__file__).with_name("demo_skills")


class WorkspaceFilesAndInlineStagingTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.config = {
            "skills_root": str(DEMO_LIBRARY),
            "run_root": "./run",
            "skills_catalog_sha256": hashlib.sha256((DEMO_LIBRARY / "catalog.json").read_bytes()).hexdigest(),
            "site": {
                "profile": "slurm",
                "scheduler": "slurm",
                "account": "acct",
                "partition": "part",
                "python": sys.executable,
            },
        }

    def test_create_folder_write_read_list_and_stage_workspace_script(self):
        rt = runtime(self.config, "ws-flow", self.root, use_agent_skills=False)
        self.assertIn("create_workspace_folder", rt.tools)
        self.assertIn("write_workspace_file", rt.tools)

        folder = rt.tools["create_workspace_folder"]("dhfr-1u72/scripts")
        self.assertEqual(folder["status"], "created")
        self.assertTrue(Path(folder["path"]).is_dir())
        self.assertTrue(Path(folder["path"]).resolve().is_relative_to(rt.policy.workspace_root))

        script_src = "import json\nfrom pathlib import Path\nPath('result.json').write_text(json.dumps({'ok': True}))\n"
        written = rt.tools["write_workspace_file"]("dhfr-1u72/scripts/prep_and_min.py", script_src)
        self.assertEqual(written["status"], "written")
        self.assertEqual(written["relative_path"], "dhfr-1u72/scripts/prep_and_min.py")
        self.assertEqual(written["sha256"], hashlib.sha256(script_src.encode("utf-8")).hexdigest())

        listed = rt.tools["list_readable_files"](pattern="*.py")
        self.assertTrue(any(row["path"].endswith("prep_and_min.py") for row in listed["files"]))

        inspected = rt.tools["inspect_artifact"]("dhfr-1u72/scripts/prep_and_min.py")
        self.assertEqual(inspected["status"], "read")
        self.assertIn("result.json", inspected["text"])

        # Stage the newly written workspace script without explicitly setting interpreter (uses default)
        spec = {
            "schema": 1,
            "job_name": "dhfr-min",
            "script": "dhfr-1u72/scripts/prep_and_min.py",
            "resources": {"cpus": 2, "memory_gb": 4, "minutes": 10, "gpus": 0},
            "outputs": [{"path": "result.json", "format": "json"}],
        }
        staged = rt.tools["prepare_job"](job_name="dhfr-min", spec_json=json.dumps(spec))
        self.assertEqual(staged["status"], "prepared")
        self.assertEqual(staged["submission_status"], "not-submitted")
        self.assertEqual(staged["plan"]["interpreter"], sys.executable)
        self.assertEqual(staged["plan"]["files"]["job-script"], written["sha256"])

    def test_prepare_job_supports_inline_script_content(self):
        rt = runtime(self.config, "ws-inline", self.root, use_agent_skills=False)
        code = "print('hello from inline script')\n"
        spec = {
            "schema": 1,
            "job_name": "inline-test",
            "script_name": "inline_min.py",
            "script_content": code,
            "resources": {"cpus": 1, "memory_gb": 2, "minutes": 5, "gpus": 0},
            "outputs": [{"path": "out.txt", "format": "text"}],
        }
        staged = rt.tools["prepare_job"](job_name="inline-test", spec_json=json.dumps(spec))
        self.assertEqual(staged["status"], "prepared")
        self.assertEqual(staged["plan"]["script_name"], "inline_min.py")
        self.assertEqual(staged["plan"]["files"]["job-script"], hashlib.sha256(code.encode("utf-8")).hexdigest())
        sealed_script = Path(staged["plan"]["attempt_dir"]) / "job-script"
        self.assertEqual(sealed_script.read_text(encoding="utf-8"), code)

    def test_workspace_security_boundaries_enforced(self):
        policy = Policy(self.root / "run", ())
        for bad_path in ("../escape.py", "/etc/passwd", "a/../../b.py", "bad\\slash.py", "", "dir/./file.py"):
            with self.subTest(bad_path=bad_path), self.assertRaises(PolicyError):
                policy.write_workspace_file(bad_path, "print(1)\n")
            with self.subTest(folder_bad=bad_path), self.assertRaises(PolicyError):
                policy.create_workspace_folder(bad_path)

        with self.assertRaises(PolicyError):
            policy.write_workspace_file("bin.dat", "abc\x00def")

        # Symlink refusal inside workspace
        outside = self.root / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        policy.workspace_root.mkdir(parents=True, exist_ok=True)
        (policy.workspace_root / "link.py").symlink_to(outside)
        with self.assertRaises(PolicyError):
            policy.write_workspace_file("link.py", "overwrite attempt")

        # Overwrite=False refusal
        policy.write_workspace_file("keep.py", "v1\n")
        with self.assertRaises(PolicyError):
            policy.write_workspace_file("keep.py", "v2\n", overwrite=False)

    def test_allow_workspace_write_false_disables_write_tools(self):
        cfg = {**self.config, "allow_workspace_write": False}
        rt = runtime(cfg, "ws-ro", self.root, use_agent_skills=False)
        self.assertNotIn("write_workspace_file", rt.tools)
        self.assertNotIn("create_workspace_folder", rt.tools)

    def test_custom_workdir_option_writes_directly_and_stays_bounded(self):
        custom_dir = self.root / "my-project"
        cfg = {**self.config, "workspace_dir": str(custom_dir)}
        rt = runtime(cfg, "ws-custom", self.root, use_agent_skills=False)
        self.assertEqual(rt.policy.workspace_root, custom_dir.resolve())
        written = rt.tools["write_workspace_file"]("scripts/run_min.py", "print('ok')\n")
        self.assertEqual(Path(written["path"]), (custom_dir / "scripts" / "run_min.py").resolve())
        self.assertTrue((custom_dir / "scripts" / "run_min.py").is_file())
        with self.assertRaises(PolicyError):
            rt.policy.write_workspace_file("../outside.py", "nope\n")

    def test_download_bio_file_and_inspect_structure_in_workspace(self):
        cfg = {**self.config, "bio_api_enabled": True}
        rt = runtime(cfg, "ws-dl", self.root, use_agent_skills=False)
        self.assertIn("download_bio_file", rt.tools)
        sample_pdb = (
            "HEADER    OXIDOREDUCTASE                          01-JAN-24   1U72\n"
            "ATOM      1  CA  ALA A   1      10.000  20.000  30.000  1.00 15.00           C\n"
            "HETATM    2  C1  MTX A 201      12.000  21.000  31.000  1.00 18.00           C\n"
            "END\n"
        ).encode("utf-8")
        fake_resp = {
            "source_url": "https://files.rcsb.org/download/1U72.pdb",
            "sha256": hashlib.sha256(sample_pdb).hexdigest(),
            "bytes": len(sample_pdb),
            "retrieved_utc": "2026-12-06T00:00:00+00:00",
            "data": sample_pdb,
        }
        with patch("compbio_agent.bio_tools.pinned_https_get", return_value=fake_resp):
            dl = rt.tools["download_bio_file"]("rcsb_pdb", "1U72", "inputs/1u72.pdb")
        self.assertEqual(dl["status"], "downloaded")
        self.assertEqual(dl["relative_path"], "inputs/1u72.pdb")
        self.assertTrue(Path(dl["path"]).is_file())
        qc = rt.tools["inspect_structure"]("inputs/1u72.pdb")
        self.assertEqual(qc["status"], "inspected")
        self.assertTrue(any(c.get("chain_id") == "A" for c in qc["chains"]))

        # Disabled when bio_api_enabled is off
        rt_off = runtime(self.config, "ws-dl-off", self.root, use_agent_skills=False)
        self.assertNotIn("download_bio_file", rt_off.tools)

    def test_download_bio_file_pubchem_3d_falls_back_to_2d(self):
        cfg = {**self.config, "bio_api_enabled": True}
        rt = runtime(cfg, "ws-dl-fb", self.root, use_agent_skills=False)
        sdf_bytes = b"CID126941\n  RDKit\n\n  0  0  0  0  0  0            999 V2000\nM  END\n$$$$\n"
        calls = []

        def fake_get(url, **kwargs):
            calls.append(url)
            if "record_type=3d" in url:
                raise PolicyError("HTTP 404")
            return {
                "source_url": url,
                "sha256": hashlib.sha256(sdf_bytes).hexdigest(),
                "bytes": len(sdf_bytes),
                "retrieved_utc": "2026-12-06T00:00:00+00:00",
                "data": sdf_bytes,
            }

        with patch("compbio_agent.bio_tools.pinned_https_get", side_effect=fake_get):
            dl = rt.tools["download_bio_file"]("pubchem_sdf", "126941")
        self.assertEqual(dl["status"], "downloaded")
        self.assertEqual(dl["relative_path"], "cid_126941.sdf")
        self.assertEqual(len(calls), 2)
        self.assertIn("2D SDF fallback", dl["note"])

    def test_after_plan_id_blocks_out_of_order_and_wires_slurm_dependency(self):
        cfg = {
            **self.config,
            "site": {**self.config["site"], "enable_real_submission": True},
        }
        rt = runtime(cfg, "ws-chain", self.root, use_agent_skills=False)
        spec_a = {
            "schema": 1,
            "job_name": "dhfr-prep",
            "script_content": "print('prep')\n",
            "resources": {"cpus": 2, "memory_gb": 4, "minutes": 10, "gpus": 0},
            "outputs": [{"path": "system.xml", "format": "text"}],
        }
        plan_a = rt.tools["prepare_job"](job_name="dhfr-prep", spec_json=json.dumps(spec_a))
        pid_a = plan_a["plan_id"]

        spec_b = {
            "schema": 1,
            "job_name": "dhfr-min",
            "script_content": "import os; print(os.environ['COMPBIO_PREV_WORK_DIR'])\n",
            "after_plan_id": pid_a,
            "prepared_inputs": True,
            "resources": {"cpus": 4, "memory_gb": 8, "minutes": 15, "gpus": 1, "gpu_type": "a100"},
            "outputs": [{"path": "minimized.pdb", "format": "text"}],
        }
        plan_b = rt.tools["prepare_job"](job_name="dhfr-min", spec_json=json.dumps(spec_b))
        pid_b = plan_b["plan_id"]

        # Verify Plan B seals COMPBIO_PREV_WORK_DIR and displays After plan in card
        sbatch_b = Path(plan_b["plan"]["script_path"]).read_text(encoding="utf-8")
        self.assertIn("export COMPBIO_PREV_WORK_DIR=", sbatch_b)
        self.assertIn(plan_a["plan"]["work_dir"], sbatch_b)
        card_b = format_plan_card(pid_b, plan_b["plan"])
        self.assertIn("After plan:", card_b)
        self.assertIn(pid_a[:12], card_b)

        seen_sbatch_args = []

        def fake_runner(args, **_):
            seen_sbatch_args.append(list(args))
            job_num = 550001 if len(seen_sbatch_args) == 1 else 550002
            return subprocess.CompletedProcess(args, 0, f"{job_num}\n", "")

        # Submitting Plan B before Plan A must be refused
        pol_b = Policy(
            rt.policy.run_root,
            rt.policy.readable_roots,
            frozenset(set(rt.policy.allowed_actions) | {"submit"}),
            authorized_plan_ids=frozenset({pid_b}),
        )
        exec_b = SlurmExecutor(pol_b, "acct", "part", sys.executable, runner=fake_runner)
        with self.assertRaisesRegex(PolicyError, "must be approved and submitted first"):
            exec_b.submit(pid_b)
        self.assertEqual(seen_sbatch_args, [])

        # Submit Plan A first -> job 550001
        pol_a = Policy(
            rt.policy.run_root,
            rt.policy.readable_roots,
            frozenset(set(rt.policy.allowed_actions) | {"submit"}),
            authorized_plan_ids=frozenset({pid_a}),
        )
        exec_a = SlurmExecutor(pol_a, "acct", "part", sys.executable, runner=fake_runner)
        rec_a = exec_a.submit(pid_a)
        self.assertEqual(rec_a["status"], "submitted")
        self.assertEqual(rec_a["job_id"], "550001")

        # Now submit Plan B -> auto --dependency=afterok:550001
        rec_b = exec_b.submit(pid_b)
        self.assertEqual(rec_b["status"], "submitted")
        self.assertEqual(rec_b["job_id"], "550002")
        self.assertEqual(rec_b["after_plan_job_id"], "550001")
        self.assertIn("--dependency=afterok:550001", seen_sbatch_args[1])

    def test_raw_gemma_tool_call_markers_rejected_and_job_status_formatted_cleanly(self):
        from compbio_agent.backends import BackendError, _split_thinking_content
        from compbio_agent.cli import handle_repl_command

        for bad in (
            'call:prepare_job{spec_json:<|"|>{"schema":1}<|"|>}<tool_call|>',
            "prefix <tool_call|>",
            '<|"|>raw',
        ):
            with self.subTest(bad=bad), self.assertRaises(BackendError):
                _split_thinking_content(bad, "", False)

        rt = runtime(self.config, "ws-job-fmt", self.root, use_agent_skills=False)
        fake_info = {
            "status": "observed",
            "job_id": "1048291",
            "scheduler": "slurm",
            "scheduler_observations": [
                {"argv": ["squeue", "--jobs", "1048291"], "exit_code": 0, "stdout": "", "stderr": ""},
                {
                    "argv": ["sacct", "--jobs", "1048291"],
                    "exit_code": 0,
                    "stdout": "1048291|user|COMPLETED|0:0|00:01:12|cpu=4,mem=16G",
                    "stderr": "",
                },
            ],
        }
        with patch.object(rt.scheduler, "status", return_value=fake_info):
            _, text = handle_repl_command(rt, "/job 1048291", {})
        self.assertIn("COMPLETED (exit 0:0)", text)
        self.assertIn("00:01:12", text)
        self.assertIn("cpu=4,mem=16G", text)
        self.assertNotIn("scheduler_observations", text)


if __name__ == "__main__":
    unittest.main()
