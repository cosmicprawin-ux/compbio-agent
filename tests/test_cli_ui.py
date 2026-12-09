"""Unit tests for terminal UI formatting, colors, readline safety, and Markdown rendering."""
from __future__ import annotations

from io import StringIO
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from compbio_agent.cli import parser
from compbio_agent.ui import (
    StreamingMarkdownWriter,
    Theme,
    format_help,
    format_plan_card,
    format_progress_event,
    format_startup_banner,
    format_status,
    render_markdown,
    strip_ansi,
    supports_color,
)


class ColorAndReadlineTests(unittest.TestCase):
    def test_supports_color_respects_tty_no_color_term_dumb_and_flag(self):
        class FakeTTY:
            def __init__(self, tty: bool):
                self._tty = tty

            def isatty(self) -> bool:
                return self._tty

        with patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True):
            self.assertTrue(supports_color(FakeTTY(True)))
            self.assertFalse(supports_color(FakeTTY(False)))
            self.assertFalse(supports_color(FakeTTY(True), no_color=True))

        with patch.dict(os.environ, {"TERM": "xterm-256color", "NO_COLOR": "1"}, clear=True):
            self.assertFalse(supports_color(FakeTTY(True)))
            self.assertFalse(supports_color(FakeTTY(True), force=True))

        with patch.dict(os.environ, {"TERM": "dumb"}, clear=True):
            self.assertFalse(supports_color(FakeTTY(True)))

    def test_distinct_user_vs_assistant_colors_and_readline_wrappers(self):
        colored = Theme(enabled=True)
        plain = Theme(enabled=False)

        user_rl = colored.user_prompt("You › ", readline_safe=True)
        asst = colored.assistant_header("CompBio")
        self.assertIn("\001\033[1;36m\002You › \001\033[0m\002", user_rl)
        self.assertIn("\033[1;32mCompBio\033[0m", asst)
        self.assertNotEqual(
            user_rl.split("You")[0].replace("\001", "").replace("\002", ""),
            asst.split("CompBio")[0],
        )

        # Disabled theme emits zero escape sequences and zero readline markers.
        plain_user = plain.user_prompt("You › ", readline_safe=True)
        plain_asst = plain.assistant_header("CompBio")
        self.assertEqual(plain_user, "You › ")
        self.assertEqual(plain_asst, "CompBio")
        self.assertNotIn("\033", plain_user)
        self.assertNotIn("\001", plain_user)
        self.assertNotIn("\033", plain_asst)

    def test_cli_chat_parser_supports_no_color_flag(self):
        args = parser().parse_args(["chat", "--config", "cfg.json", "--no-color"])
        self.assertTrue(args.no_color)
        args_default = parser().parse_args(["chat", "--config", "cfg.json"])
        self.assertFalse(args_default.no_color)


