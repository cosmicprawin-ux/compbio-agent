"""Unit and security tests for isolated session workspace folders, files, and inline script staging."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

from compbio_agent.cli import runtime
from compbio_agent.policy import Policy, PolicyError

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


if __name__ == "__main__":
    unittest.main()
