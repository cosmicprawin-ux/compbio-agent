"""Model endpoint and the deterministic backend used by the packaged demo."""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request


class BackendError(RuntimeError):
    """The model endpoint did not produce an acceptable reply."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise BackendError("Model endpoint redirects are disabled")


class LocalModel:
    """Use a user-started, loopback OpenAI-compatible server with native tools."""

    native_tools = True

    def __init__(self, base_url: str, model: str, max_tokens: int = 1536, timeout: int = 120):
        url = urllib.parse.urlsplit(base_url)
        if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "::1"}
                or url.username or url.password or url.query or url.fragment or url.port is None
                or url.path.rstrip("/") != "/v1"):
            raise ValueError("Use an explicit local endpoint such as http://127.0.0.1:8080/v1")
        if not isinstance(model, str) or not model.strip() or len(model) > 200:
            raise ValueError("A model alias of 1–200 characters is required")
        if type(max_tokens) is not int or not 1 <= max_tokens <= 4096:
            raise ValueError("max_tokens must be an integer between 1 and 4096")
        if type(timeout) is not int or not 1 <= timeout <= 600:
            raise ValueError("timeout_seconds must be an integer between 1 and 600")
        self.endpoint = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def complete(self, messages, tools=None):
        body = {"model": self.model, "messages": messages, "temperature": 0,
                "max_tokens": self.max_tokens, "stream": False, "seed": 42,
                "chat_template_kwargs": {"enable_thinking": False}}
        if tools:
            body.update(tools=tools, tool_choice="auto")
        headers = {"Content-Type": "application/json"}
        token = os.environ.get("COMPBIO_MODEL_TOKEN")
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(self.endpoint, data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise BackendError("Model response exceeds the transport limit")
            choice = json.loads(raw)["choices"][0]
            message = choice["message"]
            content = message.get("content") or ""
            if not isinstance(content, str) or "<|tool_call>" in content or "<|channel>thought" in content:
                raise BackendError("The serving backend did not return parsed visible content")
            proposals = []
            ids = set()
            for item in message.get("tool_calls") or []:
                tool_id = item["id"]
                name = item["function"]["name"]
                args = item["function"]["arguments"]
                if not isinstance(tool_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", tool_id):
                    raise BackendError("Invalid native tool-call ID")
                if tool_id in ids:
                    raise BackendError("Duplicate native tool-call ID")
                if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
                    raise BackendError("Invalid native tool name")
                if isinstance(args, str):
                    args = json.loads(args)
                if not isinstance(args, dict):
                    raise BackendError("Tool-call arguments must be a JSON object")
                ids.add(tool_id)
                proposals.append({"id": tool_id, "name": name, "arguments": args})
            return {"content": content, "tool_calls": proposals, "finish_reason": choice.get("finish_reason")}
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise BackendError(f"Local model request failed ({type(exc).__name__}): {exc}") from exc


class DemoModel:
    """Exercise a real graph with scripted replies and a synthetic skill."""

    native_tools = True

    def complete(self, messages, tools=None):
        if messages[-1]["role"] == "tool":
            return {"content": "The synthetic RMSD guide recommends checking the alignment selection and reference frame before comparing traces. The guide supplies a procedure, and this demo ran no analysis.",
                    "finish_reason": "stop"}
        if any("synthetic RMSD guide" in str(m.get("content", "")) for m in messages if m["role"] == "assistant"):
            return {"content": "For the same RMSD task, record the alignment selection, RMSD selection, reference frame, units, and trajectory identity.",
                    "finish_reason": "stop"}
        if not any(tool["function"]["name"] == "read_skill" for tool in tools or []):
            raise BackendError("The offline demo requires the read_skill tool")
        return {"content": "", "finish_reason": "tool_calls", "tool_calls": [
            {"id": "demo-read-guide", "name": "read_skill", "arguments": {"skill_id": "demo-rmsd"}}]}
