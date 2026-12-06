"""Unit tests for execution engine hardening (job_worker, scientific_jobs, scheduler)."""
from __future__ import annotations

import getpass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from compbio_agent import job_worker
from compbio_agent.policy import Policy, PolicyError
from compbio_agent.scheduler import MockScheduler, SlurmExecutor
from compbio_agent.scientific_jobs import copy_and_digest, digest


class RecordingRunner:
    def __init__(self, handler=None):
        self.calls = []
        self.handler = handler

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if self.handler is not None:
            return self.handler(args, **kw)
        return subprocess.CompletedProcess(args, 0, "54321\n", "")


class JobWorkerHardeningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_clean_env_strips_python_vars_and_sets_no_user_site(self):
        base = {
            "PATH": "/usr/bin",
            "PYTHONPATH": "/some/agent/src",
            "PYTHONHOME": "/some/python",
            "VIRTUAL_ENV": "/some/venv",
            "HOME": "/tmp/home",
        }
        plan_clean = {"resources": {"cpus": 4, "gpus": 0}, "clean_env": True}
        env_clean = job_worker.build_child_env(base, plan_clean, self.root, self.root / "work")
        self.assertNotIn("PYTHONPATH", env_clean)
        self.assertNotIn("PYTHONHOME", env_clean)
        self.assertNotIn("VIRTUAL_ENV", env_clean)
        self.assertEqual(env_clean["PYTHONNOUSERSITE"], "1")
        self.assertEqual(env_clean["PATH"], "/usr/bin")
        self.assertEqual(env_clean["OMP_NUM_THREADS"], "4")
        self.assertEqual(env_clean["CUDA_VISIBLE_DEVICES"], "")

        plan_default = {"resources": {"cpus": 2, "gpus": 1}}
        env_default = job_worker.build_child_env(base, plan_default, self.root, self.root / "work")
        self.assertEqual(env_default["PYTHONPATH"], "/some/agent/src")
        self.assertEqual(env_default["VIRTUAL_ENV"], "/some/venv")
        self.assertNotIn("PYTHONNOUSERSITE", env_default)
        self.assertNotIn("CUDA_VISIBLE_DEVICES", env_default)

    def test_descendant_pid_gpu_detection_handles_srun_different_pgid(self):
        # Build a synthetic /proc tree: child root 200 -> srun 300 -> gmx_mpi 400 (with space/parens in comm).
        proc = self.root / "proc"
        for pid, comm, ppid in [(200, "bash", 1), (300, "srun", 200), (400, "gmx (mpi)", 300), (999, "other", 1)]:
            pdir = proc / str(pid)
            pdir.mkdir(parents=True)
            (pdir / "stat").write_text(f"{pid} ({comm}) S {ppid} 1 1 0 -1\n", encoding="utf-8")

        owned = job_worker.descendant_pids(200, proc_root=proc)
        self.assertEqual(owned, {200, 300, 400})
        self.assertNotIn(999, owned)

        # Even when os.getpgid(400) != 200 (e.g. srun spawned new process group), activity() detects SM work.
        pmon_active = subprocess.CompletedProcess([], 0, "0 400 C 67 12\n", "")
        with patch("compbio_agent.job_worker.subprocess.run", return_value=pmon_active), \
             patch("os.getpgid", return_value=777):
            self.assertIs(job_worker.activity(200, proc_root=proc), True)

        # Unrelated PID 999 with different pgid is still ignored (returns None).
        pmon_other = subprocess.CompletedProcess([], 0, "0 999 C 95 20\n", "")
        with patch("compbio_agent.job_worker.subprocess.run", return_value=pmon_other), \
             patch("os.getpgid", return_value=999):
            self.assertIsNone(job_worker.activity(200, proc_root=proc))

    def test_array_task_isolates_work_directory_and_completion_receipt(self):
        attempt = self.root / "attempt"
        attempt.mkdir()
        (attempt / "work").mkdir()
        (attempt / "inputs").mkdir()
        launch = attempt / "launch.json"
        launch.write_text(json.dumps({
            "attempt_dir": str(attempt), "files": {}, "scheduler": "slurm",
            "resources": {"gpus": 0, "cpus": 1}, "interpreter": "/bin/true", "arguments": [],
            "gpu_idle_seconds": 1200, "seed": "arr-seed", "array_spec": "0-3%2",
        }))
        seen_env = {}

        class FakeChild:
            pid = 12345
            def poll(self): return 0
            def wait(self, timeout=None): return 0

        def fake_popen(cmd, cwd, env, start_new_session):
            seen_env["cwd"] = cwd
            seen_env["env"] = env
            return FakeChild()

        with patch.dict(os.environ, {"SLURM_JOB_ID": "888", "SLURM_ARRAY_TASK_ID": "2"}), \
             patch("sys.argv", ["job-worker", str(launch), digest(launch)]), \
             patch("compbio_agent.job_worker.subprocess.Popen", side_effect=fake_popen), \
             patch("compbio_agent.job_worker.signal.signal"):
            code = job_worker.main()

        self.assertEqual(code, 0)
        self.assertEqual(seen_env["cwd"], attempt / "work" / "task-2")
        self.assertEqual(seen_env["env"]["COMPBIO_ARRAY_TASK_ID"], "2")
        receipt = json.loads((attempt / "completion-2.json").read_text())
        self.assertEqual(receipt["array_task_id"], "2")
        self.assertEqual(receipt["job_id"], "888")


class ExecutionHardeningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "source"
        self.inputs.mkdir()
        (self.inputs / "step1.py").write_text("print('step1')\n", encoding="utf-8")
        (self.inputs / "step2.py").write_text("print('step2')\n", encoding="utf-8")
        (self.inputs / "protein.pdb").write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000\n", encoding="utf-8")
        self.policy = Policy(self.root / "runs", (self.inputs,), frozenset({"inspect", "prepare", "submit", "status"}))
        self.runner = RecordingRunner()
        self.executor = SlurmExecutor(self.policy, "acct_test", "work1", runner=self.runner)
        self.base_spec = {
            "schema": 1,
            "script": str(self.inputs / "step1.py"),
            "interpreter": "/usr/bin/python3",
            "inputs": {"protein.pdb": str(self.inputs / "protein.pdb")},
            "resources": {"cpus": 2, "memory_gb": 4, "minutes": 10},
            "outputs": [{"path": "result.json", "format": "json", "checks": [{"field": "ok", "op": "eq", "value": True}]}],
        }

    def _submit(self, plan):
        self.policy.authorized_plan_ids = frozenset({plan["plan_id"]})
        return self.executor.submit(plan["plan_id"])

    def _complete(self, plan, result_data=None, job_id="54321"):
        payload = plan["plan"]
        attempt = Path(payload["attempt_dir"])
        work = Path(payload["work_dir"])
        if result_data is not None:
            (work / "result.json").write_text(json.dumps(result_data), encoding="utf-8")
        (attempt / "completion.json").write_text(json.dumps({
            "seed": payload["seed"], "job_id": job_id, "scheduler": "slurm",
            "launch_sha256": payload["launch_sha256"], "exit_code": 0,
            "termination_reason": "process-exit",
        }), encoding="utf-8")

    def test_streaming_copy_and_digest_matches_sha256(self):
        src = self.inputs / "blob.bin"
        content = b"compbio-streaming-chunk-" * 50000
        src.write_bytes(content)
        dst = self.root / "staged" / "blob.bin"
        got = copy_and_digest(src, dst)
        self.assertEqual(got, hashlib.sha256(content).hexdigest())
        self.assertEqual(dst.read_bytes(), content)
        self.assertEqual(dst.stat().st_mode & 0o777, 0o400)

    def test_slurm_directives_dependency_array_qos_signal_clean_env(self):
        spec = self.base_spec | {
            "clean_env": True,
            "dependency_afterok": ["10001", "10002"],
            "array_spec": "0-9%5",
            "qos": "normal_qos",
            "signal": "B:USR1@120",
        }
        plan = self.executor.prepare_scientific(spec)
        sbatch_text = Path(plan["plan"]["script_path"]).read_text(encoding="utf-8")
        self.assertIn("#SBATCH --dependency=afterok:10001:10002", sbatch_text)
        self.assertIn("#SBATCH --array=0-9%5", sbatch_text)
        self.assertIn("#SBATCH --qos=normal_qos", sbatch_text)
        self.assertIn("#SBATCH --signal=B:USR1@120", sbatch_text)
        self.assertTrue(plan["plan"]["clean_env"])

        receipt = self._submit(plan)
        self.assertEqual(receipt["status"], "submitted")
        sbatch_args = self.runner.calls[-1][0]
        self.assertTrue(any("slurm-%A_%a.out" in a for a in sbatch_args))
        self.assertTrue(any("slurm-%A_%a.err" in a for a in sbatch_args))

    def test_invalid_directives_rejected_before_plan_creation(self):
        bad_updates = [
            {"dependency_afterok": "123;rm -rf /"},
            {"dependency_afterok": []},
            {"array_spec": "0-5\n#SBATCH --mem=999G"},
            {"qos": "bad qos!"},
            {"signal": "KILL@10"},
            {"clean_env": "yes"},
        ]
        for update in bad_updates:
            with self.subTest(update=update), self.assertRaises(PolicyError):
                self.executor.prepare_scientific(self.base_spec | update)

    def test_inputs_from_plan_chains_prior_artifact_without_editing_readable_roots(self):
        plan1 = self.executor.prepare_scientific(self.base_spec)
        self._submit(plan1)
        work1 = Path(plan1["plan"]["work_dir"])
        (work1 / "minimized.pdb").write_text("ATOM      1  CA  ALA A   1\n", encoding="utf-8")
        self._complete(plan1, {"ok": True})

        spec2 = {
            "schema": 1,
            "script": str(self.inputs / "step2.py"),
            "interpreter": "/usr/bin/python3",
            "inputs_from_plan": {"in_min.pdb": {"plan_id": plan1["plan_id"], "artifact": "minimized.pdb"}},
            "dependency_afterok": "54321",
            "resources": {"cpus": 2, "memory_gb": 4, "minutes": 5},
            "outputs": [{"path": "analysis.json", "format": "json"}],
        }
        plan2 = self.executor.prepare_scientific(spec2)
        staged_file = Path(plan2["plan"]["attempt_dir"]) / "inputs" / "in_min.pdb"
        self.assertEqual(staged_file.read_text(encoding="utf-8"), "ATOM      1  CA  ALA A   1\n")
        self.assertEqual(plan2["plan"]["inputs_from_plan"]["in_min.pdb"]["plan_id"], plan1["plan_id"])

        # Reject symlinked prior artifact and path traversal.
        (work1 / "evil_link.pdb").symlink_to(self.inputs / "protein.pdb")
        with self.assertRaises(PolicyError):
            self.executor.prepare_scientific(spec2 | {"inputs_from_plan": {"x.pdb": {"plan_id": plan1["plan_id"], "artifact": "evil_link.pdb"}}})
        with self.assertRaises(PolicyError):
            self.executor.prepare_scientific(spec2 | {"inputs_from_plan": {"x.pdb": {"plan_id": plan1["plan_id"], "artifact": "../launch.json"}}})

    def test_verify_nfs_lag_retry_and_readonly_write_report_flag(self):
        plan = self.executor.prepare_scientific(self.base_spec)
        self._submit(plan)
        attempt = Path(plan["plan"]["attempt_dir"])
        work = Path(plan["plan"]["work_dir"])
        calls = {"n": 0}

        def delayed_sleep(_delay):
            calls["n"] += 1
            if calls["n"] == 1:
                self._complete(plan, {"ok": True})

        with patch("compbio_agent.scientific_jobs.time.sleep", side_effect=delayed_sleep):
            report = self.executor.verify(plan["plan_id"], write_report=False, retry_attempts=3, retry_delay=0.01)

        self.assertEqual(report["status"], "passed")
        self.assertEqual(calls["n"], 1)
        verif_dir = self.policy.run_root / "verifications"
        self.assertFalse(verif_dir.exists() and list(verif_dir.glob("*.json")))

        # With write_report=True, a verification JSON record is written.
        report2 = self.executor.verify(plan["plan_id"], write_report=True, retry_attempts=1, retry_delay=0)
        self.assertEqual(report2["status"], "passed")
        self.assertEqual(len(list(verif_dir.glob("*.json"))), 1)

    def test_log_checks_and_output_text_assertions(self):
        spec = self.base_spec | {
            "outputs": [
                {"path": "result.json", "format": "json", "checks": [{"field": "ok", "op": "eq", "value": True}]},
                {"path": "summary.txt", "format": "text", "must_contain": ["Converged"], "must_not_contain": ["NaN"]},
            ],
            "log_checks": {
                "must_contain": ["Finished mdrun"],
                "must_not_contain": ["LINCS WARNING", "NaN"],
                "streams": ["out", "err"],
            },
        }
        plan = self.executor.prepare_scientific(spec)
        self._submit(plan)
        self._complete(plan, {"ok": True})
        attempt = Path(plan["plan"]["attempt_dir"])
        work = Path(plan["plan"]["work_dir"])
        (work / "summary.txt").write_text("Energy Converged cleanly\n", encoding="utf-8")
        (attempt / "slurm-54321.out").write_text("Step 100000\nFinished mdrun on rank 0\n", encoding="utf-8")
        (attempt / "slurm-54321.err").write_text("", encoding="utf-8")

        ok_report = self.executor.verify(plan["plan_id"], write_report=False, retry_attempts=1, retry_delay=0)
        self.assertEqual(ok_report["status"], "passed")
        self.assertEqual(ok_report["log_checks"]["status"], "passed")

        # Inject LINCS WARNING into stderr -> verification must fail cleanly.
        (attempt / "slurm-54321.err").write_text("Step 42: LINCS WARNING relative constraint deviation\n", encoding="utf-8")
        bad_report = self.executor.verify(plan["plan_id"], write_report=False, retry_attempts=1, retry_delay=0)
        self.assertEqual(bad_report["status"], "failed")
        self.assertTrue(any("LINCS WARNING" in f for f in bad_report["failures"]))

    def test_preflight_check_mock_and_slurm_paths(self):
        mock_exec = SlurmExecutor(self.policy, "example", "mock", runner=MockScheduler())
        mock_res = mock_exec.preflight_check(gpu_type="a100")
        self.assertEqual(mock_res["status"], "mock-skipped")
        self.assertTrue(mock_res["ok"])

        user = getpass.getuser()

        def ok_slurm(args, **kw):
            if args[0] == "sinfo":
                return subprocess.CompletedProcess(args, 0, "work1|up|4|idle|gpu:a100:2(S:0-1)\n", "")
            if args[0] == "sacctmgr":
                return subprocess.CompletedProcess(args, 0, f"acct_test|{user}|work1|normal\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        exec_ok = SlurmExecutor(self.policy, "acct_test", "work1", runner=RecordingRunner(ok_slurm))
        res_ok = exec_ok.preflight_check(gpu_type="a100")
        self.assertEqual(res_ok["status"], "observed")
        self.assertTrue(res_ok["ok"])
        self.assertTrue(res_ok["partition_available"])
        self.assertTrue(res_ok["account_authorized"])
        self.assertTrue(res_ok["gpu_type_observed"])

        res_missing_gpu = exec_ok.preflight_check(gpu_type="h200")
        self.assertFalse(res_missing_gpu["ok"])
        self.assertFalse(res_missing_gpu["gpu_type_observed"])

        def missing_bin(args, **kw):
            raise FileNotFoundError("sinfo not installed")

        exec_degraded = SlurmExecutor(self.policy, "acct_test", "work1", runner=RecordingRunner(missing_bin))
        res_deg = exec_degraded.preflight_check()
        self.assertEqual(res_deg["status"], "degraded")
        self.assertFalse(res_deg["ok"])
        self.assertTrue(res_deg["warnings"])


if __name__ == "__main__":
    unittest.main()
