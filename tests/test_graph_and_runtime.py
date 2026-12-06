"""Unit tests for graph execution, context budget, KV-cache stability, tools, backend, and CLI."""
from __future__ import annotations

import copy
from email.message import Message
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from compbio_agent.backends import LocalModel
from compbio_agent.cli import _QUEUE_COMMAND, approval_readback, run_turn, runtime
from compbio_agent.graph import (
    _SYSTEM,
    _context_kind,
    _project_model_messages,
    _tool_schema,
    build_graph,
)
from compbio_agent.policy import Policy
from compbio_agent.scheduler import MockScheduler, SlurmExecutor
from compbio_agent.state import extract_domain_hints, merge_session_hints
from compbio_agent.tools import make_tools


def _http_response(portion: bytes, status: int = 200):
    body = BytesIO(portion)
    body.status = status
    body.headers = Message()
    body.headers["Content-Type"] = "application/json"
    return body


class MemoryStore:
    def __init__(self, initial: dict | None = None):
        self.state = copy.deepcopy(initial or {})

    def load(self) -> dict:
        return copy.deepcopy(self.state)

    def save(self, state: dict) -> None:
        self.state = copy.deepcopy(state)


class EvictionAndKVCacheTests(unittest.TestCase):
    def test_eviction_preserves_top_ranked_skills_over_tail(self):
        skills = [
            {
                "id": f"skill-rank-{rank}",
                "layer": "scientific",
                "catalog": "scientific",
                "sha256": f"{rank}" * 64,
                "source_path": f"skills/rank-{rank}/SKILL.md",
                "text": f"---\nname: skill-rank-{rank}\n---\n\n## Steps\n" + (f"rank-{rank}-body " * 80),
            }
            for rank in range(1, 5)
        ]
        state = {
            "message": "How do I continue a GROMACS run?",
            "messages": [{"role": "user", "content": "How do I continue a GROMACS run?"}],
            "turn_history_count": 0,
            "selected_skills": skills,
            "evidence": [],
            "tool_results": [],
            "task_state": {"active_objective": "How do I continue a GROMACS run?", "turn_count": 1},
            "native_feedback": [],
        }
        # Tight budget where only 2 of the 4 skill texts can fit.
        messages, _ = _project_model_messages(state, [], 4200, 8000, remaining_tool_calls=4)
        context_md = messages[-2]["content"].split("Host context (data):\n", 1)[1]
        self.assertIn("## Relevant Skills", context_md)
        self.assertIn("rank-1-body", context_md)
        self.assertIn("rank-2-body", context_md)
        self.assertNotIn("rank-4-body", context_md)
        # Frontmatter should be stripped so procedural body survives.
        self.assertNotIn("name: skill-rank-1", context_md)
        self.assertIn("## Steps", context_md)

    def test_static_system_prompt_and_no_duplicate_native_tool_outputs(self):
        class Catalog:
            def search(self, query, limit=4, boost_terms=None):
                return []

            def evidence(self, query, limit=4):
                return []

        class NativeBackend:
            native_tools = True

            def __init__(self):
                self.seen = []

            def complete(self, messages, tools=None):
                self.seen.append({"messages": copy.deepcopy(messages), "tools": copy.deepcopy(tools)})
                call_num = len(self.seen)
                if call_num == 1:
                    return {
                        "content": "",
                        "finish_reason": "tool_calls",
                        "tool_calls": [{"id": "c1", "name": "ping", "arguments": {"tag": "one"}}],
                        "usage": {"prompt_tokens": 100, "completion_tokens": 20},
                        "timings": {"cache_n": 0, "prompt_ms": 50.0},
                    }
                if call_num == 2:
                    return {
                        "content": "",
                        "finish_reason": "tool_calls",
                        "tool_calls": [{"id": "c2", "name": "ping", "arguments": {"tag": "two"}}],
                        "usage": {"prompt_tokens": 130, "completion_tokens": 20},
                        "timings": {"cache_n": 98, "prompt_ms": 12.0},
                    }
                return {"content": "Completed both pings.", "finish_reason": "stop"}

        def ping(tag: str) -> dict:
            """Return a ping payload."""
            return {"status": "ok", "tag": tag}

        store = MemoryStore()
        backend = NativeBackend()
        graph = build_graph(Catalog(), store, backend, {"ping": ping})
        out1 = graph.invoke({"message": "Ping one then two"})
        self.assertTrue(out1["response_complete"])
        self.assertEqual(len(backend.seen), 3)

        # Static system message byte-identical across all calls in turn 1.
        for call in backend.seen:
            self.assertEqual(call["messages"][0], {"role": "system", "content": _SYSTEM})

        # On native rounds 2 & 3, tool outputs appear in native messages, NOT duplicated in Host context.
        ctx_call2 = backend.seen[1]["messages"][1]["content"]
        self.assertNotIn("ping (returned)", ctx_call2)
        self.assertEqual(backend.seen[1]["messages"][-1]["role"], "tool")
        # Round 2 & 3 preserve the exact prefix of Round 1 + append native tool rounds!
        # Round 1: [system, host_context, user]
        # Round 2: [system, host_context, user, asst(c1), tool(c1)]
        # Round 3: [system, host_context, user, asst(c1), tool(c1), asst(c2), tool(c2)]
        self.assertEqual(backend.seen[0]["messages"][:3], backend.seen[1]["messages"][:3])
        self.assertEqual(backend.seen[1]["messages"][:5], backend.seen[2]["messages"][:5])

        # Turn 2 still has byte-identical messages[0] and preserves prior turn prefix.
        out2 = graph.invoke({"message": "Continue with a quick summary"})
        self.assertTrue(out2["response_complete"])
        self.assertEqual(backend.seen[3]["messages"][0], {"role": "system", "content": _SYSTEM})
        self.assertEqual(backend.seen[3]["messages"][1]["role"], "user")
        self.assertEqual(backend.seen[3]["messages"][2]["role"], "assistant")

        # Verify usage/timings captured into events.
        model_events = [e for e in out1["events"] if e.get("event") == "model_response"]
        self.assertEqual(model_events[0]["usage"]["prompt_tokens"], 100)
        self.assertEqual(model_events[1]["timings"]["cache_n"], 98)

    def test_completion_repair_disables_tools_on_retry(self):
        class Catalog:
            def search(self, query, limit=4):
                return []

            def evidence(self, query, limit=4):
                return []

        class TruncatingBackend:
            def __init__(self):
                self.seen_tools = []

            def complete(self, messages, tools=None):
                self.seen_tools.append(copy.deepcopy(tools))
                if len(self.seen_tools) == 1:
                    return {
                        "content": "partial truncated answer...",
                        "finish_reason": "length",
                        "tool_calls": [{"id": "bad", "name": "ping", "arguments": {"tag": "x"}}],
                    }
                return {"content": "Concise complete answer.", "finish_reason": "stop"}

        def ping(tag: str) -> dict:
            return {"status": "ok", "tag": tag}

        backend = TruncatingBackend()
        out = build_graph(Catalog(), MemoryStore(), backend, {"ping": ping}).invoke({"message": "Explain RMSD"})
        self.assertTrue(out["response_complete"])
        self.assertEqual(out["response"], "Concise complete answer.")
        self.assertEqual(len(backend.seen_tools), 2)
        self.assertTrue(backend.seen_tools[0])
        self.assertEqual(backend.seen_tools[1], [])

    def test_default_loop_budgets_support_four_model_calls_and_three_tools(self):
        class Catalog:
            def search(self, query, limit=4):
                return []

            def evidence(self, query, limit=4):
                return []

        class ThreeToolBackend:
            native_tools = True

            def __init__(self):
                self.calls = 0

            def complete(self, messages, tools=None):
                self.calls += 1
                if self.calls <= 3:
                    return {
                        "content": "",
                        "finish_reason": "tool_calls",
                        "tool_calls": [{"id": f"t{self.calls}", "name": "step", "arguments": {"n": self.calls}}],
                    }
                return {"content": "Finished 3 tools + synthesis.", "finish_reason": "stop"}

        seen = []

        def step(n: int) -> dict:
            seen.append(n)
            return {"status": "ok", "n": n}

        out = build_graph(Catalog(), MemoryStore(), ThreeToolBackend(), {"step": step}).invoke({"message": "Run 3 steps"})
        self.assertTrue(out["response_complete"])
        self.assertEqual(seen, [1, 2, 3])
        self.assertEqual(out["model_calls"], 4)


