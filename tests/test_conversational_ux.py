"""Unit tests for conversational UX, SSE streaming, Project Brief compaction, and CLI commands."""
from __future__ import annotations

import copy
from email.message import Message
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from compbio_agent.backends import BackendError, LocalModel
from compbio_agent.cli import (
    build_workspace_brief,
    format_plan_summary_card,
    handle_repl_command,
    runtime,
)
from compbio_agent.graph import _SYSTEM, _project_model_messages, build_graph
from compbio_agent.state import (
    compact_history,
    default_project_brief,
    format_project_brief_markdown,
    update_project_brief,
)


def _sse_response(chunks: list[dict | str]):
    lines = []
    for item in chunks:
        if isinstance(item, str):
            lines.append(f"data: {item}\n\n".encode("utf-8"))
        else:
            lines.append(("data: " + json.dumps(item) + "\n\n").encode("utf-8"))
    body = BytesIO(b"".join(lines))
    body.status = 200
    body.headers = Message()
    body.headers["Content-Type"] = "text/event-stream"
    return body


def _json_response(payload: dict):
    body = BytesIO(json.dumps(payload).encode("utf-8"))
    body.status = 200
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


class StreamingAndThinkingBackendTests(unittest.TestCase):
    def test_sse_streaming_tokens_usage_timings_and_tool_call_chunks(self):
        backend = LocalModel("http://127.0.0.1:8080/v1", "gemma-4-31b-it")
        tokens_seen: list[str] = []
        sse_chunks = [
            {"choices": [{"delta": {"content": "Hello "}, "finish_reason": None}]},
            {"choices": [{"delta": {"content": "world!"}, "finish_reason": None}]},
            {
                "choices": [{"delta": {}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 200, "completion_tokens": 12, "total_tokens": 212},
                "timings": {"cache_n": 180, "prompt_ms": 42.5, "predicted_ms": 110.2},
            },
            "[DONE]",
        ]
        with patch.object(backend.opener, "open", return_value=_sse_response(sse_chunks)) as transport:
            res = backend.complete(
                [{"role": "user", "content": "hi"}],
                stream=True,
                on_token=tokens_seen.append,
                temperature=0.3,
                top_p=0.9,
            )
        sent = json.loads(transport.call_args.args[0].data)
        self.assertTrue(sent["stream"])
        self.assertEqual(sent["stream_options"], {"include_usage": True})
        self.assertAlmostEqual(sent["temperature"], 0.3)
        self.assertAlmostEqual(sent["top_p"], 0.9)
        self.assertEqual(tokens_seen, ["Hello ", "world!"])
        self.assertEqual(res["content"], "Hello world!")
        self.assertEqual(res["finish_reason"], "stop")
        self.assertEqual(res["usage"]["prompt_tokens"], 200)
        self.assertEqual(res["timings"]["cache_n"], 180)

        # Incremental multi-chunk tool_calls assembly in SSE mode.
        tool_chunks = [
            {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "tc-1", "function": {"name": "find_", "arguments": '{"query":'}}]}, "finish_reason": None}]},
            {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"name": "skills", "arguments": '"gromacs"}'}}]}, "finish_reason": None}]},
            {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]},
            "[DONE]",
        ]
        with patch.object(backend.opener, "open", return_value=_sse_response(tool_chunks)):
            tc_res = backend.complete([{"role": "user", "content": "search"}], tools=[{"type": "function"}], stream=True)
        self.assertEqual(tc_res["finish_reason"], "tool_calls")
        self.assertEqual(tc_res["tool_calls"], [{"id": "tc-1", "name": "find_skills", "arguments": {"query": "gromacs"}}])

    def test_opt_in_thinking_captures_reasoning_and_default_rejects_leaked_thought(self):
        backend = LocalModel("http://127.0.0.1:8080/v1", "gemma-4-31b-it")
        # Default enable_thinking=False still rejects raw <|channel>thought packet.
        leaked = {"choices": [{"message": {"content": "<|channel>thought\nsecret<channel|>Visible"}, "finish_reason": "stop"}]}
        with patch.object(backend.opener, "open", return_value=_json_response(leaked)), self.assertRaises(BackendError):
            backend.complete([{"role": "user", "content": "hi"}])

        # With enable_thinking=True, structured reasoning_content is captured cleanly.
        structured = {
            "choices": [{
                "message": {"content": "Final answer: 18.", "reasoning_content": "Step 1: ceil(20*0.9)=18."},
                "finish_reason": "stop",
            }]
        }
        with patch.object(backend.opener, "open", return_value=_json_response(structured)) as transport:
            res = backend.complete([{"role": "user", "content": "calc"}], enable_thinking=True)
        sent = json.loads(transport.call_args.args[0].data)
        self.assertEqual(sent["chat_template_kwargs"], {"enable_thinking": True})
        self.assertEqual(res["content"], "Final answer: 18.")
        self.assertIn("ceil(20*0.9)=18", res["reasoning_content"])

        # Raw <|channel>thought channel when thinking enabled is cleanly separated too.
        with patch.object(backend.opener, "open", return_value=_json_response(leaked)):
            res2 = backend.complete([{"role": "user", "content": "hi"}], enable_thinking=True)
        self.assertEqual(res2["content"], "Visible")
        self.assertEqual(res2["reasoning_content"], "secret")


