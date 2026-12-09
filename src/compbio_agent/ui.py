"""Clean, accessible, zero-dependency terminal UI helpers for CompBio Agent."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys
from typing import TextIO


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_INLINE_STYLE_RE = re.compile(r"(`[^`\n]+`|\*\*[^*\n]+\*\*)")
_HEADING_LINE_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_BULLET_LINE_RE = re.compile(r"^(\s*)[*-]\s+(.+)$")


def strip_ansi(text: str) -> str:
    """Remove ANSI SGR escape sequences from text."""
    return _ANSI_RE.sub("", text)


def supports_color(stream: TextIO | None = None, *, force: bool | None = None, no_color: bool = False) -> bool:
    """Detect whether ANSI color output is appropriate for the target stream."""
    if no_color or "NO_COLOR" in os.environ or os.environ.get("TERM") == "dumb":
        return False
    if force is not None:
        return bool(force)
    target = stream if stream is not None else sys.stdout
    isatty = getattr(target, "isatty", None)
    return bool(callable(isatty) and isatty())


@dataclass(frozen=True)
class Theme:
    """Harmonious ANSI palette that stays legible on both dark and light terminals."""

    enabled: bool = False

    def _wrap(self, text: str, code: str, *, readline_safe: bool = False) -> str:
        if not self.enabled or not text:
            return text
        if readline_safe:
            return f"\001\033[{code}m\002{text}\001\033[0m\002"
        return f"\033[{code}m{text}\033[0m"

    def user_prompt(self, label: str = "You › ", *, readline_safe: bool = True) -> str:
        """Distinct bold-cyan user prompt, wrapped with \\001/\\002 for readline safety."""
        return self._wrap(label, "1;36", readline_safe=readline_safe)

    def assistant_header(self, label: str = "CompBio") -> str:
        """Distinct bold-green assistant label."""
        return self._wrap(label, "1;32")

    def brand(self, text: str = "CompBio") -> str:
        return self._wrap(text, "1;32")

    def bold(self, text: str) -> str:
        return self._wrap(text, "1")

    def muted(self, text: str) -> str:
        return self._wrap(text, "2")

    def accent(self, text: str) -> str:
        return self._wrap(text, "36")

    def warn(self, text: str) -> str:
        return self._wrap(text, "33")

    def error(self, text: str) -> str:
        return self._wrap(text, "1;31")

    def success(self, text: str) -> str:
        """Distinct bold-blue host confirmation color (green is reserved for CompBio)."""
        return self._wrap(text, "1;34")


def human_mode_label(scheduler_mode: str, site_profile: str) -> str:
    """Turn internal scheduler/profile tokens into a plain-English mode label."""
    if scheduler_mode == "slurm":
        return "Palmetto Slurm" if site_profile == "palmetto" else "Slurm"
    if scheduler_mode == "disabled":
        return "Chat (no scheduler)"
    if site_profile == "palmetto":
        return "Palmetto Chat (read-only)"
    return "Chat (read-only)"


def format_startup_banner(
    *,
    version: str = "",
    session_id: str,
    model_name: str,
    scheduler_mode: str,
    site_profile: str,
    skill_count: int,
    active_objective: str | None = None,
    readable_roots: tuple[Path, ...] | list[Path] = (),
    pending_plans: int = 0,
    theme: Theme | None = None,
) -> str:
    """Render a concise, non-robotic 4–5 line startup header."""
    del version  # Kept for backwards-compatible callers; intentionally omitted from banner display.
    t = theme or Theme(enabled=False)
    lines = [
        f"{t.brand('CompBio')} — Computational Biophysics & Bioinformatics Assistant",
    ]
    if active_objective and active_objective.strip():
        snippet = " ".join(active_objective.strip().split())
        if len(snippet) > 72:
            snippet = snippet[:69] + "…"
        lines.append(f"Session:   {t.bold(session_id)} {t.muted('(resuming: ' + snippet + ')')}")
    else:
        lines.append(f"Session:   {t.bold(session_id)} {t.muted('(new)')}")

    mode_str = human_mode_label(scheduler_mode, site_profile)
    lines.append(
        f"Model:     {model_name}  {t.muted('·')}  Mode: {mode_str}  {t.muted('·')}  Skills: {skill_count}"
    )

    ws_bits: list[str] = []
    if readable_roots:
        names = [Path(r).name or str(r) for r in readable_roots]
        shown = ", ".join(names[:3]) + (f" (+{len(names) - 3})" if len(names) > 3 else "")
        ws_bits.append(f"Workspace: {t.accent(shown)}")
    if pending_plans > 0:
        ws_bits.append(t.warn(f"Pending plans: {pending_plans}"))
    if ws_bits:
        lines.append(("  " + t.muted("·") + "  ").join(ws_bits))

    lines.append(t.muted("Type your question below. Use /help for commands or /quit to exit."))
    return "\n".join(lines)


def format_progress_event(event: dict, theme: Theme | None = None) -> str | None:
    """Format graph progress events as concise, dimmed, human-readable lines."""
    if not isinstance(event, dict):
        return None
    t = theme or Theme(enabled=False)
    kind = event.get("event")
    if kind == "host_skill_selection":
        ids = [str(i) for i in (event.get("ids") or []) if i]
        if not ids:
            return None
        shown = ", ".join(ids[:4]) + (f" (+{len(ids) - 4})" if len(ids) > 4 else "")
        return t.muted(f"  ↳ Reading skills: {shown}")
    if kind == "tool_start":
        label = event.get("label")
        if isinstance(label, str) and label.strip():
            return t.muted(f"  ↳ {label.strip()}…")
        name = str(event.get("name") or "tool")
        return t.muted(f"  ↳ Running {name}…")
    if kind == "host_tool_result":
        name = str(event.get("name") or "tool")
        status = str(event.get("status") or "")
        if status in ("error", "rejected"):
            return t.warn(f"  ↳ {name} hit an issue — adjusting…")
        if status == "returned":
            return t.muted(f"  ↳ Finished {name}")
    return None


def _style_inline(text: str, theme: Theme) -> str:
    if not theme.enabled:
        return text

    def _replace(match: re.Match) -> str:
        token = match.group(0)
        if token.startswith("`") and token.endswith("`"):
            return theme.accent(token[1:-1])
        if token.startswith("**") and token.endswith("**"):
            return theme.bold(token[2:-2])
        return token

    return _INLINE_STYLE_RE.sub(_replace, text)


_LATEX_TEXT_RE = re.compile(r"\\text\{([^{}]*)\}")
_INLINE_MATH_RE = re.compile(r"(?<!\$)\$(?!\$|\s)([^$\n]{1,120}?)(?<!\$|\s)\$(?!\$)")
_LATEX_REPLACEMENTS = (
    (r"\rightarrow", "→"),
    (r"\leftarrow", "←"),
    (r"\leftrightarrow", "↔"),
    (r"\Rightarrow", "⇒"),
    (r"\Delta\Delta G", "ΔΔG"),
    (r"\Delta G", "ΔG"),
    (r"\Delta", "Δ"),
    (r"\AA", "Å"),
    (r"\angstrom", "Å"),
    (r"\sim", "~"),
    (r"\approx", "≈"),
    (r"\le", "≤"),
    (r"\leq", "≤"),
    (r"\ge", "≥"),
    (r"\geq", "≥"),
    (r"\pm", "±"),
    (r"\times", "×"),
    (r"\mu", "µ"),
    (r"\alpha", "α"),
    (r"\beta", "β"),
    (r"\varepsilon", "ε"),
    (r"\epsilon", "ε"),
    (r"\infty", "∞"),
)


def sanitize_terminal_latex(text: str) -> str:
    """Convert stray inline LaTeX math tokens into clean plain-terminal Unicode."""
    if "\\" not in text and "$" not in text and "[ ]" not in text:
        return text

    def _clean_math(expr: str) -> str:
        out = expr
        for _ in range(3):
            updated = _LATEX_TEXT_RE.sub(r"\1", out)
            if updated == out:
                break
            out = updated
        for src, dst in _LATEX_REPLACEMENTS:
            out = out.replace(src, dst)
        out = out.replace("--", "–").replace("\\,", " ").replace("\\ ", " ")
        return re.sub(r"\s{2,}", " ", out).strip()

    # Only rewrite $...$ when it looks like LaTeX math (contains \ or comparison/math ops),
    # leaving shell variables ($HOME, $SLURM_JOB_ID) and dollar amounts ($100) intact.
    def _sub_inline(match: re.Match) -> str:
        inner = match.group(1)
        if "\\" in inner or any(tok in inner for tok in ("<", ">", "=", "^", "_", "~", "->")):
            return _clean_math(inner)
        return match.group(0)

    cleaned = _INLINE_MATH_RE.sub(_sub_inline, text)
    if "\\" in cleaned:
        for src, dst in _LATEX_REPLACEMENTS:
            cleaned = cleaned.replace(src, dst)
    cleaned = re.sub(r"^(\s*(?:\d+\.|-|\*)\s+)\[ \]\s+", r"\1☐ ", cleaned)
    return cleaned


def _format_prose_line(line: str, theme: Theme) -> str:
    line = sanitize_terminal_latex(line)
    if not theme.enabled:
        return line
    heading = _HEADING_LINE_RE.match(line)
    if heading:
        return theme.bold(heading.group(2))
    bullet = _BULLET_LINE_RE.match(line)
    if bullet:
        return f"{bullet.group(1)}{theme.accent('•')} {_style_inline(bullet.group(2), theme)}"
    return _style_inline(line, theme)


def render_markdown(text: str, theme: Theme | None = None) -> str:
    """Render light Markdown (headings, bold, inline code, fenced code blocks) cleanly."""
    t = theme or Theme(enabled=False)
    if not text:
        return ""
    out: list[str] = []
    in_code = False
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            if not in_code:
                lang = stripped[3:].strip()
                in_code = True
                header = f"  ┌─ {lang}" if lang else "  ┌─"
                out.append(t.muted(header) if t.enabled else raw_line)
            else:
                in_code = False
                out.append(t.muted("  └─") if t.enabled else raw_line)
            continue
        if in_code:
            if t.enabled:
                out.append(f"  {t.muted('│')} {t.accent(raw_line)}")
            else:
                out.append(raw_line)
        else:
            out.append(_format_prose_line(raw_line, t))
    return "\n".join(out)


class StreamingMarkdownWriter:
    """Safe incremental writer for streamed LLM tokens with light Markdown styling.

    When color is disabled, tokens flush immediately without ANSI codes.
    When color is enabled, complete lines and safe prose spans stream smoothly
    while headings, inline code/bold, and fenced code blocks style cleanly.
    """

    def __init__(self, stream: TextIO, theme: Theme):
        self.stream = stream
        self.theme = theme
        self._line_buf = ""
        self._in_code = False
        self._wrote_any = False
        self._ended_with_newline = True

    @property
    def wrote_any(self) -> bool:
        return self._wrote_any

    def write(self, piece: str) -> None:
        if not piece:
            return
        self._wrote_any = True
        if not self.theme.enabled:
            self.stream.write(piece)
            self.stream.flush()
            self._ended_with_newline = piece.endswith("\n")
            return
        self._line_buf += piece
        while "\n" in self._line_buf:
            line, self._line_buf = self._line_buf.split("\n", 1)
            self._emit_complete_line(line)

    def _emit_complete_line(self, line: str) -> None:
        stripped = line.strip()
        if stripped.startswith("```"):
            if not self._in_code:
                lang = stripped[3:].strip()
                self._in_code = True
                header = f"  ┌─ {lang}" if lang else "  ┌─"
                self.stream.write(self.theme.muted(header) + "\n")
            else:
                self._in_code = False
                self.stream.write(self.theme.muted("  └─") + "\n")
            self.stream.flush()
            self._ended_with_newline = True
            return
        if self._in_code:
            self.stream.write(f"  {self.theme.muted('│')} {self.theme.accent(line)}\n")
        else:
            self.stream.write(_format_prose_line(line, self.theme) + "\n")
        self.stream.flush()
        self._ended_with_newline = True

    def finish(self) -> None:
        if not self._wrote_any:
            return
        if self.theme.enabled and self._line_buf:
            self._emit_complete_line(self._line_buf)
            self._line_buf = ""
        elif not self._ended_with_newline:
            self.stream.write("\n")
            self.stream.flush()
            self._ended_with_newline = True


def format_plan_card(
    plan_id: str,
    plan: dict | None,
    *,
    config_path: Path | None = None,
    session: str = "default",
    theme: Theme | None = None,
) -> str:
    """Render a clear, visually distinct Plan Summary Card with copy-ready approve CLI."""
    t = theme or Theme(enabled=False)
    payload = plan if isinstance(plan, dict) else {}
    res = payload.get("resources") if isinstance(payload.get("resources"), dict) else {}
    cpus = res.get("cpus", payload.get("cpus", "?"))
    mem = res.get("memory_gb", payload.get("memory_gb", "?"))
    mins = res.get("minutes", payload.get("minutes", "?"))
    res_parts = [f"{cpus} CPU", f"{mem} GiB RAM", f"{mins} min"]
    if res.get("gpus"):
        gpu_label = f"{res['gpu_type']}:" if res.get("gpu_type") else ""
        res_parts.append(f"GPUs={gpu_label}{res['gpus']}")
    if res.get("constraint"):
        res_parts.append(f"constraint={res['constraint']}")
    if payload.get("array_spec"):
        res_parts.append(f"array={payload['array_spec']}")
    if payload.get("dependency_afterok"):
        res_parts.append(f"afterok={payload['dependency_afterok']}")
    if payload.get("clean_env"):
        res_parts.append("clean_env=true")

    files = payload.get("files") if isinstance(payload.get("files"), dict) else {}
    staged_inputs = sorted(k for k in files if k.startswith("inputs/"))
    outputs = payload.get("outputs") if isinstance(payload.get("outputs"), list) else []
    out_names = [str(o.get("path")) for o in outputs if isinstance(o, dict) and o.get("path")]
    log_checks = payload.get("log_checks") if isinstance(payload.get("log_checks"), dict) else None

    cfg_str = str(config_path) if config_path else "CONFIG.json"
    bar = t.warn("│")
    approve_cmd = (
        f"compbio-agent approve --config {cfg_str} --session {session} "
        f"--plan-id {plan_id} --authorize-plan {plan_id}"
    )
    lines = [
        t.warn("┌─ Sealed Plan Summary (NOT submitted; host approval required) ─────────"),
        f"{bar} {t.bold('Plan ID:')}     {t.accent(plan_id)}",
        f"{bar} {t.bold('Job:')}         {payload.get('job_name', '?')} ({payload.get('task_kind', '?')}, scheduler={payload.get('scheduler', '?')})",
    ]
    if payload.get("interpreter"):
        lines.append(f"{bar} {t.bold('Interpreter:')} {payload['interpreter']}")
    if payload.get("script_name"):
        lines.append(f"{bar} {t.bold('Script name:')} {payload['script_name']}")
    if payload.get("script_path"):
        lines.append(f"{bar} {t.bold('Script:')}      {payload['script_path']}")
    if payload.get("after_plan_id"):
        lines.append(f"{bar} {t.bold('After plan:')}  {t.accent(str(payload['after_plan_id'])[:12])} {t.muted('(approve prerequisite first; auto --dependency=afterok)')}")
    lines.append(f"{bar} {t.bold('Resources:')}   " + " | ".join(res_parts))
    if staged_inputs:
        preview = ", ".join(staged_inputs[:6]) + (f" (+{len(staged_inputs) - 6} more)" if len(staged_inputs) > 6 else "")
        lines.append(f"{bar} {t.bold(f'Inputs ({len(staged_inputs)}):')}  {preview}")
    if out_names:
        preview = ", ".join(out_names[:6]) + (f" (+{len(out_names) - 6} more)" if len(out_names) > 6 else "")
        lines.append(f"{bar} {t.bold(f'Outputs ({len(out_names)}):')} {preview}")
    if log_checks:
        mc = len(log_checks.get("must_contain", []))
        mnc = len(log_checks.get("must_not_contain", []))
        lines.append(f"{bar} {t.bold('Log checks:')}  must_contain={mc}, must_not_contain={mnc}")
    lines.append(f"{bar} {t.warn('To submit from this chat, type:')}")
    lines.append(f"{bar}   {t.accent(f'/approve {plan_id[:12]}')}  {t.muted('(asks for explicit yes/no confirmation)')}")
    lines.append(f"{bar} {t.muted('Or from another shell:')}")
    lines.append(f"{bar}   {t.muted(approve_cmd)}")
    lines.append(t.warn("└───────────────────────────────────────────────────────────────────────"))
    return "\n".join(lines)


def format_help(theme: Theme | None = None) -> str:
    """Format clean two-column local REPL command help."""
    t = theme or Theme(enabled=False)
    rows = [
        ("/status", "Show session state, mode, active objective, and Project Brief"),
        ("/env [filter]", "Show discovered read-only environments from environments_file"),
        ("/files [pattern]", "List readable workspace files"),
        ("/plans", "List sealed plans in this session (newest first)"),
        ("/inspect <id>", "Show Plan Summary Card for a full ID or 8+ hex prefix"),
        ("/approve <id>", "Review and submit a sealed plan to Slurm (requires yes/no)"),
        ("/job <job_id>", "Check live Slurm status/accounting for a submitted job ID"),
        ("/skills", "Show recently selected and read skills"),
        ("/history [n]", "Show recent saved conversation turns (default 6)"),
        ("/compact", "Distill older turns into the rolling Project Brief"),
        ("/think", "Toggle opt-in model thinking channel ON/OFF"),
        ("/reset", "Clear active objective, hints, and Project Brief (keeps history/plans)"),
        ("/quit  (or :quit)", "Save and exit interactive chat"),
    ]
    lines = [t.bold("Local commands") + " " + t.muted("(instant, no model call)")]
    for cmd, desc in rows:
        lines.append(f"  {t.accent(cmd.ljust(19))} {desc}")
    return "\n".join(lines)


def format_status(
    *,
    session_id: str,
    message_count: int,
    turn_count: int,
    scheduler_mode: str,
    site_profile: str,
    thinking_on: bool,
    active_objective: str | None,
    active_hints: list[str] | None,
    project_brief_md: str | None,
    theme: Theme | None = None,
) -> str:
    """Format clean, scannable /status output."""
    t = theme or Theme(enabled=False)
    thinking_str = t.warn("ON") if thinking_on else t.muted("OFF")
    lines = [
        f"{t.bold('Session:')}   {session_id} {t.muted(f'({message_count} saved messages, turn {turn_count})')}",
        f"{t.bold('Mode:')}      {human_mode_label(scheduler_mode, site_profile)}  {t.muted('·')}  Thinking: {thinking_str}",
        f"{t.bold('Objective:')} {active_objective or t.muted('(none)')}",
    ]
    if active_hints:
        lines.append(f"{t.bold('Hints:')}     " + ", ".join(str(h) for h in active_hints))
    if project_brief_md:
        lines.append(t.bold("Project Brief:") + "\n" + project_brief_md)
    return "\n".join(lines)
