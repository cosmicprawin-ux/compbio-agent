"""Unit and security tests for AlphaFold Kinome, --requeue, <think> streaming, and opt-in Workspace RAG."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from compbio_agent import bio_tools
from compbio_agent.backends import BackendError, LocalModel, _ThinkingStreamFilter, _split_thinking_content
from compbio_agent.cli import main as cli_main, runtime
from compbio_agent.policy import Policy, PolicyError
from compbio_agent.public_docs import PublicDocs
from compbio_agent.recipes import RecipeRegistry
from compbio_agent.scheduler import MockScheduler, SlurmExecutor, sbatch_directives
from compbio_agent.workspace_rag import (
    EmbeddingClient,
    EmbeddingsError,
    WorkspaceDocIndex,
    parse_embeddings_config,
)


def _sse_stream(chunks: list[dict | str]):
    lines = []
    for item in chunks:
        if isinstance(item, str):
            lines.append(f"data: {item}\n\n".encode("utf-8"))
        else:
            lines.append(("data: " + json.dumps(item) + "\n\n").encode("utf-8"))

    class _FakeResp:
        def __iter__(self):
            return iter(lines)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    return _FakeResp()


def _json_resp(payload: dict):
    raw = json.dumps(payload).encode("utf-8")

    class _FakeResp:
        def read(self, n=-1):
            return raw[:n] if n >= 0 else raw

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    return _FakeResp()


class AlphaFoldKinomeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.policy = Policy(self.root / "runs", (), frozenset({"inspect", "network"}))

    def test_site_protein_and_kinase_queries_and_tyrosine_rejection(self):
        site_payload = {
            "results": [
                {
                    "substrate_accession": "O00267",
                    "substrate_description": "Transcription elongation factor SPT5",
                    "unp_residue_number": 775,
                    "unp_residue_name": "T",
                    "site_prediction_confidence": 2.4312,
                    "confidence_classification": "high",
                    "kinases": [
                        {"kinase_accession": "P50750", "kinase_name": "CDK9", "kinase_family": "CDK", "kinase_group": "CMGC", "score": 0.41},
                        {"kinase_accession": "P06493", "kinase_name": "CDK1", "kinase_family": "CDK", "kinase_group": "CMGC", "score": 0.35},
                    ],
                }
            ]
        }
        seen = {}

        def fake_get(url, **kwargs):
            seen["url"] = url
            seen["kwargs"] = kwargs
            return {
                "source_url": url,
                "content_type": "application/json",
                "bytes": 1024,
                "sha256": "0" * 64,
                "retrieved_utc": "2026-12-30T00:00:00+00:00",
                "data": json.dumps(site_payload).encode("utf-8"),
            }

        with patch.object(bio_tools, "pinned_https_get", side_effect=fake_get):
            res = bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "O00267:T775", enabled=True)
        self.assertEqual(seen["url"], "https://alphafold.ebi.ac.uk/api/kinase-annotations/O00267?residue=775")
        # Query-string form (e.g. O00267?residue=775) also normalizes cleanly
        with patch.object(bio_tools, "pinned_https_get", side_effect=fake_get):
            res_qs = bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "O00267?residue=775", enabled=True)
        self.assertEqual(seen["url"], "https://alphafold.ebi.ac.uk/api/kinase-annotations/O00267?residue=775")
        self.assertEqual(res_qs["record"]["sites"][0]["top_kinases"][0]["kinase_name"], "CDK9")
        self.assertEqual(seen["kwargs"]["allowed_hosts"], frozenset({"alphafold.ebi.ac.uk"}))
        self.assertEqual(seen["kwargs"]["max_bytes"], 512_000)
        self.assertEqual(res["record"]["query_mode"], "site")
        self.assertEqual(res["record"]["sites"][0]["site_1idx"], "T775")
        self.assertEqual(res["record"]["sites"][0]["etd10"], 2.431)
        self.assertEqual(res["record"]["sites"][0]["top_kinases"][0]["kinase_name"], "CDK9")
        self.assertIn("CC BY-NC 4.0", res["record"]["license"])

        # Protein default -> ?confidence_threshold=high
        with patch.object(bio_tools, "pinned_https_get", side_effect=fake_get):
            bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "O00267", enabled=True)
        self.assertEqual(seen["url"], "https://alphafold.ebi.ac.uk/api/kinase-annotations/O00267?confidence_threshold=high")

        # Kinase substrates mode -> api/kinase-substrates/P50750
        sub_payload = {
            "total": 120,
            "results": [
                {
                    "substrate_accession": "O00267",
                    "substrate_description": "SPT5",
                    "is_afdb_entry": True,
                    "sites": [
                        {"residue": "T", "residue_number": 775, "kinase_score": 0.41, "site_prediction_confidence": 2.43, "confidence_classification": "high"}
                    ],
                }
            ],
        }

        def fake_sub_get(url, **kwargs):
            seen["url"] = url
            return {
                "source_url": url,
                "content_type": "application/json",
                "bytes": 512,
                "sha256": "1" * 64,
                "retrieved_utc": "2026-12-30T00:00:00+00:00",
                "data": json.dumps(sub_payload).encode("utf-8"),
            }

        with patch.object(bio_tools, "pinned_https_get", side_effect=fake_sub_get):
            sub_res = bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "kinase:P50750:very_high", enabled=True)
        self.assertEqual(
            seen["url"],
            "https://alphafold.ebi.ac.uk/api/kinase-substrates/P50750?limit=10&confidence_threshold=very%20high",
        )
        self.assertEqual(sub_res["record"]["query_mode"], "kinase_substrates")
        self.assertEqual(sub_res["record"]["substrates"][0]["top_sites"][0]["site_1idx"], "T775")

        # Tyrosine (Y) is explicitly rejected
        with self.assertRaisesRegex(ValueError, "tyrosine"):
            bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "O00267:Y775", enabled=True)
        # Disabled by default
        with self.assertRaises(PolicyError):
            bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "O00267:775", enabled=False)

    def test_alphafold_kinome_auto_narrowing_and_residue_mismatch_warning(self):
        site_payload = {
            "results": [
                {
                    "substrate_accession": "O00267",
                    "substrate_description": "SPT5",
                    "unp_residue_number": 775,
                    "unp_residue_name": "T",
                    "site_prediction_confidence": 2.43,
                    "confidence_classification": "high",
                    "kinases": [{"kinase_accession": "P50750", "kinase_name": "CDK9", "kinase_family": "CDK", "kinase_group": "CMGC", "score": 0.41}],
                }
            ]
        }
        # Residue letter mismatch (requested S775, AFDB has T775) emits explicit warning
        with patch.object(
            bio_tools,
            "pinned_https_get",
            return_value={
                "source_url": "https://alphafold.ebi.ac.uk/api/kinase-annotations/O00267?residue=775",
                "content_type": "application/json",
                "bytes": 1024,
                "sha256": "0" * 64,
                "retrieved_utc": "2026-12-30T00:00:00+00:00",
                "data": json.dumps(site_payload).encode("utf-8"),
            },
        ):
            res = bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "O00267:S775", enabled=True)
        self.assertIn("residue_mismatch_warning", res["record"])
        self.assertIn("S775", res["record"]["residue_mismatch_warning"])
        self.assertIn("T775", res["record"]["residue_mismatch_warning"])

        # Default bare ACC auto-narrows from high -> very high when high exceeds 4 MB cap
        calls = []

        def fake_large_protein(url, **kwargs):
            calls.append(url)
            if "confidence_threshold=high" in url:
                raise PolicyError("Public API response exceeds the 4000000-byte limit")
            return {
                "source_url": url,
                "content_type": "application/json",
                "bytes": 2048,
                "sha256": "2" * 64,
                "retrieved_utc": "2026-12-30T00:00:00+00:00",
                "data": json.dumps(site_payload).encode("utf-8"),
            }

        with patch.object(bio_tools, "pinned_https_get", side_effect=fake_large_protein):
            narrowed = bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "P10636", enabled=True)
        self.assertEqual(len(calls), 2)
        self.assertIn("confidence_threshold=very%20high", calls[1])
        self.assertEqual(narrowed["record"]["auto_narrowed_tier"], "very high")

        # Explicit low tier overflow raises actionable hint
        with patch.object(
            bio_tools,
            "pinned_https_get",
            side_effect=PolicyError("Public API response exceeds the 4000000-byte limit"),
        ):
            with self.assertRaisesRegex(PolicyError, "O00267:very_high"):
                bio_tools.fetch_bio_record(self.policy, "alphafold_kinome", "O00267:low", enabled=True)


class SlurmRequeueAndRecipeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.script = self.inputs / "run.py"
        self.script.write_text("print('ok')\n", encoding="utf-8")
        self.policy = Policy(self.root / "runs", (self.inputs,), frozenset({"inspect", "prepare", "status"}))

    def test_requeue_directive_and_scientific_job_spec(self):
        lines_off = sbatch_directives(job_name="t", account="a", partition="p", cpus=2, memory_gb=4, minutes=10)
        self.assertNotIn("#SBATCH --requeue", lines_off)
        lines_on = sbatch_directives(job_name="t", account="a", partition="p", cpus=2, memory_gb=4, minutes=10, requeue=True)
        self.assertIn("#SBATCH --requeue", lines_on)
        with self.assertRaises(PolicyError):
            sbatch_directives(job_name="t", account="a", partition="p", cpus=2, memory_gb=4, minutes=10, requeue="yes")  # type: ignore

        fake_runner = lambda args, **kw: subprocess.CompletedProcess(args, 0, "", "")
        exec_slurm = SlurmExecutor(self.policy, "acct", "work1", "/usr/bin/python3", runner=fake_runner)
        plan = exec_slurm.prepare_scientific({
            "schema": 1,
            "job_name": "requeue-test",
            "script": str(self.script),
            "interpreter": "/usr/bin/python3",
            "requeue": True,
            "resources": {"cpus": 2, "memory_gb": 4, "minutes": 15, "gpus": 0},
            "outputs": [{"path": "out.json", "format": "json"}],
        })
        self.assertTrue(plan["plan"]["requeue"])
        sbatch_text = Path(plan["plan"]["script_path"]).read_text(encoding="utf-8")
        self.assertIn("#SBATCH --requeue", sbatch_text)

        # Reject non-boolean requeue
        with self.assertRaises(PolicyError):
            exec_slurm.prepare_scientific({
                "schema": 1,
                "script": str(self.script),
                "requeue": 1,
                "outputs": [{"path": "out.json"}],
            })

    def test_cellgemma_example_recipe_loads_and_validates(self):
        repo_root = Path(__file__).resolve().parents[1]
        recipes_dir = repo_root / "examples" / "recipes"
        reg = RecipeRegistry(recipes_dir)
        listed = reg.list_recipes("transcriptomics")
        ids = [r["id"] for r in listed]
        self.assertIn("cellgemma-perturb", ids)
        spec = reg.build_spec("cellgemma-perturb", {
            "model_dir": "/models/cellgemma-e4b",
            "perturbation_text": "Drug name: Panobinostat",
            "requeue": True,
        })
        self.assertTrue(spec["requeue"])
        self.assertEqual(spec["resources"]["gpu_type"], "a100")


class ThinkTagAndStreamingSuppressionTests(unittest.TestCase):
    def test_think_tags_extracted_and_unclosed_rejected(self):
        vis, reason = _split_thinking_content("<think>step 1\nstep 2</think>\nFinal answer.", "", False)
        self.assertEqual(vis, "Final answer.")
        self.assertEqual(reason, "step 1\nstep 2")

        vis2, reason2 = _split_thinking_content("<think>a</think>Hello <think>b</think>world", "prior", True)
        self.assertEqual(vis2, "Hello world")
        self.assertEqual(reason2, "prior\na\nb")

        with self.assertRaises(BackendError):
            _split_thinking_content("<think>unterminated reasoning", "", True)
        with self.assertRaises(BackendError):
            _split_thinking_content("stray closing</think>", "", False)
        with self.assertRaises(BackendError):
            _split_thinking_content("Hello <channel|> world", "", False)
        with self.assertRaises(BackendError):
            _split_thinking_content("<think>outer <think>inner</think> leak", "", True)

    def test_stateful_sse_filter_suppresses_chunk_split_thoughts_and_markers(self):
        backend = LocalModel("http://127.0.0.1:8080/v1", "test-model")
        # Split <think>...</think> across 1-2 character SSE chunks!
        raw_text = "<think>internal secret</think>\nVisible reply: 42."
        chunks = [
            {"choices": [{"delta": {"content": raw_text[i:i + 2]}, "finish_reason": None}]}
            for i in range(0, len(raw_text), 2)
        ] + [{"choices": [{"delta": {}, "finish_reason": "stop"}]}, "[DONE]"]
        streamed: list[str] = []
        with patch.object(backend.opener, "open", return_value=_sse_stream(chunks)):
            res = backend.complete([{"role": "user", "content": "q"}], stream=True, on_token=streamed.append)
        self.assertEqual("".join(streamed), "Visible reply: 42.")
        self.assertEqual(res["content"], "Visible reply: 42.")
        self.assertEqual(res["reasoning_content"], "internal secret")

        # Split <|channel>thought...<channel|> across arbitrary chunks with enable_thinking=True
        raw_gemma = "<|channel>thought\nprivate plan<channel|>Done!"
        gemma_chunks = [
            {"choices": [{"delta": {"content": ch}, "finish_reason": None}]} for ch in raw_gemma
        ] + [{"choices": [{"delta": {}, "finish_reason": "stop"}]}, "[DONE]"]
        streamed2: list[str] = []
        with patch.object(backend.opener, "open", return_value=_sse_stream(gemma_chunks)):
            res2 = backend.complete(
                [{"role": "user", "content": "q"}], stream=True, enable_thinking=True, on_token=streamed2.append
            )
        self.assertEqual("".join(streamed2), "Done!")
        self.assertEqual(res2["content"], "Done!")
        self.assertEqual(res2["reasoning_content"], "private plan")

        # Raw tool marker split across chunks must never leak before BackendError
        flt = _ThinkingStreamFilter()
        out = flt.feed("Hi <|tool_") + flt.feed("call>bad") + flt.flush()
        self.assertEqual(out, "Hi ")

    def test_public_docs_user_agent_updated(self):
        docs = PublicDocs(["https://example.org/doc.txt"])
        seen_headers = {}

        class _FakeConn:
            def __init__(self, host, addr, timeout=15):
                pass

            def request(self, method, target, headers=None):
                seen_headers.update(headers or {})

            def getresponse(self):
                class _R:
                    status = 200
                    headers = type("H", (), {"get_content_type": lambda self: "text/plain"})()
                    def read(self, n): return b"hello doc"
                    def __enter__(self): return self
                    def __exit__(self, *a): return False
                return _R()

            def close(self):
                pass

        with patch("compbio_agent.public_docs.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]), \
             patch("compbio_agent.public_docs._PinnedHTTPSConnection", _FakeConn):
            docs.read("https://example.org/doc.txt")
        self.assertEqual(seen_headers.get("User-Agent"), "CompBioAgent/0.5")


class WorkspaceRAGTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.docs_dir = self.root / "docs"
        self.docs_dir.mkdir()
        (self.docs_dir / "md_protocol.md").write_text(
            "# MD Protocol\nResume GROMACS production trajectories using prod.cpt with -cpi and -noappend.\n",
            encoding="utf-8",
        )
        (self.docs_dir / "cell_notes.md").write_text(
            "# Perturbation Notes\nEvaluate Panobinostat transcriptional shifts with CellGemma and ExpressionDecoder.\n",
            encoding="utf-8",
        )
        # Binary file must be skipped cleanly
        (self.docs_dir / "binary.log").write_bytes(b"\x00\x01\x02binary")
        # Symlink escaping readable_roots must be skipped cleanly
        secret = self.root / "outside.txt"
        secret.write_text("TOP SECRET OUTSIDE", encoding="utf-8")
        (self.docs_dir / "escape.txt").symlink_to(secret)
        self.policy = Policy(self.root / "runs", (self.docs_dir,), frozenset({"inspect"}))

    def _fake_embed_batch(self, texts: list[str]) -> list[list[float]]:
        vecs = []
        for t in texts:
            low = t.lower()
            v = [
                1.0 if any(k in low for k in ("gromacs", "trajectory", "checkpoint", "md")) else 0.05,
                1.0 if any(k in low for k in ("cellgemma", "panobinostat", "perturbation", "transcriptional", "hdac")) else 0.05,
                0.1,
            ]
            vecs.append(v)
        return vecs

    def test_security_rejects_non_loopback_and_opt_in_default_disabled(self):
        with self.assertRaises(ValueError):
            parse_embeddings_config({"enabled": True, "base_url": "https://api.example.com/v1"})
        with self.assertRaises(ValueError):
            parse_embeddings_config({"enabled": True, "index_path": "../escape.sqlite3"})
        cfg_off = parse_embeddings_config(None)
        self.assertFalse(cfg_off.enabled)

    def test_index_search_incremental_and_bm25_fallback(self):
        cfg = parse_embeddings_config({
            "enabled": True,
            "base_url": "http://127.0.0.1:8081/v1",
            "model": "embeddinggemma-2",
        })
        client = EmbeddingClient(cfg.base_url, cfg.model)
        idx = WorkspaceDocIndex(self.policy, cfg, client=client)

        with patch.object(client, "embed", side_effect=self._fake_embed_batch):
            res1 = idx.index_workspace()
            self.assertEqual(res1["files_indexed"], 2)
            self.assertEqual(res1["embedding_dim"], 3)

            # Incremental re-index skips unchanged files
            res2 = idx.index_workspace()
            self.assertEqual(res2["files_indexed"], 0)
            self.assertEqual(res2["files_skipped_unchanged"], 2)

            # Pure semantic query ("HDAC inhibitor" has 0 lexical overlap with cell_notes.md!)
            hit = idx.search("HDAC inhibitor response", limit=2)
            self.assertEqual(hit["search_mode"], "hybrid")
            self.assertEqual(hit["results"][0]["path"], "cell_notes.md")
            # Symlinked outside file was never indexed
            all_paths = [r["path"] for r in hit["results"]]
            self.assertNotIn("escape.txt", all_paths)

        # Graceful BM25 fallback when local embedding server is offline
        with patch.object(client, "embed", side_effect=EmbeddingsError("connection refused")):
            fb = idx.search("GROMACS checkpoint prod.cpt", limit=2)
        self.assertEqual(fb["search_mode"], "bm25_fallback")
        self.assertIn("warning", fb)
        self.assertEqual(fb["results"][0]["path"], "md_protocol.md")

    def test_cli_index_docs_cross_session_visibility_and_isolation(self):
        demo_skills = Path(__file__).resolve().parents[1] / "src" / "compbio_agent" / "demo_skills"
        demo_sha = json.loads((demo_skills / "catalog.json").read_text(encoding="utf-8"))
        import hashlib
        skills_sha = hashlib.sha256((demo_skills / "catalog.json").read_bytes()).hexdigest()
        cfg_obj = {
            "skills_root": str(demo_skills),
            "skills_catalog_sha256": skills_sha,
            "run_root": str(self.root / "cli_runs"),
            "readable_roots": [str(self.docs_dir)],
            "embeddings": {
                "enabled": True,
                "base_url": "http://127.0.0.1:8081/v1",
                "model": "embeddinggemma-2",
            },
        }
        cfg_path = self.root / "cfg.json"
        cfg_path.write_text(json.dumps(cfg_obj), encoding="utf-8")

        # Write a private file inside session "default"'s isolated workspace
        rt_default = runtime(cfg_obj, "default", self.root, use_agent_skills=False)
        rt_default.policy.write_workspace_file("private_default.md", "PRIVATE DEFAULT SESSION SECRET TOKEN\n")

        # Invoke the real CLI `index-docs` (defaults to --session default)
        buf = io.StringIO()
        with patch.object(EmbeddingClient, "embed", side_effect=self._fake_embed_batch), \
             patch("sys.stdout", buf):
            rc = cli_main(["index-docs", "--config", str(cfg_path), "--json"])
        self.assertEqual(rc, 0)
        cli_out = json.loads(buf.getvalue())
        self.assertEqual(cli_out["status"], "indexed")
        self.assertEqual(cli_out["files_indexed"], 3)

        # Open a DIFFERENT session ("compbio", matching ~/compbio-agent default):
        # readable_roots docs MUST be visible, while "default"'s private workspace MUST NOT leak!
        rt_compbio = runtime(cfg_obj, "compbio", self.root, use_agent_skills=False)
        self.assertIn("search_workspace_docs", rt_compbio.tools)
        with patch.object(EmbeddingClient, "embed", side_effect=self._fake_embed_batch):
            hit = rt_compbio.tools["search_workspace_docs"]("GROMACS checkpoint prod.cpt", limit=5)
            self.assertEqual(hit["status"], "matched")
            self.assertEqual(hit["search_mode"], "hybrid")
            self.assertEqual(hit["results"][0]["path"], "md_protocol.md")
            leak = rt_compbio.tools["search_workspace_docs"]("PRIVATE DEFAULT SESSION SECRET TOKEN", limit=5)
            self.assertNotIn("private_default.md", [r["path"] for r in leak["results"]])

        # Disabled config omits tool
        cfg_off = dict(cfg_obj, embeddings={"enabled": False})
        rt_off = runtime(cfg_off, "rag-s2", self.root, use_agent_skills=False)
        self.assertNotIn("search_workspace_docs", rt_off.tools)

    def test_rag_chunk_cap_overlap_dedup_malformed_json_dim_mismatch_and_batch_fallback(self):
        import compbio_agent.workspace_rag as wr

        # 1. Malformed /v1/embeddings payloads raise EmbeddingsError (never uncaught ValueError/AttributeError/TypeError)
        client = EmbeddingClient("http://127.0.0.1:8081/v1", "embeddinggemma-2")
        for bad in (
            {"data": [{"index": "notanint", "embedding": [1.0]}]},
            {"data": ["notadict"]},
            {"data": [{"index": 0, "embedding": ["notfloat"]}]},
            {"data": [{"index": 0, "embedding": [None]}]},
        ):
            with patch.object(client.opener, "open", return_value=_json_resp(bad)):
                with self.assertRaises(EmbeddingsError):
                    client.embed(["hello"])

        # 2. Overlapping readable_roots deduplicate identical physical files
        parent = self.root / "overlap_root"
        child = parent / "sub"
        child.mkdir(parents=True)
        (child / "note.md").write_text("Overlapping root deduplication check.\n", encoding="utf-8")
        pol_ov = Policy(self.root / "ov_runs", (parent, child), frozenset({"inspect"}))
        cfg = parse_embeddings_config({"enabled": True})
        idx_ov = WorkspaceDocIndex(pol_ov, cfg)
        with patch.object(idx_ov.client, "embed", side_effect=lambda texts: [[1.0, 0.0, 0.0] for _ in texts]):
            res_ov = idx_ov.index_workspace()
        self.assertEqual(res_ov["files_indexed"], 1)
        self.assertEqual(res_ov["chunks_total"], 1)

        # 3. Dimension mismatch in search() falls back to bm25_fallback with warning
        with patch.object(idx_ov.client, "embed", return_value=[[1.0, 0.0, 0.0, 0.0]]):
            dim_res = idx_ov.search("Overlapping root deduplication", limit=3)
        self.assertEqual(dim_res["search_mode"], "bm25_fallback")
        self.assertIn("dimension mismatch", dim_res.get("warning", "").lower())
        self.assertEqual(dim_res["results"][0]["path"], "sub/note.md")

        # 4. _MAX_TOTAL_CHUNKS in-place edit does not double-count chunks or delete untouched files
        cap_dir = self.root / "cap_docs"
        cap_dir.mkdir()
        for i in range(5):
            (cap_dir / f"f{i}.txt").write_text(f"Line A of file {i}\n" * 100, encoding="utf-8")
        pol_cap = Policy(self.root / "cap_runs", (cap_dir,), frozenset({"inspect"}))
        cfg_cap = parse_embeddings_config({"enabled": True, "chunk_chars": 200, "chunk_overlap": 0})
        idx_cap = WorkspaceDocIndex(pol_cap, cfg_cap)
        old_cap = wr._MAX_TOTAL_CHUNKS
        try:
            wr._MAX_TOTAL_CHUNKS = 30
            with patch.object(idx_cap.client, "embed", side_effect=lambda texts: [[1.0, 0.0] for _ in texts]):
                r1 = idx_cap.index_workspace()
                self.assertEqual(r1["files_total"], 3)
                self.assertEqual(r1["chunks_total"], 30)
                (cap_dir / "f0.txt").write_text("Line B of file 0\n" * 100, encoding="utf-8")
                r2 = idx_cap.index_workspace()
                self.assertEqual(r2["files_indexed"], 1)
                self.assertEqual(r2["files_removed"], 0)
                self.assertEqual(r2["files_total"], 3)
                self.assertEqual(r2["chunks_total"], 30)
                # Oversized edit exceeding remaining cap skips without deleting other indexed files
                (cap_dir / "f0.txt").write_text("Much longer modified line of file 0\n" * 100, encoding="utf-8")
                r3 = idx_cap.index_workspace()
                self.assertEqual(r3["files_indexed"], 0)
                self.assertEqual(r3["files_removed"], 0)
                self.assertEqual(r3["files_total"], 3)
                self.assertGreaterEqual(r3.get("files_skipped_chunk_cap", 0), 1)
        finally:
            wr._MAX_TOTAL_CHUNKS = old_cap

        # 5. Multi-item batch EmbeddingsError falls back automatically to single-item calls
        batch_calls = []

        def flaky_batch(texts):
            batch_calls.append(len(texts))
            if len(texts) > 1:
                raise EmbeddingsError("HTTP 500: batch exceeds server ubatch size")
            return [[0.5, 0.5] for _ in texts]

        with patch.object(idx_cap.client, "embed", side_effect=flaky_batch):
            idx_cap.index_workspace(force=True)
        self.assertTrue(any(n > 1 for n in batch_calls))
        self.assertTrue(any(n == 1 for n in batch_calls))


if __name__ == "__main__":
    unittest.main()