class ProjectBriefAndCompactionTests(unittest.TestCase):
    def test_rolling_project_brief_and_compaction_preserves_audit_state(self):
        brief = default_project_brief()
        brief = update_project_brief(
            brief,
            user_message="Use GROMACS with Amber14 on 1UBI A123V for 200 ns.",
            assistant_message="Sounds good. Do you want `-noappend` enabled for the continuation?",
            tool_results=[
                {"status": "returned", "name": "prepare_job", "result": {"plan_id": "a" * 64, "plan": {"job_name": "gmx-1ubi"}}},
                {"status": "returned", "name": "inspect_md_log", "result": {"path": "prod.log", "engine": "GROMACS", "lincs_warnings": 0, "nan_count": 0}},
            ],
            active_hints=["gromacs", "slurm"],
        )
        self.assertIn("1UBI", brief["system_and_target"])
        self.assertIn("A123V", brief["system_and_target"])
        self.assertTrue(any("Amber14" in d for d in brief["decisions_agreed"]))
        self.assertTrue(any("plan:" + "a" * 12 in a for a in brief["active_artifacts"]))
        self.assertTrue(any("lincs_warnings=0" in m for m in brief["key_measurements"]))
        self.assertTrue(any("-noappend" in q for q in brief["open_questions"]))
        md = format_project_brief_markdown(brief)
        self.assertIn("**System / Target:**", md)
        self.assertIn("**Key Measurements:**", md)

        # Compact a 14-message session while keeping audit fields intact.
        messages = []
        for idx in range(7):
            messages.append({"role": "user", "content": f"Turn {idx} on 1UBI: use GROMACS for {10 + idx} ns."})
            messages.append({"role": "assistant", "content": f"Checked turn {idx} results."})
        session = {
            "messages": messages,
            "task_state": {
                "active_hints": ["gromacs"],
                "last_tool_results": [{"name": "inspect_artifact", "status": "returned", "result": {"path": "x.log", "sha256": "b" * 64}}],
                "session_memory": {"prepared_plans": ["c" * 64], "observed_jobs": ["99999"]},
            },
        }
        compacted = compact_history(session, keep_recent=6)
        self.assertEqual(len(compacted["messages"]), 6)
        self.assertEqual(compacted["task_state"]["compaction_count"], 1)
        self.assertEqual(compacted["task_state"]["compacted_messages_count"], 8)
        self.assertEqual(compacted["task_state"]["active_hints"], ["gromacs"])
        self.assertEqual(compacted["task_state"]["session_memory"]["prepared_plans"], ["c" * 64])
        self.assertTrue(any("plan:" + "c" * 12 in a for a in compacted["task_state"]["project_brief"]["active_artifacts"]))
        self.assertEqual(compacted["task_state"]["last_tool_results"][0]["result"]["sha256"], "b" * 64)