class FollowupAnchoringTests(unittest.TestCase):
    def test_followup_anchoring_and_engine_hint_retention(self):
        prior_task = {
            "active_objective": "Continue a GROMACS MD checkpoint on Palmetto A100",
            "active_hints": extract_domain_hints("Continue a GROMACS MD checkpoint on Palmetto A100"),
        }
        self.assertIn("gromacs", prior_task["active_hints"])
        self.assertEqual(_context_kind("For that same continuation job, what flags should I check?", prior_task), "followup")
        self.assertEqual(_context_kind("Use A100 instead of CPU", prior_task), "followup")
        self.assertEqual(_context_kind("Check the stderr log", prior_task), "followup")
        # Brand new unrelated primary engine switches cleanly to task.
        self.assertEqual(_context_kind("How do I run DESeq2 differential expression?", prior_task), "task")
        self.assertEqual(_context_kind("Switch to Amber MM-PBSA analysis", prior_task), "task")

        kept = merge_session_hints(prior_task["active_hints"], "For that same continuation job, check stderr", "followup")
        self.assertIn("gromacs", kept)
        switched = merge_session_hints(prior_task["active_hints"], "Switch to Amber MM-PBSA", "task", explicit_reset=True)
        self.assertIn("amber", switched)
        self.assertNotIn("gromacs", switched)

    def test_retrieve_passes_boost_terms_to_catalog(self):
        recorded = []

        class BoostCatalog:
            def search(self, query, limit=4, *, boost_terms=None):
                recorded.append((query, list(boost_terms or [])))
                return []

            def evidence(self, query, limit=4):
                return []

        class StubBackend:
            def complete(self, messages, tools=None):
                return {"content": "ok", "finish_reason": "stop"}

        store = MemoryStore()
        graph = build_graph(BoostCatalog(), store, StubBackend())
        graph.invoke({"message": "How do I continue a GROMACS checkpoint?"})
        graph.invoke({"message": "For that same continuation job, what should I verify?"})
        self.assertEqual(len(recorded), 2)
        self.assertIn("gromacs", recorded[0][1])
        self.assertIn("gromacs", recorded[1][1])
        self.assertIn("Active objective: How do I continue a GROMACS checkpoint?", recorded[1][0])


class ToolsBackendAndCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        (self.inputs / "alpha.pdb").write_text("ATOM\n")
        (self.inputs / "sub").mkdir()
        (self.inputs / "sub" / "run.log").write_text("ok\n")
        (self.inputs / "sub" / "escape.txt").symlink_to("/etc/hosts")
        self.policy = Policy(self.root / "runs", (self.inputs,), frozenset({"inspect", "prepare", "status"}))
        self.scheduler = SlurmExecutor(self.policy, "acct", "part", runner=MockScheduler())

    def test_enriched_tool_schemas_and_error_hints(self):
        class FakeCatalog:
            entries = {}
            include_palmetto = False

            def search(self, query, layer=None, limit=5):
                return []

            def evidence(self, query, limit=4):
                return []

            def find_workflows(self, query, limit=5):
                return [{"id": "md-stage-or-restart", "title": "MD restart"}]

        tools = make_tools(self.policy, FakeCatalog(), self.scheduler)
        schemas = {name: _tool_schema(name, fn) for name, fn in tools.items()}
        find_props = schemas["find_skills"]["function"]["parameters"]["properties"]
        self.assertEqual(find_props["layer"]["enum"], ["", "scientific", "execution", "palmetto"])
        self.assertIn("description", find_props["query"])
        prep_props = schemas["prepare_job"]["function"]["parameters"]["properties"]
        self.assertIn("prepared_inputs", prep_props["spec_json"]["description"])
        self.assertIn("list_readable_files", tools)
        self.assertIn("list_plans", tools)
        self.assertIn("inspect_plan", tools)
        self.assertIn("find_workflows", tools)

        # Error hint emitted by execute_tools on invalid layer.
        class BadToolBackend:
            def __init__(self):
                self.n = 0

            def complete(self, messages, tools=None):
                self.n += 1
                if self.n == 1:
                    return {
                        "content": "",
                        "finish_reason": "tool_calls",
                        "tool_calls": [{"id": "b1", "name": "find_skills", "arguments": {"query": "md", "layer": "bogus"}}],
                    }
                return {"content": "Recovered from error.", "finish_reason": "stop"}

        out = build_graph(FakeCatalog(), MemoryStore(), BadToolBackend(), tools).invoke({"message": "Find MD skills"})
        self.assertEqual(out["tool_results"][0]["status"], "error")
        self.assertIn("allowed values", out["tool_results"][0].get("hint", ""))

    def test_new_readonly_tools_list_files_plans_inspect_and_workflows(self):
        class FakeCatalog:
            def find_workflows(self, query, limit=5):
                return [{"id": "md-stage-or-restart", "title": "MD restart"}]

        tools = make_tools(self.policy, FakeCatalog(), self.scheduler)
        listed = tools["list_readable_files"]()
        paths = [f["path"] for f in listed["files"]]
        self.assertIn("alpha.pdb", paths)
        self.assertIn("sub/run.log", paths)
        self.assertNotIn("sub/escape.txt", paths)
        filtered = tools["list_readable_files"](subdir="sub", pattern="*.log")
        self.assertEqual([f["path"] for f in filtered["files"]], ["sub/run.log"])
        with self.assertRaises(ValueError):
            tools["list_readable_files"](subdir="../outside")

        # Workflows tool delegates cleanly.
        wf = tools["find_workflows"]("gromacs restart")
        self.assertEqual(wf["status"], "matched")
        self.assertEqual(wf["workflows"][0]["id"], "md-stage-or-restart")

        # Plans listed newest-first by mtime and inspect_plan verifies seal.
        p1 = self.scheduler.prepare(job_name="older")["plan_id"]
        p2 = self.scheduler.prepare(job_name="newer")["plan_id"]
        f1 = self.policy.run_root / "plans" / f"{p1}.json"
        f2 = self.policy.run_root / "plans" / f"{p2}.json"
        os.utime(f1, (1_700_000_000, 1_700_000_000))
        os.utime(f2, (1_700_000_500, 1_700_000_500))
        plans = tools["list_plans"]()
        self.assertEqual([p["plan_id"] for p in plans["plans"]], [p2, p1])
        inspected = tools["inspect_plan"](p2)
        self.assertEqual(inspected["status"], "inspected")
        self.assertEqual(inspected["plan_id"], p2)
        self.assertEqual(inspected["submission"]["status"], "not-submitted")

    def test_backend_captures_usage_and_timings_and_keeps_numeric_loopback(self):
        with self.assertRaises(ValueError):
            LocalModel("http://localhost:8080/v1", "gemma")
        backend = LocalModel("http://127.0.0.1:8080/v1", "gemma")
        payload = {
            "choices": [{"message": {"content": "Hello"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 512, "completion_tokens": 64, "total_tokens": 576},
            "timings": {"cache_n": 400, "prompt_n": 112, "prompt_ms": 85.12345, "predicted_ms": 310.5, "ignored_key": 99},
        }
        with patch.object(backend.opener, "open", return_value=_http_response(json.dumps(payload).encode())):
            res = backend.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(res["usage"]["prompt_tokens"], 512)
        self.assertEqual(res["timings"]["cache_n"], 400)
        self.assertEqual(res["timings"]["prompt_ms"], 85.1235)
        self.assertNotIn("ignored_key", res["timings"])

    def test_backend_loopback_bypasses_environment_http_proxies(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        import threading
        import urllib.request

        received_paths = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                received_paths.append(self.path)
                payload = json.dumps({
                    "choices": [{"message": {"content": "Direct loopback ok"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 3},
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            proxy_env = {
                "HTTP_PROXY": "http://127.0.0.1:1",
                "http_proxy": "http://127.0.0.1:1",
                "HTTPS_PROXY": "http://127.0.0.1:1",
                "https_proxy": "http://127.0.0.1:1",
                "ALL_PROXY": "http://127.0.0.1:1",
                "all_proxy": "http://127.0.0.1:1",
            }
            with patch.dict(os.environ, proxy_env):
                backend = LocalModel(f"http://127.0.0.1:{port}/v1", "gemma-test", timeout=5)
                proxy_handlers = [h for h in backend.opener.handlers if isinstance(h, urllib.request.ProxyHandler)]
                # ProxyHandler({}) suppresses the default env-reading ProxyHandler in build_opener.
                self.assertEqual(proxy_handlers, [])
                res = backend.complete([{"role": "user", "content": "hi"}])
            self.assertEqual(res["content"], "Direct loopback ok")
            self.assertEqual(received_paths, ["/v1/chat/completions"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_queue_command_avoids_false_positives_and_sorts_plans_by_mtime(self):
        for non_submit in (
            "Please submit a draft job spec for my OpenMM minimization",
            "Can you launch a discussion on umbrella sampling?",
            "Could you queue up a summary of the trajectory logs?",
            "Launch a review of the checkpoint diagnostics",
        ):
            with self.subTest(msg=non_submit):
                self.assertIsNone(_QUEUE_COMMAND.match(non_submit))

        for real_submit in (
            "Please submit that job.",
            "submit it",
            "Go ahead and launch the Slurm job",
            "Can you queue this prepared plan?",
        ):
            with self.subTest(msg=real_submit):
                self.assertIsNotNone(_QUEUE_COMMAND.match(real_submit))

        # Verify mtime sorting in approval_readback across >20 plans.
        demo_lib = Path(__import__("compbio_agent").__file__).with_name("demo_skills")
        import hashlib

        cfg = {
            "skills_root": str(demo_lib),
            "run_root": str(self.root / "cli-run"),
            "skills_catalog_sha256": hashlib.sha256((demo_lib / "catalog.json").read_bytes()).hexdigest(),
        }
        rt = runtime(cfg, "mtime-test", self.root, use_agent_skills=False)
        created = []
        for idx in range(22):
            pid = rt.scheduler.prepare(job_name=f"job-{idx}")["plan_id"]
            pfile = rt.policy.run_root / "plans" / f"{pid}.json"
            os.utime(pfile, (1_700_000_000 + idx * 10, 1_700_000_000 + idx * 10))
            created.append(pid)
        newest = created[-1]
        oldest = created[0]
        reply = approval_readback(rt, "Please submit that job.")
        self.assertIsNotNone(reply)
        self.assertIn(newest, reply["response"])
        self.assertNotIn(oldest, reply["response"])

        # Non-submit prompt reaches model instead of approval_readback.
        rt.model = Mock()
        rt.model.complete.return_value = {"content": "Here is a draft spec outline.", "finish_reason": "stop"}
        draft_reply = run_turn(rt, "Please submit a draft job spec for my OpenMM minimization")
        self.assertEqual(draft_reply["model_calls"], 1)
        rt.model.complete.assert_called_once()

    def test_default_budgets_preserve_all_four_skill_bodies_and_prepare_job_meta(self):
        skills = [
            {
                "id": f"sci-skill-{idx}",
                "layer": "scientific",
                "catalog": "scientific",
                "sha256": f"{idx}" * 64,
                "source_path": f"skills/s{idx}/SKILL.md",
                "text": f"---\nname: sci-skill-{idx}\n---\n\n## Procedure\n" + (f"step-{idx} " * 250),
            }
            for idx in range(1, 5)
        ]
        tools = make_tools(self.policy, None, self.scheduler)
        schemas = [_tool_schema(n, fn) for n, fn in tools.items()]
        state = {
            "message": "How do I continue a GROMACS trajectory?",
            "messages": [{"role": "user", "content": "How do I continue a GROMACS trajectory?"}],
            "turn_history_count": 0,
            "selected_skills": skills,
            "evidence": [],
            "tool_results": [],
            "task_state": {"active_objective": "How do I continue a GROMACS trajectory?", "turn_count": 1},
            "native_feedback": [],
        }
        msgs, _ = _project_model_messages(state, schemas, 16_000, 36_000, remaining_tool_calls=8)
        ctx_md = msgs[-2]["content"].split("Host context (data):\n", 1)[1]
        for idx in range(1, 5):
            self.assertIn(f"step-{idx}", ctx_md)
        self.assertTrue(hasattr(tools["prepare_job"], "_tool_meta"))


if __name__ == "__main__":
    unittest.main()
