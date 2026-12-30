"""Model endpoint and the deterministic backend used by the packaged demo."""
from __future__ import annotations

import json
import math
import os
import re
from typing import Callable
import urllib.parse
import urllib.request


class BackendError(RuntimeError):
    """The model endpoint did not produce an acceptable reply."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise BackendError("Model endpoint redirects are disabled")


def _extract_metrics(raw_obj: object, allowed_keys: tuple[str, ...] | None = None) -> dict | None:
    """Safely extract bounded numeric/scalar telemetry (usage or timings) from server replies."""
    if not isinstance(raw_obj, dict):
        return None
    out = {}
    for key, value in list(raw_obj.items())[:32]:
        if allowed_keys is not None and key not in allowed_keys:
            continue
        if isinstance(value, bool):
            out[str(key)[:64]] = value
        elif isinstance(value, int):
            out[str(key)[:64]] = value
        elif isinstance(value, float) and math.isfinite(value):
            out[str(key)[:64]] = round(value, 4)
        elif isinstance(value, dict):
            nested = {
                str(nk)[:64]: nv
                for nk, nv in list(value.items())[:16]
                if isinstance(nv, (int, bool)) or (isinstance(nv, float) and math.isfinite(nv))
            }
            if nested:
                out[str(key)[:64]] = nested
    return out or None


_TIMING_KEYS = (
    "cache_n",
    "prompt_n",
    "prompt_ms",
    "prompt_per_token_ms",
    "prompt_per_second",
    "predicted_n",
    "predicted_ms",
    "predicted_per_token_ms",
    "predicted_per_second",
)

_THOUGHT_CHANNEL_RE = re.compile(r"<\|channel>thought\s*(.*?)<channel\|>\s*", re.S)
_THINK_TAG_RE = re.compile(r"<think>\s*(.*?)</think>\s*", re.S)
_RAW_TOOL_MARKERS = ("<|tool_call>", "<tool_call|>", '<|"|>')
_THOUGHT_TAG_PAIRS = (
    ("<|channel>thought", "<channel|>"),
    ("<think>", "</think>"),
)
_STREAM_OPEN_HOLD_TAGS = tuple(open_tag for open_tag, _ in _THOUGHT_TAG_PAIRS) + _RAW_TOOL_MARKERS


def _longest_prefix_suffix(text: str, needles: tuple[str, ...]) -> int:
    """Return length of the longest suffix of text that is a proper prefix of any needle."""
    if not text:
        return 0
    best = 0
    for needle in needles:
        max_len = min(len(text), len(needle) - 1)
        for length in range(max_len, best, -1):
            if text.endswith(needle[:length]):
                best = length
                break
    return best


class _ThinkingStreamFilter:
    """Stateful SSE token filter suppressing thought blocks and raw tool markers across chunk boundaries."""

    def __init__(self) -> None:
        self.in_thought = False
        self.close_tag = ""
        self.pending = ""
        self.trim_leading_ws = False
        self.suppressed = False

    def feed(self, piece: str) -> str:
        if not piece or self.suppressed:
            return ""
        self.pending += piece
        emitted: list[str] = []
        while self.pending:
            if self.in_thought:
                idx = self.pending.find(self.close_tag)
                if idx != -1:
                    self.pending = self.pending[idx + len(self.close_tag):]
                    self.in_thought = False
                    self.close_tag = ""
                    self.trim_leading_ws = True
                    continue
                hold = _longest_prefix_suffix(self.pending, (self.close_tag,))
                self.pending = self.pending[-hold:] if hold else ""
                break

            if self.trim_leading_ws:
                stripped = self.pending.lstrip()
                if not stripped:
                    self.pending = ""
                    break
                self.pending = stripped
                self.trim_leading_ws = False

            earliest_pos = None
            earliest_kind = None
            earliest_tag = ""
            earliest_close = ""
            for open_tag, close_tag in _THOUGHT_TAG_PAIRS:
                pos = self.pending.find(open_tag)
                if pos != -1 and (earliest_pos is None or pos < earliest_pos):
                    earliest_pos = pos
                    earliest_kind = "thought"
                    earliest_tag = open_tag
                    earliest_close = close_tag
            for marker in _RAW_TOOL_MARKERS:
                pos = self.pending.find(marker)
                if pos != -1 and (earliest_pos is None or pos < earliest_pos):
                    earliest_pos = pos
                    earliest_kind = "tool_marker"
                    earliest_tag = marker

            if earliest_pos is not None:
                if earliest_pos > 0:
                    emitted.append(self.pending[:earliest_pos])
                if earliest_kind == "thought":
                    self.pending = self.pending[earliest_pos + len(earliest_tag):]
                    self.in_thought = True
                    self.close_tag = earliest_close
                    continue
                self.pending = ""
                self.suppressed = True
                break

            hold = _longest_prefix_suffix(self.pending, _STREAM_OPEN_HOLD_TAGS)
            if hold:
                safe = self.pending[:-hold]
                if safe:
                    emitted.append(safe)
                self.pending = self.pending[-hold:]
            else:
                emitted.append(self.pending)
                self.pending = ""
            break
        return "".join(emitted)

    def flush(self) -> str:
        if self.in_thought or self.suppressed or not self.pending:
            self.pending = ""
            return ""
        out = self.pending.lstrip() if self.trim_leading_ws else self.pending
        self.pending = ""
        self.trim_leading_ws = False
        if any(m in out for m in _RAW_TOOL_MARKERS):
            return ""
        return out


def _split_thinking_content(content: str, reasoning: str, enable_thinking: bool) -> tuple[str, str]:
    """Validate visible content and extract reasoning channels/tags (<|channel>thought and <think>)."""
    if not isinstance(content, str) or any(marker in content for marker in _RAW_TOOL_MARKERS):
        raise BackendError("The serving backend did not return parsed visible content")
    extracted: list[str] = []
    cleaned = content
    if "<|channel>thought" in cleaned or "<channel|>" in cleaned:
        if not enable_thinking:
            raise BackendError("The serving backend did not return parsed visible content")
        extracted.extend(m.strip() for m in _THOUGHT_CHANNEL_RE.findall(cleaned) if m.strip())
        cleaned = _THOUGHT_CHANNEL_RE.sub("", cleaned).strip()
        if "<|channel>thought" in cleaned or "<channel|>" in cleaned:
            raise BackendError("Incomplete thinking channel packet in model content")
    if "<think>" in cleaned or "</think>" in cleaned:
        think_matches = _THINK_TAG_RE.findall(cleaned)
        if any("<think>" in m or "</think>" in m for m in think_matches):
            raise BackendError("Nested or unbalanced <think> block in model content")
        extracted.extend(m.strip() for m in think_matches if m.strip())
        cleaned = _THINK_TAG_RE.sub("", cleaned).strip()
        if "<think>" in cleaned or "</think>" in cleaned:
            raise BackendError("Incomplete <think> block in model content")
    merged_reasoning = "\n".join(part for part in [reasoning.strip(), *extracted] if part)
    return cleaned, merged_reasoning


def _validate_tool_calls(raw_calls: list | None) -> list[dict]:
    proposals = []
    ids = set()
    for item in raw_calls or []:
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
            args = json.loads(args) if args.strip() else {}
        if not isinstance(args, dict):
            raise BackendError("Tool-call arguments must be a JSON object")
        ids.add(tool_id)
        proposals.append({"id": tool_id, "name": name, "arguments": args})
    return proposals


def _validate_temperature(value: float | int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 <= float(value) <= 2.0:
        raise ValueError("temperature must be a finite number between 0.0 and 2.0")
    return float(value)


def _validate_top_p(value: float | int | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 < float(value) <= 1.0:
        raise ValueError("top_p must be a finite number in (0.0, 1.0]")
    return float(value)


class LocalModel:
    """Use a user-started, loopback OpenAI-compatible server with native tools."""

    native_tools = True

    def __init__(
        self,
        base_url: str,
        model: str,
        max_tokens: int = 1536,
        timeout: int = 120,
        *,
        temperature: float = 0.0,
        top_p: float | None = None,
        enable_thinking: bool = False,
        send_chat_template_kwargs: bool = True,
    ):
        url = urllib.parse.urlsplit(base_url)
        if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "::1"}
                or url.username or url.password or url.query or url.fragment or url.port is None
                or url.path.rstrip("/") != "/v1"):
            raise ValueError("Use an explicit local endpoint such as http://127.0.0.1:8080/v1")
        if not isinstance(model, str) or not model.strip() or len(model) > 200:
            raise ValueError("A model alias of 1–200 characters is required")
        if type(max_tokens) is not int or not 1 <= max_tokens <= 8192:
            raise ValueError("max_tokens must be an integer between 1 and 8192")
        if type(timeout) is not int or not 1 <= timeout <= 600:
            raise ValueError("timeout_seconds must be an integer between 1 and 600")
        if not isinstance(enable_thinking, bool):
            raise ValueError("enable_thinking must be a boolean")
        if not isinstance(send_chat_template_kwargs, bool):
            raise ValueError("send_chat_template_kwargs must be a boolean")
        self.endpoint = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.temperature = _validate_temperature(temperature)
        self.top_p = _validate_top_p(top_p)
        self.enable_thinking = enable_thinking
        self.send_chat_template_kwargs = send_chat_template_kwargs
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def _consume_sse(
        self,
        response,
        *,
        enable_thinking: bool,
        on_token: Callable[[str], None] | None,
    ) -> dict:
        total_bytes = 0
        content_parts: list[str] = []
        reasoning_parts: list[str] = []
        tool_accum: dict[int, dict] = {}
        finish_reason: str | None = None
        usage = None
        timings = None
        stream_filter = _ThinkingStreamFilter()

        for raw_line in response:
            total_bytes += len(raw_line)
            if total_bytes > 4_000_000:
                raise BackendError("Model streaming response exceeds the transport limit")
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or line.startswith(":"):
                continue
            if not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if not data_str or data_str == "[DONE]":
                break
            chunk = json.loads(data_str)
            if not isinstance(chunk, dict):
                raise BackendError("Invalid SSE chunk object")
            if isinstance(chunk.get("usage"), dict):
                usage = _extract_metrics(chunk.get("usage"))
            if isinstance(chunk.get("timings"), dict):
                timings = _extract_metrics(chunk.get("timings"), allowed_keys=_TIMING_KEYS)
            choices = chunk.get("choices") or []
            if not choices:
                continue
            choice = choices[0]
            if choice.get("finish_reason") is not None:
                finish_reason = choice.get("finish_reason")
            delta = choice.get("delta") or {}
            if not isinstance(delta, dict):
                continue
            rc = delta.get("reasoning_content")
            if rc is None:
                rc = delta.get("reasoning")
            if isinstance(rc, str) and rc:
                reasoning_parts.append(rc)
            piece = delta.get("content")
            if isinstance(piece, str) and piece:
                content_parts.append(piece)
                if callable(on_token):
                    visible_piece = stream_filter.feed(piece)
                    if visible_piece:
                        on_token(visible_piece)
            for tc in delta.get("tool_calls") or []:
                idx = tc.get("index", 0)
                if not isinstance(idx, int) or idx < 0 or idx > 64:
                    raise BackendError("Invalid streaming tool-call index")
                slot = tool_accum.setdefault(idx, {"id": "", "function": {"name": "", "arguments": ""}})
                if isinstance(tc.get("id"), str) and tc["id"]:
                    slot["id"] = tc["id"]
                fn = tc.get("function") or {}
                if isinstance(fn.get("name"), str) and fn["name"]:
                    slot["function"]["name"] += fn["name"]
                if isinstance(fn.get("arguments"), str) and fn["arguments"]:
                    slot["function"]["arguments"] += fn["arguments"]

        raw_content = "".join(content_parts)
        raw_reasoning = "".join(reasoning_parts)
        content, reasoning = _split_thinking_content(raw_content, raw_reasoning, enable_thinking)
        if callable(on_token):
            tail_piece = stream_filter.flush()
            if tail_piece:
                on_token(tail_piece)
        ordered_calls = [tool_accum[i] for i in sorted(tool_accum)]
        proposals = _validate_tool_calls(ordered_calls)
        result: dict = {"content": content, "tool_calls": proposals, "finish_reason": finish_reason}
        if reasoning:
            result["reasoning_content"] = reasoning[:12_000]
        if usage is not None:
            result["usage"] = usage
        if timings is not None:
            result["timings"] = timings
        return result

    def complete(
        self,
        messages,
        tools=None,
        *,
        stream: bool = False,
        on_token: Callable[[str], None] | None = None,
        temperature: float | None = None,
        top_p: float | None = None,
        enable_thinking: bool | None = None,
    ):
        eff_temp = self.temperature if temperature is None else _validate_temperature(temperature)
        eff_top_p = self.top_p if top_p is None else _validate_top_p(top_p)
        eff_thinking = self.enable_thinking if enable_thinking is None else bool(enable_thinking)
        use_stream = bool(stream)

        body: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": eff_temp,
            "max_tokens": self.max_tokens,
            "stream": use_stream,
            "seed": 42,
        }
        if self.send_chat_template_kwargs:
            body["chat_template_kwargs"] = {"enable_thinking": eff_thinking}
        if eff_top_p is not None:
            body["top_p"] = eff_top_p
        if use_stream:
            body["stream_options"] = {"include_usage": True}
        if tools:
            body.update(tools=tools, tool_choice="auto")
        headers = {"Content-Type": "application/json"}
        token = os.environ.get("COMPBIO_MODEL_TOKEN")
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(self.endpoint, data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                if use_stream:
                    return self._consume_sse(response, enable_thinking=eff_thinking, on_token=on_token)
                raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise BackendError("Model response exceeds the transport limit")
            payload = json.loads(raw)
            choice = payload["choices"][0]
            message = choice["message"]
            raw_content = message.get("content") or ""
            raw_reasoning = message.get("reasoning_content")
            if raw_reasoning is None:
                raw_reasoning = message.get("reasoning")
            raw_reasoning = raw_reasoning if isinstance(raw_reasoning, str) else ""
            content, reasoning = _split_thinking_content(raw_content, raw_reasoning, eff_thinking)
            proposals = _validate_tool_calls(message.get("tool_calls"))
            result: dict = {"content": content, "tool_calls": proposals, "finish_reason": choice.get("finish_reason")}
            if reasoning:
                result["reasoning_content"] = reasoning[:12_000]
            usage = _extract_metrics(payload.get("usage"))
            if usage is not None:
                result["usage"] = usage
            timings = _extract_metrics(payload.get("timings"), allowed_keys=_TIMING_KEYS)
            if timings is not None:
                result["timings"] = timings
            return result
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise BackendError(f"Local model request failed ({type(exc).__name__}): {exc}") from exc


class DemoModel:
    """Exercise a real graph with scripted replies and a synthetic skill."""

    native_tools = True

    def complete(self, messages, tools=None, *, stream: bool = False, on_token=None, **_kwargs):
        if messages[-1]["role"] == "tool":
            reply = {"content": "The synthetic RMSD guide recommends checking the alignment selection and reference frame before comparing traces. The guide supplies a procedure, and this demo ran no analysis.",
                     "finish_reason": "stop"}
        elif any("synthetic RMSD guide" in str(m.get("content", "")) for m in messages if m["role"] == "assistant"):
            reply = {"content": "For the same RMSD task, record the alignment selection, RMSD selection, reference frame, units, and trajectory identity.",
                     "finish_reason": "stop"}
        elif not any(tool["function"]["name"] == "read_skill" for tool in tools or []):
            raise BackendError("The offline demo requires the read_skill tool")
        else:
            return {"content": "", "finish_reason": "tool_calls", "tool_calls": [
                {"id": "demo-read-guide", "name": "read_skill", "arguments": {"skill_id": "demo-rmsd"}}]}
        if stream and callable(on_token) and reply.get("content"):
            on_token(reply["content"])
        return reply
