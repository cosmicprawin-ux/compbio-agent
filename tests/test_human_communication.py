"""Unit tests for natural conversation handling, topic pivots, greetings, and job plan templates."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import re
import tempfile
import unittest

from compbio_agent.graph import _SYSTEM, _context_kind, _tool_schema, build_graph
from compbio_agent.policy import Policy
from compbio_agent.scheduler import MockScheduler, SlurmExecutor
from compbio_agent.scientific_jobs import _ALLOWED_SPEC_FIELDS
from compbio_agent.tools import make_tools


class MemoryStore:
    def __init__(self, initial: dict | None = None):
        self.state = copy.deepcopy(initial or {})

    def load(self) -> dict:
        return copy.deepcopy(self.state)

    def save(self, state: dict) -> None:
        self.state = copy.deepcopy(state)


class RecordingCatalog:
    def __init__(self):
        self.queries: list[tuple[str, list[str] | None]] = []

    def search(self, query: str, limit: int = 4, boost_terms=None):
        self.queries.append((query, list(boost_terms) if boost_terms else None))
        return [{"id": "gromacs-continuation"}]

    def load(self, skill_id: str):
        return {
            "id": skill_id,
            "layer": "scientific",
            "catalog": "scientific",
            "sha256": "1" * 64,
            "source_path": f"skills/{skill_id}/SKILL.md",
            "text": "---\nname: gromacs-continuation\n---\n\n## Procedure\nUse `-cpi`.",
        }

    def evidence(self, query: str, limit: int = 4):
        return []


class EchoBackend:
    native_tools = True

    def __init__(self):
        self.seen_system_prompts: list[str] = []

    def complete(self, messages, tools=None, **_kwargs):
        self.seen_system_prompts.append(messages[0]["content"])
        return {"content": "Clear, direct answer.", "finish_reason": "stop"}


class NaturalCommunicationTests(unittest.TestCase):
    def test_short_confirmations_and_style_replies_preserve_objective_and_hints(self):
        task = {
            "active_objective": "Continue my 1UBI GROMACS MD run on A100",
            "active_hints": ["gromacs", "slurm", "a100"],
        }
        for reply in (
            "yes",
            "yep",
            "go ahead",
            "sounds good",
            "ok",
            "try that",
            "why?",
            "explain that more simply",
            "too technical",
            "make it 200 ns",
            "what about the ligand?",
        ):
            with self.subTest(reply=reply):
                self.assertEqual(_context_kind(reply, task), "followup")

        store = MemoryStore()
        cat = RecordingCatalog()
        backend = EchoBackend()
        graph = build_graph(cat, store, backend, {})

        out1 = graph.invoke({"message": "Continue my 1UBI GROMACS MD run on A100"})
        self.assertEqual(out1["task_state"]["active_objective"], "Continue my 1UBI GROMACS MD run on A100")
        self.assertIn("gromacs", out1["task_state"]["active_hints"])

        for followup in ("yes", "why?", "explain that more simply"):
            out_f = graph.invoke({"message": followup})
            self.assertEqual(out_f["task_state"]["current_turn_kind"], "followup")
            self.assertEqual(out_f["task_state"]["active_objective"], "Continue my 1UBI GROMACS MD run on A100")
            self.assertIn("gromacs", out_f["task_state"]["active_hints"])

        # Static system prompt stays byte-identical across every turn for KV-cache reuse.
        self.assertEqual(len(set(backend.seen_system_prompts)), 1)
        self.assertEqual(backend.seen_system_prompts[0], _SYSTEM)

    def test_explicit_engine_and_gpu_pivots_update_hints_without_losing_task(self):
        store = MemoryStore()
        cat = RecordingCatalog()
        backend = EchoBackend()
        graph = build_graph(cat, store, backend, {})

        graph.invoke({"message": "Run 1UBI MD continuation in GROMACS on A100"})
        # GPU tier pivot: replaces a100 with h100 while preserving gromacs & objective.
        out_gpu = graph.invoke({"message": "actually use H100 instead"})
        self.assertEqual(out_gpu["task_state"]["current_turn_kind"], "followup")
        self.assertEqual(out_gpu["task_state"]["active_objective"], "Run 1UBI MD continuation in GROMACS on A100")
        self.assertIn("gromacs", out_gpu["task_state"]["active_hints"])
        self.assertIn("h100", out_gpu["task_state"]["active_hints"])
        self.assertNotIn("a100", out_gpu["task_state"]["active_hints"])

        # Engine pivot: switches gromacs -> amber cleanly while keeping task context & slurm/h100.
        out_amber = graph.invoke({"message": "no, use Amber instead"})
        self.assertEqual(out_amber["task_state"]["current_turn_kind"], "followup")
        self.assertTrue(out_amber["task_state"]["last_turn_engine_pivot"])
        self.assertEqual(out_amber["task_state"]["active_objective"], "Run 1UBI MD continuation in GROMACS on A100")
        self.assertIn("amber", out_amber["task_state"]["active_hints"])
        self.assertNotIn("gromacs", out_amber["task_state"]["active_hints"])
        self.assertIn("h100", out_amber["task_state"]["active_hints"])
        # Confirm boost_terms passed to catalog switched cleanly to amber.
        last_query, last_boost = cat.queries[-1]
        self.assertIn("no, use Amber instead", last_query)
        self.assertIn("amber", last_boost or [])
        self.assertNotIn("gromacs", last_boost or [])

        # Second engine pivot: switch to OpenMM.
        out_omm = graph.invoke({"message": "switch to OpenMM"})
        self.assertIn("openmm", out_omm["task_state"]["active_hints"])
        self.assertNotIn("amber", out_omm["task_state"]["active_hints"])

    def test_greetings_and_capability_queries_are_concise_and_session_aware(self):
        store = MemoryStore()
        cat = RecordingCatalog()
        backend = EchoBackend()
        graph = build_graph(cat, store, backend, {}, {"workspace_brief": {"pending_plans": 2}})

        g1 = graph.invoke({"message": "hi"})
        self.assertEqual(g1["model_calls"], 0)
        self.assertTrue(g1["response_complete"])
        self.assertIn("MD", g1["response"])

        cap = graph.invoke({"message": "what can you help with?"})
        self.assertEqual(cap["model_calls"], 0)
        self.assertIn("GROMACS", cap["response"])
        self.assertIn("2 sealed plan", cap["response"])

        # After a substantive task, greeting reflects active objective & pending plans.
        graph.invoke({"message": "Minimize 1UBI in OpenMM"})
        g2 = graph.invoke({"message": "hello"})
        self.assertEqual(g2["model_calls"], 0)
        self.assertIn("Minimize 1UBI in OpenMM", g2["response"])
        self.assertIn("2 sealed plan", g2["response"])

    def test_human_readable_event_labels_emitted(self):
        events: list[dict] = []

        class ToolCallingBackend:
            native_tools = True
            def __init__(self):
                self.n = 0
            def complete(self, messages, tools=None, **_kwargs):
                self.n += 1
                if self.n == 1:
                    return {
                        "content": "",
                        "finish_reason": "tool_calls",
                        "tool_calls": [{"id": "c1", "name": "inspect_structure", "arguments": {"path": "dir/1ubi.pdb"}}],
                    }
                return {"content": "Inspected 1ubi.pdb cleanly.", "finish_reason": "stop"}

        def inspect_structure(path: str) -> dict:
            return {"status": "inspected", "path": path}

        inspect_structure._tool_meta = {"layer": "local-tool"}
        graph = build_graph(
            RecordingCatalog(),
            MemoryStore(),
            ToolCallingBackend(),
            {"inspect_structure": inspect_structure},
            {"on_event": events.append},
        )
        out = graph.invoke({"message": "Inspect 1ubi.pdb"})
        self.assertTrue(out["response_complete"])
        skill_ev = next(e for e in events if e["event"] == "host_skill_selection")
        self.assertIn("Reading skills:", skill_ev["label"])
        start_ev = next(e for e in events if e["event"] == "tool_start")
        self.assertEqual(start_ev["label"], "Inspecting structure (1ubi.pdb)")

    def test_prepare_job_description_contains_exact_valid_schema_1_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = Policy(root / "runs", (root,), frozenset({"inspect", "prepare", "status"}))
            scheduler = SlurmExecutor(policy, "acct", "mock", runner=MockScheduler())
            tools = make_tools(policy, None, scheduler, None)
            schema = _tool_schema("prepare_job", tools["prepare_job"])
            desc = schema["function"]["description"]
            self.assertIn("prepare_recipe", desc)
            self.assertIn("list_recipes", desc)
            # Extract the embedded 1-line JSON template and validate its keys against scientific_jobs.py!
            start = desc.index('{"schema":1')
            template_obj, _ = json.JSONDecoder().raw_decode(desc, start)
            self.assertEqual(template_obj["schema"], 1)
            self.assertTrue(set(template_obj).issubset(_ALLOWED_SPEC_FIELDS))
            for req_key in ("schema", "script", "interpreter", "inputs", "resources", "outputs"):
                self.assertIn(req_key, template_obj)
            self.assertIn("checks", template_obj["outputs"][0])


if __name__ == "__main__":
    unittest.main()