class GraphUXModeSamplingAndQueryExpansionTests(unittest.TestCase):
    def test_markdown_context_workspace_brief_mode_sampling_and_callbacks(self):
        class Catalog:
            def search(self, query, limit=4, boost_terms=None):
                return [{"id": "gromacs-continuation"}, {"id": "palmetto-slurm-jobs"}]

            def load(self, skill_id):
                layer = "palmetto" if "palmetto" in skill_id else "scientific"
                return {
                    "id": skill_id,
                    "layer": layer,
                    "catalog": "agent" if layer == "palmetto" else "scientific",
                    "sha256": "1" * 64,
                    "source_path": f"skills/{skill_id}/SKILL.md",
                    "text": f"---\nname: {skill_id}\n---\n\n## Procedure\nCheck `-cpi`.",
                }

            def evidence(self, query, limit=4):
                return []

        class InspectingBackend:
            native_tools = True

            def __init__(self):
                self.calls = []

            def complete(self, messages, tools=None, *, stream=False, on_token=None, temperature=None, top_p=None, enable_thinking=False):
                self.calls.append({
                    "messages": copy.deepcopy(messages),
                    "stream": stream,
                    "temperature": temperature,
                    "top_p": top_p,
                    "enable_thinking": enable_thinking,
                })
                if len(self.calls) == 1:
                    return {
                        "content": "",
                        "finish_reason": "tool_calls",
                        "tool_calls": [{"id": "t1", "name": "failing_tool", "arguments": {"x": "bad"}}],
                    }
                text = "Fixed after tool retry."
                if stream and callable(on_token):
                    on_token("Fixed ")
                    on_token("after tool retry.")
                return {"content": text, "finish_reason": "stop"}

        def failing_tool(x: str) -> dict:
            raise ValueError("invalid x")

        failing_tool._tool_meta = {"layer": "local-tool", "error_hint": "use x='ok'"}

        events_emitted: list[dict] = []
        streamed_tokens: list[str] = []
        backend = InspectingBackend()
        ws = {"scheduler": "mock", "profile": "palmetto", "readable_files": ["1ubi.pdb", "prod.log"], "pending_plans": 1}
        graph = build_graph(
            Catalog(),
            MemoryStore(),
            backend,
            {"failing_tool": failing_tool},
            {
                "workspace_brief": ws,
                "stream": True,
                "on_token": streamed_tokens.append,
                "on_event": events_emitted.append,
            },
        )
        out = graph.invoke({"message": "Inspect 1UBI continuation"})
        self.assertTrue(out["response_complete"])
        # Static system prompt across calls.
        self.assertEqual(backend.calls[0]["messages"][0]["content"], _SYSTEM)
        self.assertEqual(backend.calls[1]["messages"][0]["content"], _SYSTEM)
        # Mode-aware sampling: conversational 0.3/0.9 on call 1, drops to 0.0 on tool-error retry call 2.
        self.assertAlmostEqual(backend.calls[0]["temperature"], 0.3)
        self.assertAlmostEqual(backend.calls[0]["top_p"], 0.9)
        self.assertEqual(backend.calls[1]["temperature"], 0.0)
        self.assertIsNone(backend.calls[1]["top_p"])
        # Markdown Host context contains Turn-1 workspace brief & skill badges.
        ctx_md = backend.calls[0]["messages"][-2]["content"]
        self.assertIn("## Workspace & Mode", ctx_md)
        self.assertIn("scheduler=mock, site=palmetto, pending_plans=1", ctx_md)
        self.assertIn("1ubi.pdb, prod.log", ctx_md)
        self.assertIn("[compbio-skill: gromacs-continuation]", ctx_md)
        self.assertIn("[palmetto-skill: palmetto-slurm-jobs]", ctx_md)
        # Streaming tokens and provenance layer badges emitted.
        self.assertEqual(streamed_tokens, ["Fixed ", "after tool retry."])
        sel_ev = next(e for e in events_emitted if e.get("event") == "host_skill_selection")
        self.assertIn("[compbio-skill: gromacs-continuation]", sel_ev["badges"])
        self.assertIn("[palmetto-skill: palmetto-slurm-jobs]", sel_ev["badges"])
        tool_ev = next(e for e in events_emitted if e.get("event") == "host_tool_result")
        self.assertEqual(tool_ev["badge"], "[local-tool: failing_tool]")

    def test_conversational_followup_query_expansion(self):
        seen_queries: list[str] = []

        class RecordingCatalog:
            def search(self, query, limit=4, boost_terms=None):
                seen_queries.append(query)
                return []

            def evidence(self, query, limit=4):
                return []

        class StubBackend:
            def complete(self, messages, tools=None):
                return {
                    "content": "### Ligand Parameterization\nCheck `antechamber` and `prod.edr` energy drift.",
                    "finish_reason": "stop",
                }

        store = MemoryStore()
        graph = build_graph(RecordingCatalog(), store, StubBackend())
        graph.invoke({"message": "Run a GROMACS MD simulation on 1UBI with a small molecule ligand"})
        graph.invoke({"message": "Compare that to the first one and what about the ligand?"})
        self.assertEqual(len(seen_queries), 2)
        self.assertIn("Active objective: Run a GROMACS MD simulation", seen_queries[1])
        self.assertIn("1UBI", seen_queries[1])
        self.assertIn("prod.edr", seen_queries[1])


class ReplSlashCommandsAndPlanCardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        (self.inputs / "protein.pdb").write_text("ATOM\n")
        demo_lib = Path(__import__("compbio_agent").__file__).with_name("demo_skills")
        cfg = {
            "skills_root": str(demo_lib),
            "run_root": str(self.root / "run"),
            "readable_roots": [str(self.inputs)],
            "skills_catalog_sha256": hashlib.sha256((demo_lib / "catalog.json").read_bytes()).hexdigest(),
        }
        self.rt = runtime(cfg, "repl-ux", self.root, use_agent_skills=False, config_path=self.root / "cfg.json")

    def test_workspace_brief_and_plan_summary_card(self):
        plan = self.rt.scheduler.prepare(job_name="min-1ubi")
        ws = build_workspace_brief(self.rt)
        self.assertEqual(ws["scheduler"], "mock")
        self.assertEqual(ws["pending_plans"], 1)
        self.assertIn("protein.pdb", ws["readable_files"])

        card = format_plan_summary_card(
            plan["plan_id"],
            plan["plan"],
            config_path=self.rt.config_path,
            session=self.rt.store.session_id,
        )
        self.assertIn("Sealed Plan Summary (NOT submitted; host approval required)", card)
        self.assertIn(plan["plan_id"], card)
        self.assertIn("--authorize-plan " + plan["plan_id"], card)

    def test_zero_llm_repl_slash_commands(self):
        repl_state = {"enable_thinking": False}
        plan = self.rt.scheduler.prepare(job_name="smoke-test")
        pid = plan["plan_id"]

        # Seed session history so /history, /compact, /status, /reset all exercise real data.
        msgs = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"Message {i} on 1UBI GROMACS"} for i in range(10)]
        self.rt.store.save({"messages": msgs, "task_state": {"turn_count": 5, "active_objective": "Analyze 1UBI", "active_hints": ["gromacs"]}})

        ex, out = handle_repl_command(self.rt, "/help", repl_state)
        self.assertFalse(ex)
        self.assertIn("/compact", out)

        ex, out = handle_repl_command(self.rt, "/status", repl_state)
        self.assertFalse(ex)
        self.assertIn("Analyze 1UBI", out)

        ex, out = handle_repl_command(self.rt, "/files", repl_state)
        self.assertFalse(ex)
        self.assertIn("protein.pdb", out)

        ex, out = handle_repl_command(self.rt, "/plans", repl_state)
        self.assertFalse(ex)
        self.assertIn(pid[:12], out)

        ex, out = handle_repl_command(self.rt, f"/inspect {pid[:10]}", repl_state)
        self.assertFalse(ex)
        self.assertIn(pid, out)
        self.assertIn("compbio-agent approve", out)

        ex, out = handle_repl_command(self.rt, "/skills", repl_state)
        self.assertFalse(ex)
        self.assertIn("Last selected skills", out)

        ex, out = handle_repl_command(self.rt, "/history 4", repl_state)
        self.assertFalse(ex)
        self.assertIn("Message 9", out)

        ex, out = handle_repl_command(self.rt, "/think", repl_state)
        self.assertFalse(ex)
        self.assertTrue(repl_state["enable_thinking"])
        self.assertIn("ON", out)

        ex, out = handle_repl_command(self.rt, "/compact", repl_state)
        self.assertFalse(ex)
        self.assertIn("Compacted 4 older messages", out)
        self.assertEqual(len(self.rt.store.load()["messages"]), 6)

        ex, out = handle_repl_command(self.rt, "/reset", repl_state)
        self.assertFalse(ex)
        self.assertNotIn("active_objective", self.rt.store.load()["task_state"])
        # History preserved on /reset.
        self.assertEqual(len(self.rt.store.load()["messages"]), 6)

        ex, out = handle_repl_command(self.rt, "/quit", repl_state)
        self.assertTrue(ex)
        self.assertIsNone(out)


if __name__ == "__main__":
    unittest.main()
