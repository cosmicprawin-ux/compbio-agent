"""Tests for onboarding commands (init/doctor/discover-envs), env awareness, non-Slurm boundary, and setup skills."""
from __future__ import annotations

from contextlib import redirect_stdout
from email.message import Message
import hashlib
import importlib.util
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from compbio_agent.backends import LocalModel
from compbio_agent.catalog import SkillCatalog
from compbio_agent.cli import (
    build_workspace_brief,
    checked_catalog,
    handle_repl_command,
    main,
    runtime,
)
from compbio_agent.graph import _SYSTEM, _render_markdown_context, build_graph
from compbio_agent.onboarding import (
    discover_environments,
    format_doctor_report,
    format_env_brief_line,
    is_forbidden_secret_key,
    load_environments_file,
    query_environments,
    run_doctor,
    run_init,
    validate_environments_payload,
)
from compbio_agent.ui import Theme

DEMO_LIBRARY = Path(__import__("compbio_agent").__file__).with_name("demo_skills")
REPO_ROOT = Path(__file__).resolve().parents[1]


def _http_response(body_bytes: bytes, status: int = 200):
    buf = BytesIO(body_bytes)
    buf.status = status
    buf.headers = Message()
    buf.headers["Content-Type"] = "application/json"
    return buf


def _locate_paired_catalogs() -> tuple[Path | None, Path | None]:
    env_sci = os.environ.get("COMPBIO_TEST_SKILLS")
    if env_sci:
        sci = Path(env_sci).expanduser().resolve()
    else:
        cand = REPO_ROOT.parent / "compbio-skills"
        sci = cand if (cand / "catalog.json").is_file() else None
    if sci is not None and not (sci / "catalog.json").is_file():
        sci = None
    ops = REPO_ROOT / "skills"
    return sci, ops if (ops / "catalog.json").is_file() else None


class BackendAndNonSlurmBoundaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.demo_pin = hashlib.sha256((DEMO_LIBRARY / "catalog.json").read_bytes()).hexdigest()
        self.base_cfg = {
            "skills_root": str(DEMO_LIBRARY),
            "skills_catalog_sha256": self.demo_pin,
            "run_root": "./run",
        }

    def test_send_chat_template_kwargs_flag_controls_request_payload(self):
        body = json.dumps({"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]}).encode()

        # Default True preserves Gemma 4 compatibility.
        default_model = LocalModel("http://127.0.0.1:8080/v1", "gemma-4-31b-it")
        with patch.object(default_model.opener, "open", return_value=_http_response(body)) as transport:
            default_model.complete([{"role": "user", "content": "hi"}])
        sent_default = json.loads(transport.call_args.args[0].data)
        self.assertEqual(sent_default["chat_template_kwargs"], {"enable_thinking": False})

        # False omits chat_template_kwargs for Ollama / LM Studio / MLX-LM / vLLM.
        compat_model = LocalModel("http://127.0.0.1:11434/v1", "gemma4:latest", send_chat_template_kwargs=False)
        with patch.object(compat_model.opener, "open", return_value=_http_response(body)) as transport:
            compat_model.complete([{"role": "user", "content": "hi"}])
        sent_compat = json.loads(transport.call_args.args[0].data)
        self.assertNotIn("chat_template_kwargs", sent_compat)

        with self.assertRaises(ValueError):
            LocalModel("http://127.0.0.1:8080/v1", "m", send_chat_template_kwargs="no")  # type: ignore[arg-type]

        # Wired through runtime() config.
        cfg = {
            **self.base_cfg,
            "model": {
                "kind": "local",
                "base_url": "http://127.0.0.1:11434/v1",
                "name": "gemma4:latest",
                "send_chat_template_kwargs": False,
            },
        }
        rt = runtime(cfg, "compat", self.root, use_agent_skills=False)
        self.assertFalse(rt.model.send_chat_template_kwargs)

    def test_non_slurm_hides_prepare_job_and_prepare_recipe_while_allowing_workspace_writes(self):
        rdir = self.root / "recipes"
        rdir.mkdir()
        for mode, site_cfg in (
            ("mock", {"profile": "none", "scheduler": "mock"}),
            ("disabled", {"profile": "none", "scheduler": "disabled"}),
        ):
            with self.subTest(scheduler=mode):
                cfg = {**self.base_cfg, "site": site_cfg, "recipes_dir": str(rdir)}
                rt = runtime(cfg, f"local-{mode}", self.root, use_agent_skills=False)
                self.assertNotIn("prepare_job", rt.tools)
                self.assertNotIn("prepare_recipe", rt.tools)
                self.assertIn("write_workspace_file", rt.tools)
                self.assertIn("create_workspace_folder", rt.tools)

        slurm_cfg = {
            **self.base_cfg,
            "recipes_dir": str(rdir),
            "site": {
                "profile": "slurm",
                "scheduler": "slurm",
                "account": "acct",
                "partition": "part",
                "python": sys.executable,
            },
        }
        rt_slurm = runtime(slurm_cfg, "slurm-mode", self.root, use_agent_skills=False)
        self.assertIn("prepare_job", rt_slurm.tools)
        self.assertIn("prepare_recipe", rt_slurm.tools)

    def test_system_prompt_and_capability_greeting_reflect_setup_and_legal_boundaries(self):
        self.assertIn("environment YAMLs", _SYSTEM)
        self.assertIn("never execute unattended software installations", _SYSTEM.lower())
        self.assertIn("license keys", _SYSTEM.lower())

        class DummyStore:
            def __init__(self):
                self.data = {}

            def load(self):
                return dict(self.data)

            def save(self, data):
                self.data = dict(data)

        class DummyCat:
            def search(self, *a, **kw):
                return []

            def evidence(self, *a, **kw):
                return []

        g_local = build_graph(DummyCat(), DummyStore(), None, {}, {"workspace_brief": {"scheduler": "disabled"}})
        cap_local = g_local.invoke({"message": "what can you help with?"})
        self.assertIn("drafting runnable local scripts", cap_local["response"])
        self.assertIn("never execute unattended installs", cap_local["response"].lower())
        self.assertIn("license keys", cap_local["response"].lower())

        g_slurm = build_graph(DummyCat(), DummyStore(), None, {}, {"workspace_brief": {"scheduler": "slurm"}})
        cap_slurm = g_slurm.invoke({"message": "what can you help with?"})
        self.assertIn("sealed Slurm job plans", cap_slurm["response"])


class DiscoverEnvsAndInventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_secret_key_detector_rejects_credentials_and_allows_max_tokens(self):
        for bad in (
            "license_key",
            "licensekey",
            "api_key",
            "apikey",
            "OPENAI_API_KEY",
            "token",
            "hf_token",
            "secret",
            "password",
            "KEY_MODELLER",
            "modeller_key",
            "amber_license_key",
        ):
            with self.subTest(bad=bad):
                self.assertTrue(is_forbidden_secret_key(bad))
        for ok in ("max_tokens", "name", "gpu_status", "HF_HOME", "TORCH_HOME", "environments"):
            with self.subTest(ok=ok):
                self.assertFalse(is_forbidden_secret_key(ok))

    def test_discover_envs_static_scan_never_reads_secrets_and_marks_gpu_untested(self):
        envs_root = self.root / "envs"
        md_env = envs_root / "openmm-md"
        (md_env / "bin").mkdir(parents=True)
        (md_env / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
        (md_env / "bin" / "gmx").write_text("#!/bin/sh\n", encoding="utf-8")
        (md_env / "conda-meta").mkdir(parents=True)
        (md_env / "conda-meta" / "openmm-8.1.1-py311_0.json").write_text("{}", encoding="utf-8")
        (md_env / "conda-meta" / "pdbfixer-1.9-pyh1a96a4e_0.json").write_text("{}", encoding="utf-8")
        (md_env / "conda-meta" / "fair-esm-v2.0.0-py_0.json").write_text("{}", encoding="utf-8")

        dock_venv = self.root / "proj" / ".venv"
        (dock_venv / "bin").mkdir(parents=True)
        (dock_venv / "pyvenv.cfg").write_text("home = /usr/bin\n", encoding="utf-8")
        (dock_venv / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
        (dock_venv / "bin" / "vina").write_text("#!/bin/sh\n", encoding="utf-8")
        (dock_venv / "lib" / "python3.11" / "site-packages" / "rdkit-2024.3.1.dist-info").mkdir(parents=True)
        (dock_venv / "lib" / "python3.11" / "site-packages" / "fair_esm-v2.0.0.dist-info").mkdir(parents=True)

        mod_dir = self.root / "modulefiles"
        (mod_dir / "gromacs-2024").mkdir(parents=True)
        (mod_dir / "cuda-12.4").mkdir(parents=True)

        fake_env = {
            "HF_HOME": str(self.root / "hf_cache"),
            "TORCH_HOME": str(self.root / "torch_cache"),
            "MODULEPATH": str(mod_dir),
            # Secrets that MUST NEVER appear in output:
            "HF_TOKEN": "hf_super_secret_value",
            "OPENAI_API_KEY": "sk-secret",
            "KEY_MODELLER": "MODELLER-SECRET",
            "COMPBIO_MODEL_TOKEN": "bearer-secret",
            "DB_PASSWORD": "pw",
        }
        inv = discover_environments(
            env_roots=[envs_root],
            env=fake_env,
            cwd=self.root / "proj",
            home=self.root / "empty-home",
            which_fn=lambda b: f"/usr/bin/{b}" if b in ("micromamba", "sbatch") else None,
        )
        raw_text = json.dumps(inv)
        self.assertEqual(inv["gpu_status"], "untested-on-compute-node")
        self.assertNotIn("hf_super_secret_value", raw_text)
        self.assertNotIn("sk-secret", raw_text)
        self.assertNotIn("MODELLER-SECRET", raw_text)
        self.assertNotIn("bearer-secret", raw_text)
        self.assertEqual(set(inv["caches"].keys()), {"HF_HOME", "TORCH_HOME"})
        self.assertIn("gromacs-2024", inv["modules"])

        names = {e["name"]: e for e in inv["environments"]}
        self.assertIn("openmm-md", names)
        self.assertIn("openmm", names["openmm-md"]["tools"])
        self.assertIn("fair-esm", names["openmm-md"]["tools"])
        self.assertIn("gmx", names["openmm-md"]["tools"])
        self.assertIn("md", names["openmm-md"]["domains"])
        self.assertEqual(names["openmm-md"]["gpu_status"], "untested-on-compute-node")
        self.assertIn(".venv", names)
        self.assertIn("rdkit", names[".venv"]["tools"])
        self.assertIn("fair-esm", names[".venv"]["tools"])
        self.assertIn("vina", names[".venv"]["tools"])
        self.assertIn("system-path", names)

        # Sentinel CUDA_VISIBLE_DEVICES values on CPU-only Slurm jobs must NOT claim GPU allocation.
        for sentinel in ("NoDevFiles", "-1", "none", ""):
            with self.subTest(cuda_sentinel=sentinel):
                cpu_inv = discover_environments(
                    env={"SLURM_JOB_ID": "9999", "CUDA_VISIBLE_DEVICES": sentinel},
                    cwd=self.root / "proj",
                    home=self.root / "empty-home",
                    which_fn=lambda b: None,
                )
                self.assertEqual(cpu_inv["gpu_status"], "untested-on-compute-node")
        gpu_inv = discover_environments(
            env={"SLURM_JOB_ID": "9999", "SLURM_JOB_GPUS": "0"},
            cwd=self.root / "proj",
            home=self.root / "empty-home",
            which_fn=lambda b: None,
        )
        self.assertEqual(gpu_inv["gpu_status"], "slurm-gpu-allocation-unprobed")

    def test_load_environments_file_rejects_secrets_and_symlinks(self):
        bad_payloads = [
            {"schema_version": True, "environments": []},
            {"schema_version": 1, "environments": [], "api_key": "x"},
            {"schema_version": 1, "environments": [], "apikey": "x"},
            {"schema_version": 1, "environments": [{"name": "a", "kind": "conda", "license_key": "k"}]},
            {"schema_version": 1, "environments": [], "caches": {"HF_TOKEN": "t"}},
            {"schema_version": 1, "environments": [], "KEY_MODELLER": "m"},
            {"schema_version": 1, "environments": [], "password": "p"},
            {"schema_version": 1, "environments": [], "client_secret": "s"},
        ]
        for idx, payload in enumerate(bad_payloads):
            with self.subTest(idx=idx):
                with self.assertRaises(ValueError):
                    validate_environments_payload(payload)
                p = self.root / f"bad-{idx}.json"
                p.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_environments_file(p)

        real_ok = self.root / "ok.json"
        real_ok.write_text(json.dumps({"schema_version": 1, "environments": []}), encoding="utf-8")
        link = self.root / "link.json"
        link.symlink_to(real_ok)
        with self.assertRaisesRegex(ValueError, "symlink"):
            load_environments_file(link)

    def test_list_environments_strict_char_budget_and_repl_env_and_brief(self):
        # Create 35 crowded environments to stress the < 2500-char cap.
        crowded = {
            "schema_version": 1,
            "gpu_status": "untested-on-compute-node",
            "environments": [
                {
                    "name": f"compbio-env-{i:02d}",
                    "kind": "conda",
                    "path": f"/opt/envs/compbio-env-{i:02d}",
                    "python": f"/opt/envs/compbio-env-{i:02d}/bin/python",
                    "domains": ["md", "structure"] if i % 2 == 0 else ["docking", "transcriptomics"],
                    "tools": ["openmm", "gmx", "pdbfixer", "mdtraj", "rdkit", "vina", "scanpy", "salmon"],
                    "gpu_status": "untested-on-compute-node",
                }
                for i in range(35)
            ],
            "caches": {"HF_HOME": "/data/hf_cache", "TORCH_HOME": "/data/torch_cache"},
            "modules": ["gromacs/2024", "cuda/12.4"],
        }
        res = query_environments(crowded, limit=30)
        serialized = json.dumps(res, ensure_ascii=False)
        self.assertLess(len(serialized), 2500)
        self.assertTrue(res["truncated"])
        self.assertEqual(res["total_matched"], 35)

        filtered = query_environments(crowded, domain="docking", tool="vina", limit=5)
        self.assertLess(len(json.dumps(filtered, ensure_ascii=False)), 2500)
        self.assertTrue(all("docking" in e["domains"] for e in filtered["environments"]))

        # Wire into runtime(), verify tool, /env REPL, and build_workspace_brief() 1-line summary.
        env_file = self.root / "environments.json"
        env_file.write_text(json.dumps(crowded), encoding="utf-8")
        demo_pin = hashlib.sha256((DEMO_LIBRARY / "catalog.json").read_bytes()).hexdigest()
        cfg = {
            "skills_root": str(DEMO_LIBRARY),
            "skills_catalog_sha256": demo_pin,
            "run_root": "./run",
            "site": {"profile": "none", "scheduler": "disabled"},
            "environments_file": str(env_file),
        }
        rt = runtime(cfg, "env-test", self.root, use_agent_skills=False)
        self.assertIn("list_environments", rt.tools)
        tool_out = rt.tools["list_environments"](domain="md", limit=5)
        self.assertLess(len(json.dumps(tool_out, ensure_ascii=False)), 2500)
        self.assertEqual(tool_out["status"], "listed")

        brief = build_workspace_brief(rt)
        self.assertIn("env_summary", brief)
        self.assertLessEqual(len(brief["env_summary"]), 180)
        self.assertIn("list_environments", brief["env_summary"])
        rendered_ctx = _render_markdown_context({"workspace_brief": brief})
        self.assertIn("- **Environments:** ", rendered_ctx)

        _, env_out = handle_repl_command(rt, "/env md", {}, theme=Theme(False))
        self.assertIn("compbio-env-00", env_out)
        self.assertIn("untested-on-compute-node", env_out)

        # Unconfigured /env prints helpful setup guidance.
        cfg_no_env = dict(cfg)
        cfg_no_env.pop("environments_file")
        rt_no_env = runtime(cfg_no_env, "no-env", self.root, use_agent_skills=False)
        self.assertNotIn("list_environments", rt_no_env.tools)
        _, no_env_out = handle_repl_command(rt_no_env, "/env", {}, theme=Theme(False))
        self.assertIn("discover-envs", no_env_out)

        # Brief line helper stays concise
        self.assertLessEqual(len(format_env_brief_line(crowded)), 180)

        # Large caches/modules must NEVER starve matched environments, and tool-bearing envs rank ahead of empty envs.
        starve_case = {
            "schema_version": 1,
            "gpu_status": "untested-on-compute-node",
            "environments": [
                {"name": "aaa-empty-env", "kind": "conda", "domains": [], "tools": [], "python": "/opt/empty/bin/python", "gpu_status": "untested-on-compute-node"},
                {"name": "zzz-openmm-env", "kind": "conda", "domains": ["md"], "tools": ["openmm", "pdbfixer"], "python": "/opt/shared/" + ("p" * 180) + "/bin/python", "gpu_status": "untested-on-compute-node"},
            ],
            "caches": {f"CACHE_{i}": "/opt/shared/storage/" + ("c" * 300) for i in range(8)},
            "modules": [f"gromacs-2024.{i}" for i in range(12)],
        }
        starve_res = query_environments(starve_case, limit=15)
        self.assertLess(len(json.dumps(starve_res, ensure_ascii=False)), 2500)
        self.assertGreaterEqual(starve_res["returned"], 1)
        self.assertEqual(starve_res["environments"][0]["name"], "zzz-openmm-env")
        self.assertTrue(format_env_brief_line(starve_case).startswith("2 envs (zzz-openmm-env"))


class InitAndDoctorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def _mock_checked_catalog(self, root, expected=None, include_site=False, **_kw):
        return SkillCatalog(DEMO_LIBRARY, include_palmetto=include_site, expected=None)

    def test_init_creates_valid_local_and_slurm_configs_and_refuses_clobber(self):
        sci_root, _ = _locate_paired_catalogs()
        if sci_root is None:
            self.skipTest("Paired compbio-skills checkout not available")

        out_local = self.root / "compbio.local.json"
        res = run_init(
            mode="local",
            skills_root=sci_root,
            output=out_local,
            run_root=self.root / "runs",
            send_chat_template_kwargs=False,
            checked_catalog_fn=checked_catalog,
        )
        self.assertEqual(res["status"], "initialized")
        self.assertTrue(out_local.is_file())
        cfg = json.loads(out_local.read_text(encoding="utf-8"))
        self.assertEqual(cfg["site"]["scheduler"], "disabled")
        self.assertFalse(cfg["model"]["send_chat_template_kwargs"])

        # Refuses overwrite without --force, and refuses symlink output or symlink environments_file
        with self.assertRaisesRegex(ValueError, "overwrite"):
            run_init(mode="local", skills_root=sci_root, output=out_local, checked_catalog_fn=checked_catalog)
        sym_cfg = self.root / "sym.json"
        sym_cfg.symlink_to(out_local)
        with self.assertRaisesRegex(ValueError, "symlink"):
            run_init(mode="local", skills_root=sci_root, output=sym_cfg, force=True, checked_catalog_fn=checked_catalog)
        real_envs = self.root / "real_envs.json"
        real_envs.write_text(
            json.dumps({"schema_version": 1, "environments": [], "caches": {}, "modules": []}),
            encoding="utf-8",
        )
        sym_envs = self.root / "sym_envs.json"
        sym_envs.symlink_to(real_envs)
        with self.assertRaisesRegex(ValueError, "symlink"):
            run_init(
                mode="local",
                skills_root=sci_root,
                output=self.root / "via_sym_env.json",
                environments_file=sym_envs,
                checked_catalog_fn=checked_catalog,
            )

        # Slurm mode with --force
        out_slurm = self.root / "compbio.slurm.json"
        res_slurm = run_init(
            mode="slurm",
            skills_root=sci_root,
            output=out_slurm,
            account="myacct",
            partition="work1",
            checked_catalog_fn=checked_catalog,
        )
        self.assertEqual(res_slurm["mode"], "slurm")
        cfg_slurm = json.loads(out_slurm.read_text(encoding="utf-8"))
        self.assertEqual(cfg_slurm["site"]["scheduler"], "slurm")
        self.assertFalse(cfg_slurm["site"]["enable_real_submission"])

        # Rejects Python < 3.11
        with self.assertRaisesRegex(ValueError, "Python >= 3.11"):
            run_init(
                mode="local",
                skills_root=sci_root,
                output=self.root / "py310.json",
                python_version=(3, 10, 12),
                checked_catalog_fn=checked_catalog,
            )

    def test_doctor_checks_all_surfaces_and_avoids_login_gpu_probe(self):
        sci_root, _ = _locate_paired_catalogs()
        if sci_root is None:
            self.skipTest("Paired compbio-skills checkout not available")

        env_file = self.root / "environments.json"
        env_file.write_text(json.dumps({"schema_version": 1, "environments": []}), encoding="utf-8")
        cfg_path = self.root / "compbio.local.json"
        run_init(
            mode="slurm",
            skills_root=sci_root,
            output=cfg_path,
            account="REPLACE_WITH_ACCOUNT",
            partition="REPLACE_WITH_PARTITION",
            environments_file=env_file,
            checked_catalog_fn=checked_catalog,
        )

        # Simulate Slurm login node + proxy var + reachable model server
        report = run_doctor(
            config_path=cfg_path,
            env={"HTTP_PROXY": "http://proxy.example:3128"},
            which_fn=lambda b: f"/usr/bin/{b}" if b in ("sbatch", "squeue") else None,
            probe_model_fn=lambda url, env=None: ("pass", f"Reachable at {url}"),
            checked_catalog_fn=checked_catalog,
        )
        self.assertTrue(report["ok"])
        by_name = {c["name"]: c for c in report["checks"]}
        self.assertEqual(by_name["python"]["status"], "pass")
        self.assertEqual(by_name["catalogs"]["status"], "pass")
        self.assertEqual(by_name["proxy_hygiene"]["status"], "warn")
        self.assertEqual(by_name["model_server"]["status"], "pass")
        self.assertEqual(by_name["slurm"]["status"], "warn")
        self.assertEqual(by_name["environments_file"]["status"], "pass")
        if sys.platform != "darwin":
            self.assertIn("login node", by_name["hardware"]["detail"].lower())

        formatted = format_doctor_report(report)
        self.assertIn("CompBio Agent Doctor", formatted)
        self.assertIn("[PASS] catalogs:", formatted)

        # Corrupt environments_file with a forbidden secret key -> doctor fails cleanly
        env_file.write_text(json.dumps({"schema_version": 1, "environments": [], "api_key": "leak"}), encoding="utf-8")
        bad_report = run_doctor(
            config_path=cfg_path,
            skip_model=True,
            which_fn=lambda b: f"/usr/bin/{b}" if b in ("sbatch", "squeue") else None,
            checked_catalog_fn=checked_catalog,
        )
        self.assertFalse(bad_report["ok"])
        bad_by_name = {c["name"]: c for c in bad_report["checks"]}
        self.assertEqual(bad_by_name["environments_file"]["status"], "fail")

        # Malformed config types and secret keys in config fail cleanly without AttributeError
        malformed_cfg = self.root / "malformed.json"
        malformed_cfg.write_text(json.dumps({"skills_root": str(sci_root), "site": "slurm", "model": "local"}), encoding="utf-8")
        mal_report = run_doctor(config_path=malformed_cfg, checked_catalog_fn=checked_catalog)
        self.assertFalse(mal_report["ok"])
        mal_by_name = {c["name"]: c for c in mal_report["checks"]}
        self.assertEqual(mal_by_name["site"]["status"], "fail")
        self.assertEqual(mal_by_name["model_server"]["status"], "fail")

        secret_cfg = self.root / "secret.json"
        secret_cfg.write_text(json.dumps({"skills_root": str(sci_root), "api_key": "nope"}), encoding="utf-8")
        sec_report = run_doctor(config_path=secret_cfg, checked_catalog_fn=checked_catalog)
        self.assertFalse(sec_report["ok"])
        self.assertEqual({c["name"]: c for c in sec_report["checks"]}["config"]["status"], "fail")

        # Sentinel CUDA_VISIBLE_DEVICES=NoDevFiles on CPU-only Slurm job must not claim GPU allocation
        if sys.platform != "darwin":
            cpu_job_rep = run_doctor(
                env={"SLURM_JOB_ID": "42", "CUDA_VISIBLE_DEVICES": "NoDevFiles"},
                which_fn=lambda b: "/usr/bin/nvidia-smi" if b == "nvidia-smi" else None,
                checked_catalog_fn=checked_catalog,
            )
            hw_check = {c["name"]: c for c in cpu_job_rep["checks"]}["hardware"]
            self.assertNotEqual(hw_check["status"], "pass")
            gpu_job_rep = run_doctor(
                env={"SLURM_JOB_ID": "42", "SLURM_JOB_GPUS": "0"},
                which_fn=lambda b: None,
                checked_catalog_fn=checked_catalog,
            )
            gpu_hw = {c["name"]: c for c in gpu_job_rep["checks"]}["hardware"]
            self.assertEqual(gpu_hw["status"], "pass")

    def test_cli_init_discover_envs_and_doctor_end_to_end(self):
        sci_root, _ = _locate_paired_catalogs()
        if sci_root is None:
            self.skipTest("Paired compbio-skills checkout not available")

        env_out = self.root / "cli-envs.json"
        cfg_out = self.root / "cli-config.json"

        buf1 = StringIO()
        with redirect_stdout(buf1):
            rc1 = main(["discover-envs", "--output", str(env_out), "--json"])
        self.assertEqual(rc1, 0)
        self.assertEqual(json.loads(buf1.getvalue())["status"], "discovered")
        self.assertTrue(env_out.is_file())

        buf2 = StringIO()
        with redirect_stdout(buf2):
            rc2 = main([
                "init",
                "--mode", "local",
                "--skills-root", str(sci_root),
                "--output", str(cfg_out),
                "--environments-file", str(env_out),
                "--model-kind", "none",
                "--json",
            ])
        self.assertEqual(rc2, 0)
        self.assertEqual(json.loads(buf2.getvalue())["status"], "initialized")

        buf3 = StringIO()
        with redirect_stdout(buf3):
            rc3 = main(["doctor", "--config", str(cfg_out), "--json"])
        self.assertEqual(rc3, 0)
        doc_json = json.loads(buf3.getvalue())
        self.assertTrue(doc_json["ok"])

        # discover-envs refuses symlink --output
        sym_env = self.root / "sym-env.json"
        sym_env.symlink_to(env_out)
        with self.assertRaises(SystemExit) as cm:
            main(["discover-envs", "--output", str(sym_env)])
        self.assertEqual(cm.exception.code, 2)


class SetupSkillRetrievalAndAdversarialRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sci_root, cls.ops_root = _locate_paired_catalogs()
        if cls.sci_root is None or cls.ops_root is None:
            raise unittest.SkipTest("Paired catalogs not available")
        cls.catalog = SkillCatalog(cls.sci_root, include_palmetto=True, agent_root=cls.ops_root)

    def test_all_seven_setup_skills_and_both_workflows_retrieve_cleanly(self):
        setup_queries = [
            ("How do I install CompBio Agent and serve a GGUF model with llama-server or Ollama?", "compbio-agent-onboarding-and-serving"),
            ("Isolate environments with micromamba, uv, Apptainer, and discover-envs", "environment-isolation-and-packaging-setup"),
            ("Install OpenMM, GROMACS with CMake CUDA, and AmberTools in mamba", "md-engines-environment-setup"),
            ("Install Boltz-2 and configure HF_HOME TORCH_HOME offline cache for ESM-2 and ColabFold", "structure-prediction-and-plm-weights-setup"),
            ("Install RDKit, Meeko, AutoDock Vina, and GNINA with conda-forge and bioconda", "docking-and-cheminformatics-setup"),
            ("Install Scanpy and DESeq2 Bioconductor in separate conda environments with R_LIBS_USER", "transcriptomics-r-python-setup"),
            ("How do I get a license for Schrodinger Maestro, MODELLER, or Gaussian and what are open-source alternatives?", "licensed-compbio-software-navigation"),
        ]
        for query, expected_id in setup_queries:
            with self.subTest(expected=expected_id):
                hits = self.catalog.search(query, limit=4)
                top2 = [h["id"] for h in hits[:2]]
                self.assertIn(expected_id, top2, f"Query={query!r} got {[(h['id'], h['retrieval_score']) for h in hits]}")

        wf1 = self.catalog.find_workflows("Bootstrap CompBio Agent init doctor and local llama-server serving", limit=3)
        self.assertTrue(wf1)
        self.assertEqual(wf1[0]["id"], "bootstrap-agent-and-local-llm")

        wf2 = self.catalog.find_workflows("Provision isolated Conda Mamba environment YAMLs and navigate licensed software", limit=3)
        self.assertTrue(wf2)
        self.assertEqual(wf2[0]["id"], "provision-scientific-environment")

    def test_adversarial_scientific_queries_are_not_hijacked_by_setup_skills(self):
        # Generic scientific terms like "setup", "build", "weights", "environment" MUST stay scientific at Rank #1.
        setup_ids = {
            "compbio-agent-onboarding-and-serving",
            "environment-isolation-and-packaging-setup",
            "md-engines-environment-setup",
            "structure-prediction-and-plm-weights-setup",
            "docking-and-cheminformatics-setup",
            "transcriptomics-r-python-setup",
            "licensed-compbio-software-navigation",
        }
        adversarial = [
            "OpenMM system setup and solvation",
            "Build membrane protein bilayer in CHARMM-GUI",
            "ESM-2 residue embeddings and token pooling",
            "AlphaFold3 prediction workflow confidence ipTM",
            "AutoDock Vina ligand docking and receptor intake",
            "Bulk RNA-seq differential expression with DESeq2",
            "PyRosetta structure scripting and Rosetta pose preparation",
            "GROMACS system preparation solvation and ions",
            "Alchemical free energy setup with FEP and Lomap",
            "Homology modeling template alignment with MODELLER",
            "Gaussian accelerated molecular dynamics GaMD boost potential",
        ]
        for query in adversarial:
            with self.subTest(query=query):
                hits = self.catalog.search(query, limit=3)
                self.assertTrue(hits)
                self.assertEqual(
                    hits[0]["layer"],
                    "scientific",
                    f"Scientific query {query!r} was hijacked by {hits[0]['id']} ({hits[0]['layer']})",
                )
                self.assertNotIn(hits[0]["id"], setup_ids)

        # Licensing queries for Gaussian/ORCA/MODELLER still resolve cleanly without broad method aliases.
        lic_hits = self.catalog.search("How do I get an academic license for Gaussian or ORCA?", limit=2)
        self.assertTrue(lic_hits)
        self.assertEqual(lic_hits[0]["id"], "licensed-compbio-software-navigation")


class ComplianceValidatorTests(unittest.TestCase):
    def test_repo_compliance_catches_secrets_and_unofficial_mirrors(self):
        spec = importlib.util.spec_from_file_location("val_lib", REPO_ROOT / "scripts" / "validate_skill_libraries.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # Real repo passes cleanly
        self.assertEqual(mod.check_repo_compliance(REPO_ROOT), [])

        # Synthetic violations are caught (including quoted YAML keys, list-dict YAML keys, and concatenated variants)
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td)
            (fake / "examples" / "environments").mkdir(parents=True)
            (fake / "skills").mkdir(parents=True)
            (fake / "examples" / "bad.json").write_text(json.dumps({"model": {"max_tokens": 512, "api_key": "nope", "licensekey": "k"}}), encoding="utf-8")
            (fake / "examples" / "environments" / "bad.yml").write_text('name: x\n"license_key": abc\n', encoding="utf-8")
            (fake / "examples" / "environments" / "bad2.yml").write_text("- token: secret-value\n", encoding="utf-8")
            (fake / "skills" / "mirror.md").write_text("Download weights from https://mega.nz/file/fake\n", encoding="utf-8")
            errs = mod.check_repo_compliance(fake)
            self.assertEqual(len(errs), 5, f"Expected 5 compliance errors, got {errs}")
            self.assertTrue(any("api_key" in e for e in errs))
            self.assertTrue(any("licensekey" in e for e in errs))
            self.assertTrue(any("bad.yml" in e for e in errs))
            self.assertTrue(any("bad2.yml" in e for e in errs))
            self.assertTrue(any("mega.nz" in e for e in errs))

        # Verify serving scripts pass bash -n and work with empty EXTRA_ARGS under set -u
        import subprocess
        for script_name in ("llama-server-macos-metal.sh", "llama-server-linux-gpu.sh", "llama-server-hpc-slurm.sbatch"):
            sp = REPO_ROOT / "examples" / "serving" / script_name
            syntax = subprocess.run(["bash", "-n", str(sp)], capture_output=True, text=True)
            self.assertEqual(syntax.returncode, 0, syntax.stderr)
            txt = sp.read_text(encoding="utf-8")
            self.assertIn('${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}', txt)
            dry = subprocess.run(
                ["bash", str(sp)],
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "COMPBIO_GEMMA_MODEL": "/tmp/fake.gguf", "LLAMA_SERVER": "true"},
                capture_output=True,
                text=True,
            )
            self.assertEqual(dry.returncode, 0, f"{script_name} failed with empty EXTRA_ARGS: {dry.stderr}")


if __name__ == "__main__":
    unittest.main()