class BannerProgressAndMarkdownTests(unittest.TestCase):
    def test_startup_banner_new_and_resuming_sessions(self):
        plain = Theme(enabled=False)
        new_banner = format_startup_banner(
            version="0.5.0",
            session_id="my-project",
            model_name="gemma-4-31b-it",
            scheduler_mode="mock",
            site_profile="none",
            skill_count=462,
            theme=plain,
        )
        lines = new_banner.splitlines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(lines[0], "CompBio — Computational Biophysics & Bioinformatics Assistant")
        self.assertNotIn("v0.5.0", new_banner)
        self.assertIn("my-project (new)", lines[1])
        self.assertIn("Chat (read-only)", lines[2])
        self.assertIn("Skills: 462", lines[2])
        self.assertNotIn("\033", new_banner)

        colored = Theme(enabled=True)
        resume_banner = format_startup_banner(
            version="0.5.0",
            session_id="1ubi-run",
            model_name="gemma-4-31b-it",
            scheduler_mode="slurm",
            site_profile="palmetto",
            skill_count=462,
            active_objective="Continue 1UBI GROMACS simulation on A100",
            readable_roots=(Path("/tmp/work/1ubi-handoff"),),
            pending_plans=2,
            theme=colored,
        )
        clean = strip_ansi(resume_banner)
        self.assertEqual(len(clean.splitlines()), 5)
        self.assertIn("resuming: Continue 1UBI GROMACS simulation on A100", clean)
        self.assertIn("Palmetto Slurm", clean)
        self.assertIn("Workspace: 1ubi-handoff", clean)
        self.assertIn("Pending plans: 2", clean)

    def test_progress_events_are_human_readable_and_never_raw_json(self):
        plain = Theme(enabled=False)
        s_line = format_progress_event(
            {"event": "host_skill_selection", "ids": ["gromacs-continuation", "palmetto-slurm-jobs"]},
            theme=plain,
        )
        self.assertEqual(s_line, "  ↳ Reading skills: gromacs-continuation, palmetto-slurm-jobs")
        t_line = format_progress_event({"event": "tool_start", "name": "inspect_structure"}, theme=plain)
        self.assertEqual(t_line, "  ↳ Running inspect_structure…")
        e_line = format_progress_event({"event": "host_tool_result", "name": "prepare_job", "status": "error"}, theme=plain)
        self.assertIn("prepare_job hit an issue", e_line)
        self.assertNotIn("{", s_line + t_line + e_line)

    def test_progress_event_uses_graph_human_tool_label_without_double_verb(self):
        from compbio_agent.graph import _human_tool_label

        plain = Theme(enabled=False)
        for tool_name in ("calc", "find_skills", "read_skill", "inspect_md_log", "prepare_job", "check_cluster_resources"):
            label = _human_tool_label(tool_name)
            line = format_progress_event({"event": "tool_start", "name": tool_name, "label": label}, theme=plain)
            self.assertEqual(line, f"  ↳ {label}…")
            self.assertNotIn("Running Running", line)
            self.assertNotIn("Running Inspecting", line)
            self.assertNotIn("Running Searching", line)
            self.assertNotIn("Running Reading", line)

    def test_markdown_renderer_and_streaming_writer(self):
        sample = (
            "### Energy Check\n"
            "- Use `gmx energy` to inspect **potential energy**.\n"
            "```bash\n"
            "gmx energy -f prod.edr -o pot.xvg\n"
            "```\n"
            "Done."
        )
        # Plain mode: zero ANSI sequences.
        plain_theme = Theme(enabled=False)
        plain_out = render_markdown(sample, theme=plain_theme)
        self.assertNotIn("\033", plain_out)
        self.assertIn("gmx energy -f prod.edr -o pot.xvg", plain_out)

        # Colored mode: renders headings, bullets, inline code, bold, and code borders cleanly.
        color_theme = Theme(enabled=True)
        color_out = render_markdown(sample, theme=color_theme)
        self.assertIn("\033[1mEnergy Check\033[0m", color_out)
        self.assertIn("┌─ bash", strip_ansi(color_out))
        self.assertIn("│ gmx energy -f prod.edr -o pot.xvg", strip_ansi(color_out))
        self.assertIn("└─", strip_ansi(color_out))

        # StreamingMarkdownWriter produces equivalent clean output across arbitrary token splits.
        buf = StringIO()
        writer = StreamingMarkdownWriter(buf, color_theme)
        for i in range(0, len(sample), 5):
            writer.write(sample[i:i + 5])
        writer.finish()
        streamed_clean = strip_ansi(buf.getvalue()).strip()
        self.assertEqual(streamed_clean, strip_ansi(color_out).strip())

        # StreamingMarkdownWriter in plain mode emits zero ANSI codes.
        buf_plain = StringIO()
        plain_writer = StreamingMarkdownWriter(buf_plain, plain_theme)
        plain_writer.write("Hello ")
        plain_writer.write("world")
        plain_writer.finish()
        self.assertEqual(buf_plain.getvalue(), "Hello world\n")
        self.assertNotIn("\033", buf_plain.getvalue())

    def test_plan_card_help_and_status_formatting(self):
        plan_id = "a" * 64
        plan = {
            "job_name": "gmx-1ubi",
            "task_kind": "scientific_script",
            "scheduler": "slurm",
            "interpreter": "/bin/bash",
            "resources": {"cpus": 4, "memory_gb": 16, "minutes": 30, "gpus": 1, "gpu_type": "a100", "constraint": "cpu_gen_icelake"},
            "files": {"inputs/prod.tpr": "1" * 64, "job-script": "2" * 64},
            "outputs": [{"path": "prod.xtc"}],
        }
        plain_card = format_plan_card(plan_id, plan, config_path=Path("cfg.json"), session="1ubi", theme=Theme(False))
        self.assertNotIn("\033", plain_card)
        self.assertIn("GPUs=a100:1", plain_card)
        self.assertIn("--authorize-plan " + plan_id, plain_card)

        color_card = format_plan_card(plan_id, plan, config_path=Path("cfg.json"), session="1ubi", theme=Theme(True))
        self.assertIn("\033[", color_card)
        self.assertEqual(strip_ansi(color_card), plain_card)

        help_txt = format_help(theme=Theme(False))
        self.assertIn("/status", help_txt)
        self.assertIn("/compact", help_txt)
        self.assertNotIn("\033", help_txt)

        status_txt = format_status(
            session_id="1ubi",
            message_count=4,
            turn_count=2,
            scheduler_mode="slurm",
            site_profile="palmetto",
            thinking_on=True,
            active_objective="Continue 1UBI",
            active_hints=["gromacs"],
            project_brief_md="- **System / Target:** 1UBI",
            theme=Theme(False),
        )
        self.assertIn("Palmetto Slurm", status_txt)
        self.assertIn("Thinking: ON", status_txt)
        self.assertNotIn("\033", status_txt)

    def test_sanitize_terminal_latex_preserves_shell_vars_and_cleans_math(self):
        from compbio_agent.ui import sanitize_terminal_latex

        self.assertEqual(sanitize_terminal_latex("Resolution: $< 2.5\\text{ \\AA}$"), "Resolution: < 2.5 Å")
        self.assertEqual(sanitize_terminal_latex("1. [ ] Map UniProt $\\rightarrow$ PDB"), "1. ☐ Map UniProt → PDB")
        self.assertEqual(sanitize_terminal_latex("Box $\\sim 20\\text{--}25\\text{ \\AA}$"), "Box ~ 20–25 Å")
        self.assertEqual(sanitize_terminal_latex("Uses $SLURM_ARRAY_TASK_ID and $100"), "Uses $SLURM_ARRAY_TASK_ID and $100")

    def test_repl_approve_requires_explicit_yes_and_submits_on_yes(self):
        import tempfile
        from compbio_agent.cli import handle_repl_command, runtime

        raw_skills = os.environ.get("COMPBIO_TEST_SKILLS", "").strip()
        if not raw_skills:
            self.skipTest("COMPBIO_TEST_SKILLS not set")
        resolved_skills = Path(raw_skills).expanduser().resolve()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = {
                "skills_root": str(resolved_skills),
                "run_root": str(root / "runs"),
                "model": {"kind": "none"},
                "site": {"profile": "none", "scheduler": "mock"},
            }
            rt = runtime(cfg, "approve-test", root)
            prepared = rt.scheduler.prepare("cpu_smoke", "demo-job")
            pid = prepared["plan_id"]

            # Cancelling on "no" leaves plan unsubmitted.
            _, out_no = handle_repl_command(rt, f"/approve {pid[:12]}", {}, theme=Theme(False), confirm_fn=lambda _: "no")
            self.assertIn("cancelled", out_no.lower())

            # Confirming with "yes" submits via host scheduler.approve().
            _, out_yes = handle_repl_command(rt, f"/approve {pid[:12]}", {}, theme=Theme(False), confirm_fn=lambda _: "yes")
            self.assertIn("Approved and submitted", out_yes)
            self.assertIn(pid, out_yes)


if __name__ == "__main__":
    unittest.main()
