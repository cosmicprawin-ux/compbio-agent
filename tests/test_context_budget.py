"""Deterministic model-context budget contracts; no network/model/filesystem writes."""
from __future__ import annotations
import copy
import json
import unittest
from compbio_agent.graph import _SYSTEM, _project_model_messages, build_graph


def receipt():
    return {"attempt": 1, "name": "inspect_artifact", "status": "returned", "result": {
        "path": "examples/data/input-exact.json", "sha256": "a" * 64,
        "bytes": 315, "status": "read", "private_dependencies": ["dependency" * 1000] * 30}}


def huge_state():
    objective = "Inspect the retained measured artifact."
    return {"message": "continue with that artifact", "messages": [
        {"role": "user", "content": "old verbose context " * 9000},
        {"role": "assistant", "content": "old result " * 9000},
        {"role": "user", "content": "continue with that artifact"},
        {"role": "user", "content": "Host execution records (authoritative for tool status only):" + "verbose" * 9000}],
        "task_state": {"active_objective": objective, "last_tool_results": [receipt()],
                       "pending_proposals": [{"id": str(i), "arguments": {"long": "x" * 1000}} for i in range(30)]},
        "selected_skills": [{"id": "skill-exact", "sha256": "b" * 64, "source_path": "scientific/example/SKILL.md",
                             "text": "skill guidance " * 10000, "private_dependencies": ["private" * 1000] * 40}],
        "evidence": [], "tool_results": [receipt()]}


class ModelContextBudget(unittest.TestCase):
    def test_projection_preserves_policy_current_user_and_receipt_without_mutation(self):
        state = huge_state()
        before = copy.deepcopy(state)
        messages, stats = _project_model_messages(state, [], 6000, 10000)
        self.assertEqual(state, before)
        self.assertEqual(messages[0], {"role": "system", "content": _SYSTEM})
        self.assertEqual(messages[-1], {"role": "user", "content": state["message"]})
        self.assertTrue(all(len(m["content"]) <= 6000 for m in messages))
        self.assertLessEqual(sum(len(m["content"]) for m in messages) + stats["tool_schema_characters"], 10000)
        context_md = messages[-2]["content"].split("Host context (data):\n", 1)[1]
        self.assertTrue(stats["partial"])
        self.assertEqual(stats["context_format"], "markdown")
        self.assertIn("## Workspace & Mode", context_md)
        self.assertIn(state["task_state"]["active_objective"], context_md)
        self.assertIn(receipt()["result"]["path"], context_md)
        self.assertIn("a" * 64, context_md)
        self.assertIn("bytes=315", context_md)
        self.assertNotIn("Host execution records", "".join(m["content"] for m in messages))
        self.assertFalse(stats["token_count_verified"])

    def test_oversized_protected_user_request_is_rejected_instead_of_clipped(self):
        state = huge_state(); state["message"] = "x" * 6001
        with self.assertRaisesRegex(ValueError, "Current user request"):
            _project_model_messages(state, [], 6000, 10000)

    def test_schema_budget_is_counted(self):
        with self.assertRaisesRegex(ValueError, "tool schemas"):
            _project_model_messages(huge_state(), [{"description": "s" * 16000}], 6000, 10000)

    def test_real_graph_projects_model_input_and_preserves_full_host_audit(self):
        class Catalog:
            def search(self, query, limit=4): return []
            def evidence(self, query, limit=4): return []
        class Store:
            def __init__(self, state): self.state = state
            def load(self): return copy.deepcopy(self.state)
            def save(self, state): self.state = copy.deepcopy(state)
        class Backend:
            def __init__(self): self.seen = []
            def complete(self, messages, tools=None):
                self.seen.append(copy.deepcopy(messages))
                return {"content": "The retained read receipt is available; scientific interpretation remains open.", "finish_reason": "stop"}
        original = huge_state()
        store = Store({"messages": original["messages"][:2], "task_state": original["task_state"]})
        backend = Backend()
        out = build_graph(Catalog(), store, backend, {}, {"max_prompt_chars": 10000}).invoke({"message": "continue"})
        self.assertEqual(len(backend.seen), 1)
        self.assertLessEqual(sum(len(m["content"]) for m in backend.seen[0]) + len(json.dumps([])), 10000)
        self.assertEqual(out["task_state"]["pending_proposals"], original["task_state"]["pending_proposals"])
        self.assertEqual(store.state["task_state"]["last_tool_results"], original["task_state"]["last_tool_results"])
        self.assertTrue(out["response_complete"])


    def test_exhausted_tool_quota_removes_menu_before_final_model_call(self):
        class Catalog:
            def search(self, query, limit=4): return []
            def evidence(self, query, limit=4): return []
        class Store:
            def __init__(self):
                self.state = {"messages": [], "task_state": {"pending_proposals": [{"id": "earlier-unexecuted", "name": "prior_tool", "arguments": {}}]}}
            def load(self): return copy.deepcopy(self.state)
            def save(self, state): self.state = copy.deepcopy(state)
        class Backend:
            def __init__(self): self.seen = []
            def complete(self, messages, tools=None):
                self.seen.append({"messages": copy.deepcopy(messages), "tools": copy.deepcopy(tools)})
                if len(self.seen) <= 2:
                    return {"content": "", "finish_reason": "tool_calls", "tool_calls": [
                        {"id": str(len(self.seen)), "name": "inspect", "arguments": {"item": str(len(self.seen))}}]}
                return {"content": "Both host receipts are available; no scientific validity is established by these reads.", "finish_reason": "stop"}
        executed = []
        def inspect(item: str):
            executed.append(item)
            return {"status": "read", "id": item}
        store, backend = Store(), Backend()
        out = build_graph(Catalog(), store, backend, {"inspect": inspect},
                          {"max_model_calls": 3, "max_tool_calls": 2}).invoke({"message": "Inspect the two available records, then report the receipts."})
        self.assertEqual(executed, ["1", "2"])
        self.assertEqual(len(backend.seen), 3)
        self.assertTrue(backend.seen[0]["tools"])
        self.assertTrue(backend.seen[1]["tools"])
        self.assertEqual(backend.seen[2]["tools"], [])
        self.assertEqual(backend.seen[2]["messages"][0]["content"], _SYSTEM)
        final_context_msg = backend.seen[2]["messages"][-2]["content"]
        self.assertIn("Host tool quota is exhausted", final_context_msg)
        self.assertIn("remaining_tool_calls=0", final_context_msg)
        self.assertTrue(out["response_complete"])
        self.assertEqual(out["tool_calls_count"], 2)
        self.assertEqual(len(out["tool_results"]), 2)
        self.assertEqual(out["task_state"]["pending_proposals"],
                         [{"id": "earlier-unexecuted", "name": "prior_tool", "arguments": {}}])


if __name__ == "__main__":
    unittest.main()
