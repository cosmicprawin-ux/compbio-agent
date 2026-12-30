"""CompBio Agent command-line interface."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
import fcntl
import inspect
import json
import os
import re
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread

try:
    from langsmith import tracing_context as _tracing_context
except ImportError:
    def _tracing_context(*, enabled: bool = False):
        return nullcontext()

from . import __version__
from .backends import DemoModel, LocalModel
from .catalog import SkillCatalog
from .graph import build_graph
from .onboarding import (
    discover_environments,
    format_doctor_report,
    format_env_brief_line,
    format_env_repl,
    load_environments_file,
    run_doctor,
    run_init,
)
from .policy import Policy, PolicyError
from .public_docs import PublicDocs
from .scheduler import MockScheduler, SlurmExecutor
from .state import StateStore, compact_history, format_project_brief_markdown
from . import tools as _tools_mod
from .workspace_rag import WorkspaceDocIndex, parse_embeddings_config
from .ui import (
    StreamingMarkdownWriter,
    Theme,
    format_help,
    format_plan_card,
    format_progress_event,
    format_startup_banner,
    format_status,
    render_markdown,
    supports_color,
)


SCIENTIFIC_CATALOG_SHA256 = "d6b0d3c1651353cfcdab4f97e3da127320e26e3b2b76de9de45252348ce57d01"
PACKAGED_AGENT_CATALOG_SHA256 = "35994c63d2193949e0e5b6740a2b4ce5803d7e20a8ef9d11210467469ab00ad3"


@dataclass
class Runtime:
    catalog: SkillCatalog
    store: StateStore
    model: LocalModel | DemoModel | None
    tools: dict
    policy: Policy
    scheduler: SlurmExecutor | None
    site_profile: str = "none"
    scheduler_mode: str = "mock"
    bio_api_enabled: bool = False
    enable_real_submission: bool = False
    config_path: Path | None = None
    env_inventory: dict | None = None
    environments_file: Path | None = None
    doc_index: WorkspaceDocIndex | None = None


def resolve_path(value, base: Path) -> Path:
    return (base / Path(value).expanduser()).resolve()


def _agent_skill_locations() -> tuple[Path, ...]:
    module = Path(__file__).resolve()
    package_data = module.parents[1] / "compbio_agent_skills"
    checkout = module.parents[2]
    if (module.parent.name == "compbio_agent" and module.parents[1].name == "src"
            and (checkout / "pyproject.toml").is_file()):
        return package_data, checkout / "skills"
    return (package_data,)


def packaged_agent_skills_root() -> Path:
    """Find the single data directory in a source checkout or installed wheel."""
    for root in _agent_skill_locations():
        if (root / "catalog.json").is_file():
            return root
    raise ValueError("Bundled Agent skill catalog is missing; reinstall CompBio Agent")


def checked_catalog(root: Path, expected: str | None = None, include_site: bool = False, *,
                    agent_root: Path | None = None, agent_expected: str | None = None,
                    use_agent_skills: bool = True) -> SkillCatalog:
    if use_agent_skills:
        if expected is None:
            expected = SCIENTIFIC_CATALOG_SHA256
        if agent_root is None:
            if agent_expected is not None:
                raise ValueError("An Agent catalog SHA-256 requires a custom Agent skill root")
            agent_root = packaged_agent_skills_root()
            agent_expected = PACKAGED_AGENT_CATALOG_SHA256
        elif not agent_expected:
            raise ValueError("A custom Agent skill root requires its catalog SHA-256")
        elif agent_expected != PACKAGED_AGENT_CATALOG_SHA256:
            requested_root = agent_root.expanduser().resolve()
            if any(requested_root == bundled.resolve() for bundled in _agent_skill_locations()):
                raise ValueError("The bundled Agent catalog requires its compiled SHA-256")
    return SkillCatalog(root, include_palmetto=include_site, expected=expected,
                        agent_root=agent_root, agent_expected=agent_expected)


def _construct_tools(policy, catalog, scheduler, docs, *, recipes_dir: Path | None = None,
                     bio_api_enabled: bool = False, allow_job_prep: bool = True,
                     env_inventory: dict | None = None, doc_index=None) -> dict:
    """Safely wire tools via build_tools/make_tools regardless of optional parameter support."""
    factory = getattr(_tools_mod, "build_tools", None) or _tools_mod.make_tools
    kwargs = {}
    try:
        params = inspect.signature(factory).parameters
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    except (TypeError, ValueError):
        params, has_varkw = {}, False
    if recipes_dir is not None and ("recipes_dir" in params or has_varkw):
        kwargs["recipes_dir"] = recipes_dir
    if "bio_api_enabled" in params or has_varkw:
        kwargs["bio_api_enabled"] = bio_api_enabled
    if "allow_job_prep" in params or has_varkw:
        kwargs["allow_job_prep"] = allow_job_prep
    if env_inventory is not None and ("env_inventory" in params or has_varkw):
        kwargs["env_inventory"] = env_inventory
    if doc_index is not None and ("doc_index" in params or has_varkw):
        kwargs["doc_index"] = doc_index
    return factory(policy, catalog, scheduler, docs, **kwargs)


def runtime(config, session: str, base: Path, *, approval: str | None = None,
            use_agent_skills: bool = True, config_path: Path | None = None) -> Runtime:
    site = config.get("site", {})
    profile = site.get("profile", "none")
    if profile not in {"none", "slurm", "palmetto"}:
        raise ValueError("site.profile must be none, slurm, or palmetto")
    library = resolve_path(config["skills_root"], base)
    custom_agent = config.get("agent_skills_root")
    agent_root = resolve_path(custom_agent, base) if custom_agent is not None else None
    catalog = checked_catalog(library, config.get("skills_catalog_sha256"), profile == "palmetto",
                              agent_root=agent_root, agent_expected=config.get("agent_skills_catalog_sha256"),
                              use_agent_skills=use_agent_skills)
    root = resolve_path(config["run_root"], base)
    sessions = StateStore(root / "sessions", session)
    work = root / "workspaces" / sessions.session_id
    roots = list(resolve_path(path, base) for path in config.get("readable_roots", []))
    workspace_dir_cfg = config.get("workspace_dir")
    workspace_dir = resolve_path(workspace_dir_cfg, base) if isinstance(workspace_dir_cfg, str) and workspace_dir_cfg.strip() else None
    if workspace_dir is not None:
        workspace_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if workspace_dir not in roots:
            roots.insert(0, workspace_dir)
    roots = tuple(roots)
    actions = {"inspect", "status"}
    if config.get("allow_workspace_write", True) is not False:
        actions.add("write_workspace")
    public_docs = config.get("public_docs", {})
    docs = None
    if public_docs.get("enabled") is True:
        docs = PublicDocs(public_docs.get("urls", []))
        actions.add("network")
    bio_api_cfg = config.get("bio_api", {})
    bio_api_enabled = bool(
        (isinstance(bio_api_cfg, dict) and bio_api_cfg.get("enabled") is True)
        or config.get("bio_api_enabled") is True
    )
    if bio_api_enabled:
        actions.add("network")
    recipes_cfg = config.get("recipes_dir")
    recipes_dir = resolve_path(recipes_cfg, base) if isinstance(recipes_cfg, str) and recipes_cfg.strip() else None
    env_file_cfg = config.get("environments_file")
    environments_file: Path | None = None
    env_inventory: dict | None = None
    if env_file_cfg is not None:
        if not isinstance(env_file_cfg, str) or not env_file_cfg.strip():
            raise ValueError("environments_file must be a non-empty file path string")
        raw_env_path = base / Path(env_file_cfg).expanduser()
        env_inventory = load_environments_file(raw_env_path)
        environments_file = raw_env_path.resolve()
    scheduler_mode = site.get("scheduler", "mock")
    if scheduler_mode not in {"mock", "slurm", "disabled"}:
        raise ValueError("site.scheduler must be mock, slurm, or disabled")
    if scheduler_mode == "slurm" and profile == "none":
        raise ValueError("Native Slurm requires the slurm or palmetto site profile")
    if scheduler_mode != "disabled":
        actions.add("prepare")
    if approval:
        if scheduler_mode == "disabled" or (scheduler_mode == "slurm" and site.get("enable_real_submission") is not True):
            raise PolicyError("This configuration does not permit native Slurm submission")
        actions.add("submit")
    policy = Policy(
        work,
        roots,
        frozenset(actions),
        authorized_plan_ids=frozenset({approval} if approval else ()),
        workspace_dir=workspace_dir,
    )
    scheduler = None
    if scheduler_mode == "mock":
        scheduler = SlurmExecutor(policy, "example", "mock", runner=MockScheduler())
    if scheduler_mode == "slurm":
        scheduler = SlurmExecutor(policy, site.get("account"), site.get("partition"), site.get("python"))
    model_cfg = config.get("model", {})
    kind = model_cfg.get("kind", "none")
    if kind == "none":
        model = None
    elif kind == "local":
        model = LocalModel(
            model_cfg["base_url"],
            model_cfg.get("name", "gemma-4-31b-it"),
            model_cfg.get("max_tokens", 1536),
            model_cfg.get("timeout_seconds", 120),
            temperature=model_cfg.get("temperature", 0.0),
            top_p=model_cfg.get("top_p"),
            enable_thinking=bool(model_cfg.get("enable_thinking", False)),
            send_chat_template_kwargs=model_cfg.get("send_chat_template_kwargs", True),
        )
    else:
        raise ValueError("model.kind must be none or local")
    embeddings_cfg = parse_embeddings_config(config.get("embeddings"))
    doc_index = WorkspaceDocIndex(policy, embeddings_cfg, index_root=root) if embeddings_cfg.enabled else None
    built_tools = _construct_tools(
        policy,
        catalog,
        scheduler,
        docs,
        recipes_dir=recipes_dir,
        bio_api_enabled=bio_api_enabled,
        allow_job_prep=(scheduler_mode == "slurm"),
        env_inventory=env_inventory,
        doc_index=doc_index,
    )
    return Runtime(
        catalog,
        sessions,
        model,
        built_tools,
        policy,
        scheduler,
        site_profile=profile,
        scheduler_mode=scheduler_mode,
        bio_api_enabled=bio_api_enabled,
        enable_real_submission=bool(site.get("enable_real_submission") is True),
        config_path=config_path,
        env_inventory=env_inventory,
        environments_file=environments_file,
        doc_index=doc_index,
    )


def build_workspace_brief(current: Runtime) -> dict:
    """Build a compact (~150-token) read-only workspace snapshot for Turn-1 grounding."""
    readable_files: list[str] = []
    for root in current.policy.readable_roots:
        if not root.is_dir():
            continue
        try:
            children = sorted(root.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for child in children:
            if child.is_symlink():
                continue
            try:
                if not child.resolve().is_relative_to(root):
                    continue
            except OSError:
                continue
            label = child.name + ("/" if child.is_dir() else "")
            if label not in readable_files:
                readable_files.append(label)
            if len(readable_files) >= 15:
                break
        if len(readable_files) >= 15:
            break
    pending_plans = 0
    plans_dir = current.policy.run_root / "plans"
    receipts_dir = current.policy.run_root / "submissions"
    if current.scheduler is not None and plans_dir.is_dir():
        for plan_file in plans_dir.glob("*.json"):
            if plan_file.is_symlink() or not plan_file.is_file():
                continue
            if (receipts_dir / plan_file.name).exists():
                continue
            pending_plans += 1
    ws_created = [row["relative_path"] for row in current.policy.list_workspace_files(limit=10)]
    recipe_ids: list[str] = []
    if "list_recipes" in current.tools:
        try:
            r_out = current.tools["list_recipes"]()
            recipe_ids = [str(r.get("id")) for r in (r_out.get("recipes") or []) if isinstance(r, dict) and r.get("id")]
        except Exception:
            recipe_ids = []
    brief = {
        "scheduler": current.scheduler_mode,
        "profile": current.site_profile,
        "bio_api_enabled": current.bio_api_enabled,
        "workspace_write_enabled": "write_workspace" in current.policy.allowed_actions,
        "workspace_dir": str(current.policy.workspace_root),
        "readable_files": readable_files,
        "workspace_files": ws_created,
        "recipes": recipe_ids,
        "pending_plans": pending_plans,
    }
    if current.env_inventory is not None:
        brief["env_summary"] = format_env_brief_line(current.env_inventory)
    return brief


def format_plan_summary_card(
    plan_id: str,
    plan: dict | None,
    *,
    config_path: Path | None = None,
    session: str = "default",
    theme: Theme | None = None,
) -> str:
    """Render a clear, human-readable Plan Summary Card with copy-ready host approval command."""
    return format_plan_card(plan_id, plan, config_path=config_path, session=session, theme=theme)


@contextmanager
def locked_turn(current: Runtime):
    path = current.policy.output("turn.lock")
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def run_turn(current: Runtime, message: str, controller: dict | None = None) -> dict:
    tools = dict(current.tools)
    if "prepare_job" in tools:
        original = tools["prepare_job"]
        drafts = {}

        def prepare_job(job_name: str = "compbio-science", spec_path: str = "", spec_json: str = "") -> dict:
            """Stage a reviewed scientific job spec for separate exact-plan approval."""
            if not isinstance(job_name, str):
                raise ValueError("Job name must be text")
            key = (job_name, spec_path, spec_json)
            if key not in drafts:
                drafts[key] = original(job_name, spec_path, spec_json)
            return drafts[key]

        if hasattr(original, "_tool_meta"):
            prepare_job._tool_meta = original._tool_meta
        tools["prepare_job"] = prepare_job
    opts = dict(controller or {})
    if "workspace_brief" not in opts:
        opts["workspace_brief"] = build_workspace_brief(current)
    with locked_turn(current), _tracing_context(enabled=False):
        readback = approval_readback(current, message)
        if readback is not None:
            return readback
        return build_graph(current.catalog, current.store, current.model, tools, opts).invoke({"message": message})


_QUEUE_COMMAND = re.compile(
    r"^\s*(?:please\s+|(?:can|could|would) you\s+|go ahead and\s+)?"
    r"(?:queue|submit|launch)"
    r"(?:\s+(?:(?:the|this|that|my|our)\s+)?(?:prepared\s+|sealed\s+|pending\s+|slurm\s+|scientific\s+)?"
    r"(?:job|plan|batch|script|run|sbatch|it|that|this|them|[a-f0-9]{8,64}))?"
    r"\s*(?:now|please|to slurm|on slurm|on palmetto)?\s*[.!?]?\s*$",
    re.I,
)


def approval_readback(current: Runtime, message: str) -> dict | None:
    """Report approval requirements from sealed host state on a direct queue request."""
    if not any(_QUEUE_COMMAND.match(clause) for clause in re.split(r"(?<=[.!?])\s+|\n", message)):
        return None
    pending = []
    if current.scheduler is not None:
        plans = current.policy.output("plans/.plan-index").parent
        receipts = current.policy.output("submissions/.receipt-index").parent
        plan_files = []
        for plan_file in plans.glob("*.json"):
            if plan_file.is_symlink() or not plan_file.is_file():
                continue
            try:
                mtime = plan_file.stat().st_mtime
            except OSError:
                continue
            plan_files.append((mtime, plan_file))
        plan_files.sort(key=lambda row: (-row[0], row[1].stem))
        for _, plan_file in plan_files[:20]:
            if (receipts / plan_file.name).exists():
                continue
            try:
                current.scheduler._plan(plan_file.stem)
            except (OSError, ValueError, KeyError, AttributeError):
                continue
            pending.append(plan_file.stem)
    if pending:
        response = "These sealed plans await operator approval:\n" + "\n".join(f"- {plan_id}" for plan_id in pending)
        response += "\nReview one plan and use the separate `compbio-agent approve` command with its exact ID."
    else:
        response = "No sealed plan awaits approval in this session. Prepare a scientific job plan first."
    previous = current.store.load()
    task = dict(previous.get("task_state", {}))
    task.update(turn_count=int(task.get("turn_count", 0)) + 1, current_question=message,
                response_complete=True, finish_reason="host_approval_required",
                last_response_provenance="host_approval_readback", last_turn_model_calls=0)
    event = {"event": "host_approval_required", "pending_plan_ids": pending}
    messages = [*previous.get("messages", []), {"role": "user", "content": message},
                {"role": "assistant", "content": response}]
    current.store.save({**previous, "messages": messages, "task_state": task, "events": [event]})
    return {"response": response, "response_complete": True, "task_state": task,
            "selected_skills": [], "tool_calls_count": 0, "model_calls": 0, "events": [event]}


def _color(text: str, code: int) -> str:
    colored = sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"
    return f"\033[{code}m{text}\033[0m" if colored else text


def _dim(text: str) -> str:
    return _color(text, 2)


def _resolve_plan_prefix(current: Runtime, prefix: str) -> str:
    if re.fullmatch(r"[a-f0-9]{64}", prefix):
        return prefix
    if not re.fullmatch(r"[a-f0-9]{8,63}", prefix):
        raise ValueError("Provide a full 64-char plan ID or an 8+ hex character prefix.")
    plans_dir = current.policy.run_root / "plans"
    if not plans_dir.is_dir():
        raise ValueError("No prepared plans exist in this session.")
    matches = [p.stem for p in plans_dir.glob(f"{prefix}*.json") if p.is_file() and not p.is_symlink()]
    if not matches:
        raise ValueError(f"No plan matches prefix '{prefix}'.")
    if len(matches) > 1:
        raise ValueError(f"Ambiguous prefix '{prefix}' matches {len(matches)} plans; supply more characters.")
    return matches[0]


def handle_repl_command(
    current: Runtime,
    line: str,
    repl_state: dict,
    *,
    theme: Theme | None = None,
    confirm_fn=None,
) -> tuple[bool, str | None]:
    """Execute zero-LLM local REPL commands (`/cmd` or `:cmd`).

    Returns ``(should_exit, output_text)``; returns ``(False, None)`` if ``line``
    is not a recognized slash/colon command prefix (or unrecognized command prints help).
    """
    t = theme or Theme(enabled=False)
    stripped = line.strip()
    if not stripped or stripped[0] not in ("/", ":"):
        return False, None
    tokens = stripped[1:].split()
    if not tokens:
        return False, "Type /help for available commands."
    cmd = tokens[0].lower()
    args = tokens[1:]

    if cmd in ("quit", "exit", "q"):
        return True, None

    if cmd == "help":
        return False, format_help(theme=t)

    if cmd == "think":
        repl_state["enable_thinking"] = not bool(repl_state.get("enable_thinking", False))
        state_label = t.warn("ON") if repl_state["enable_thinking"] else t.muted("OFF")
        return False, f"Thinking mode: {state_label}"

    if cmd == "status":
        snap = current.store.load()
        task = snap.get("task_state", {}) if isinstance(snap.get("task_state"), dict) else {}
        msgs = snap.get("messages", []) if isinstance(snap.get("messages"), list) else []
        brief_md = format_project_brief_markdown(task.get("project_brief"))
        return False, format_status(
            session_id=current.store.session_id,
            message_count=len(msgs),
            turn_count=int(task.get("turn_count", 0)),
            scheduler_mode=current.scheduler_mode,
            site_profile=current.site_profile,
            thinking_on=bool(repl_state.get("enable_thinking")),
            active_objective=task.get("active_objective"),
            active_hints=task.get("active_hints") if isinstance(task.get("active_hints"), list) else None,
            project_brief_md=brief_md or None,
            theme=t,
        )

    if cmd in ("env", "envs"):
        return False, format_env_repl(current.env_inventory, " ".join(args))

    if cmd == "files":
        if "list_readable_files" not in current.tools:
            return False, "No readable_roots are configured for this session."
        pattern = args[0] if args else "*"
        try:
            res = current.tools["list_readable_files"](pattern=pattern, limit=30)
        except Exception as exc:
            return False, f"Could not list files: {exc}"
        files = res.get("files", [])
        if not files:
            return False, f"No files matched '{pattern}' under readable_roots or the session workspace."
        lines = [f"Workspace & readable files ({len(files)}" + (", truncated" if res.get("truncated") else "") + "):"]
        for row in files:
            lines.append(f"  {row['path']}  ({row['bytes']} B)")
        return False, "\n".join(lines)

    if cmd == "plans":
        if "list_plans" not in current.tools:
            return False, "Scheduler is disabled for this session."
        res = current.tools["list_plans"](limit=20)
        plans = res.get("plans", [])
        if not plans:
            return False, "No sealed plans exist in this session."
        lines = [f"Sealed plans ({len(plans)}, newest first):"]
        for p in plans:
            job_str = f" job={p['job_id']}" if p.get("job_id") else ""
            after_str = f" after={str(p['after_plan_id'])[:12]}" if p.get("after_plan_id") else ""
            lines.append(f"  {p['plan_id'][:12]}  {p.get('job_name', '?')}  [{p.get('submission_status')}]{job_str}{after_str}")
        return False, "\n".join(lines)

    if cmd == "inspect":
        if not args:
            return False, "Usage: /inspect <plan_id_or_prefix>"
        if current.scheduler is None:
            return False, "Scheduler is disabled for this session."
        try:
            plan_id = _resolve_plan_prefix(current, args[0])
            payload = current.scheduler._plan(plan_id)
        except Exception as exc:
            return False, f"Plan inspection failed: {exc}"
        return False, format_plan_summary_card(
            plan_id, payload, config_path=current.config_path, session=current.store.session_id, theme=t
        )

    if cmd == "approve":
        if not args:
            return False, "Usage: /approve <plan_id_or_prefix>  (run /plans to see sealed plan IDs)"
        if current.scheduler is None:
            return False, "Scheduler is disabled for this session."
        try:
            plan_id = _resolve_plan_prefix(current, args[0])
            payload = current.scheduler._plan(plan_id)
        except Exception as exc:
            return False, f"Could not load sealed plan: {exc}"
        card = format_plan_summary_card(
            plan_id, payload, config_path=current.config_path, session=current.store.session_id, theme=t
        )
        print(f"\n{card}\n")
        ask = confirm_fn if callable(confirm_fn) else input
        prompt_text = t.warn('Submit this exact sealed plan now? Type "yes" to confirm [y/N]: ')
        try:
            reply = str(ask(prompt_text)).strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False, t.muted("Submission cancelled — plan remains pending.")
        if reply not in ("y", "yes"):
            return False, t.muted("Submission cancelled — plan remains pending.")
        try:
            if current.scheduler_mode == "disabled" or (
                current.scheduler_mode == "slurm" and not current.enable_real_submission
            ):
                raise PolicyError("This configuration does not permit native Slurm submission")
            with locked_turn(current):
                approved_policy = Policy(
                    current.policy.run_root,
                    current.policy.readable_roots,
                    frozenset(set(current.policy.allowed_actions) | {"submit"}),
                    authorized_plan_ids=frozenset({plan_id}),
                    workspace_dir=current.policy.workspace_dir,
                )
                approved_scheduler = SlurmExecutor(
                    approved_policy,
                    current.scheduler.account,
                    current.scheduler.partition,
                    current.scheduler.python,
                    runner=current.scheduler.runner,
                )
                receipt = approved_scheduler.submit(plan_id)
        except Exception as exc:
            return False, t.error(f"Submission failed: {exc}")
        job_id = receipt.get("job_id") or receipt.get("slurm_job_id") or "?"
        status = receipt.get("status") or "submitted"
        return False, (
            f"{t.success('Approved and submitted')} ({status})\n"
            f"  {t.bold('Plan ID:')} {t.accent(plan_id)}\n"
            f"  {t.bold('Job ID:')}  {t.accent(str(job_id))}\n"
            f"  {t.muted(f'Track with: /job {job_id}')}"
        )

    if cmd == "job":
        if not args:
            return False, "Usage: /job <job_id>"
        if current.scheduler is None:
            return False, "Scheduler is disabled for this session."
        try:
            info = current.scheduler.status(args[0])
        except Exception as exc:
            return False, f"Status lookup failed: {exc}"
        sched = info.get("scheduler") or "slurm"
        lines = [t.bold(f"Job {args[0]} status ({sched}):")]
        obs = info.get("scheduler_observations")
        parsed_any = False
        if isinstance(obs, list):
            for row in obs:
                if not isinstance(row, dict):
                    continue
                argv = row.get("argv") or []
                stdout = str(row.get("stdout") or "").strip()
                if not argv or not stdout:
                    continue
                first_line = stdout.splitlines()[0].strip()
                cols = [c.strip() for c in first_line.split("|")]
                if argv[0] == "squeue" and len(cols) >= 4:
                    lines.append(f"  {t.bold('Queue state:')} {cols[2]} ({cols[3]})")
                    parsed_any = True
                elif argv[0] == "sacct" and len(cols) >= 5:
                    state_str = cols[2]
                    exit_str = cols[3]
                    elapsed_str = cols[4]
                    tres_str = cols[5] if len(cols) > 5 and cols[5] else ""
                    lines.append(f"  {t.bold('State:')}       {state_str} (exit {exit_str})  ·  {t.bold('Elapsed:')} {elapsed_str}")
                    if tres_str:
                        lines.append(f"  {t.bold('Resources:')}   {tres_str}")
                    parsed_any = True
        if not parsed_any:
            for key, val in info.items():
                if key == "scheduler_observations":
                    continue
                if val not in (None, "", [], {}):
                    lines.append(f"  {t.bold(str(key) + ':')} {val}")
        else:
            lines.append(f"  {t.muted('Scheduler/accounting only; verify logs or outputs for scientific validity.')}")
        return False, "\n".join(lines)

    if cmd == "skills":
        snap = current.store.load()
        selected = snap.get("selected_skills", []) if isinstance(snap.get("selected_skills"), list) else []
        task = snap.get("task_state", {}) if isinstance(snap.get("task_state"), dict) else {}
        mem = task.get("session_memory", {}) if isinstance(task.get("session_memory"), dict) else {}
        lines = [
            "Last selected skills: " + (", ".join(str(s.get("id")) for s in selected) or "(none)"),
            "Skills read in session: " + (", ".join(str(s) for s in mem.get("read_skills", [])) or "(none)"),
        ]
        return False, "\n".join(lines)

    if cmd == "history":
        count = 6
        if args and args[0].isdigit():
            count = max(1, min(32, int(args[0])))
        snap = current.store.load()
        msgs = snap.get("messages", []) if isinstance(snap.get("messages"), list) else []
        if not msgs:
            return False, "No saved messages in this session."
        lines = [f"Recent conversation ({min(count, len(msgs))} of {len(msgs)} messages):"]
        for msg in msgs[-count:]:
            role = "You" if msg.get("role") == "user" else "CompBio"
            snippet = " ".join(str(msg.get("content", "")).split())[:140]
            lines.append(f"  {role}: {snippet}")
        return False, "\n".join(lines)

    if cmd == "compact":
        with locked_turn(current):
            snap = current.store.load()
            before = len(snap.get("messages", [])) if isinstance(snap.get("messages"), list) else 0
            if before <= 6:
                return False, f"Session has only {before} messages; nothing to compact."
            compacted = compact_history(snap, keep_recent=6)
            current.store.save(compacted)
            after = len(compacted.get("messages", []))
            brief_md = format_project_brief_markdown(compacted.get("task_state", {}).get("project_brief"))
        return False, f"Compacted {before - after} older messages into Project Brief ({after} kept).\n" + (brief_md or "")

    if cmd == "reset":
        with locked_turn(current):
            snap = current.store.load()
            task = dict(snap.get("task_state", {})) if isinstance(snap.get("task_state"), dict) else {}
            task.pop("active_objective", None)
            task.pop("active_hints", None)
            task.pop("project_brief", None)
            snap["task_state"] = task
            current.store.save(snap)
        return False, "Cleared active objective, domain hints, and Project Brief (saved history and sealed plans preserved)."

    return False, f"Unknown command '/{cmd}'. Type /help for available commands."


@contextmanager
def waiting():
    if not sys.stdout.isatty():
        yield
        return
    finished = Event()

    def show_elapsed():
        seconds = 0
        while not finished.wait(12):
            seconds += 12
            print(f"\r⏳  Working · {seconds}s elapsed", end="", flush=True)

    thread = Thread(target=show_elapsed, daemon=True)
    thread.start()
    try:
        yield
    finally:
        finished.set()
        thread.join()
        if sys.stdout.isatty():
            print("\r\033[K", end="", flush=True)


def _setup_readline() -> None:
    try:
        import readline  # noqa: F401
    except ImportError:
        pass


def _chat(
    current: Runtime,
    message: str | None,
    json_mode: bool,
    controller: dict | None,
    *,
    no_color: bool = False,
) -> int:
    if message:
        result = run_turn(current, message, controller)
        display(result if json_mode else result["response"])
        return int(not result["response_complete"])
    if json_mode or not sys.stdin.isatty():
        raise ValueError("Provide --message for non-interactive chat or structured output")
    _setup_readline()
    theme = Theme(enabled=supports_color(sys.stdout, no_color=no_color))
    repl_state = {"enable_thinking": bool(getattr(current.model, "enable_thinking", False))}

    snap = current.store.load()
    task = snap.get("task_state", {}) if isinstance(snap.get("task_state"), dict) else {}
    ws = build_workspace_brief(current)
    model_name = getattr(current.model, "model", None) or ("demo" if isinstance(current.model, DemoModel) else "none")
    banner = format_startup_banner(
        version=__version__,
        session_id=current.store.session_id,
        model_name=str(model_name),
        scheduler_mode=current.scheduler_mode,
        site_profile=current.site_profile,
        skill_count=len(getattr(current.catalog, "entries", {})),
        active_objective=task.get("active_objective"),
        readable_roots=current.policy.readable_roots,
        pending_plans=int(ws.get("pending_plans", 0)),
        theme=theme,
    )
    print(f"\n{banner}\n")

    prompt_str = theme.user_prompt("You › ", readline_safe=True)
    while True:
        try:
            question = input(prompt_str).strip()
        except EOFError:
            print(f"\n{theme.muted('Session saved. Goodbye.')}")
            return 0
        except KeyboardInterrupt:
            print(f"\n{theme.muted('(Input cleared — type /quit to exit)')}\n")
            continue
        if not question:
            continue
        should_exit, cmd_output = handle_repl_command(current, question, repl_state, theme=theme)
        if should_exit:
            print(f"\n{theme.muted('Session saved. Goodbye.')}")
            return 0
        if cmd_output is not None:
            print(f"\n{cmd_output}\n")
            continue

        writer = StreamingMarkdownWriter(sys.stdout, theme)
        header_printed = [False]
        response_started = [False]
        prepared_cards: list[str] = []

        def ensure_header() -> None:
            if not header_printed[0]:
                print(f"\n{theme.assistant_header('CompBio')}", flush=True)
                header_printed[0] = True

        def on_event(ev: dict) -> None:
            kind = ev.get("event")
            if kind == "plan_prepared" and ev.get("plan_id"):
                prepared_cards.append(format_plan_summary_card(
                    ev["plan_id"],
                    ev.get("plan"),
                    config_path=current.config_path,
                    session=current.store.session_id,
                    theme=theme,
                ))
                return
            line = format_progress_event(ev, theme=theme)
            if line:
                ensure_header()
                print(line, flush=True)

        def on_token(piece: str) -> None:
            ensure_header()
            if not response_started[0]:
                print(flush=True)
                response_started[0] = True
            writer.write(piece)

        turn_opts = dict(controller or {})
        turn_opts["stream"] = current.model is not None
        turn_opts["on_token"] = on_token
        turn_opts["on_event"] = on_event
        turn_opts["enable_thinking"] = repl_state["enable_thinking"]
        try:
            reply = run_turn(current, question, turn_opts)
        except KeyboardInterrupt:
            writer.finish()
            print(f"\n{theme.warn('Turn cancelled.')}\n")
            continue

        if writer.wrote_any:
            writer.finish()
            print()
        else:
            rendered = render_markdown(reply["response"], theme=theme)
            ensure_header()
            print(f"\n{rendered}\n")
        for card in prepared_cards:
            print(card + "\n")


def demo(root: Path) -> dict:
    fixture = Path(__file__).with_name("demo_skills")
    config = {"skills_root": str(fixture), "run_root": str(root)}
    first = runtime(config, "demo", root, use_agent_skills=False)
    first.model = DemoModel()
    first_reply = run_turn(first, "What should I check before comparing RMSD traces?")
    reopened = runtime(config, "demo", root, use_agent_skills=False)
    reopened.model = DemoModel()
    followup = run_turn(reopened, "Continue with that RMSD task. What should I record?")
    plan = reopened.scheduler.prepare(job_name="demo-smoke")
    plan_id = plan["plan_id"]
    approved = runtime(config, "demo", root, approval=plan_id, use_agent_skills=False).scheduler
    receipt = approved.submit(plan_id)
    repeated = approved.submit(plan_id)
    verification = approved.validate_smoke(plan_id)
    return {
        "model": "scripted demo", "scheduler": "mock",
        "skills": [item["id"] for item in first_reply["selected_skills"]],
        "first_answer": first_reply["response"],
        "followup_answer": followup["response"], "turns": followup["task_state"]["turn_count"],
        "native_tool_readback": first_reply["response_complete"] and first_reply["tool_calls_count"] == 1,
        "operator_approval": receipt["status"], "repeat_approval": repeated["status"],
        "artifact_validation": verification["status"], "scientific_status": "unestablished",
    }


def display(value):
    print(value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False))


def parser() -> argparse.ArgumentParser:
    program = argparse.ArgumentParser(description="CompBio Agent for computational biophysics and bioinformatics.")
    commands = program.add_subparsers(dest="command", required=True)
    sample = commands.add_parser("demo", help="Run an offline synthetic session")
    sample.add_argument("--run-dir", type=Path)
    skills = commands.add_parser("verify-skills", help="Check both catalogs and their entrypoint integrity")
    skills.add_argument("--skills-root", required=True, type=Path)
    skills.add_argument("--sha256", help="Expected SHA-256 of an alternate scientific release")
    skills.add_argument("--agent-skills-root", type=Path, help="Optional alternative to packaged Agent skills")
    skills.add_argument("--agent-sha256", help="Expected SHA-256, required with --agent-skills-root")

    init_cmd = commands.add_parser("init", help="Generate a validated compbio.local.json for local or Slurm mode")
    init_cmd.add_argument("--mode", choices=("local", "slurm", "palmetto"), default="local")
    init_cmd.add_argument("--skills-root", type=Path, help="Path to the companion CompBio Skills checkout")
    init_cmd.add_argument("--output", type=Path, default=Path("compbio.local.json"))
    init_cmd.add_argument("--run-root", type=Path, default=Path("./run"))
    init_cmd.add_argument("--model-kind", choices=("local", "none"), default="local")
    init_cmd.add_argument("--model-url", default="http://127.0.0.1:8080/v1")
    init_cmd.add_argument("--model-name", default="gemma-4-31b-it")
    init_cmd.add_argument("--no-chat-template-kwargs", action="store_true",
                          help="Omit chat_template_kwargs for Ollama, LM Studio, MLX-LM, or vLLM compatibility")
    init_cmd.add_argument("--account", default="REPLACE_WITH_ACCOUNT")
    init_cmd.add_argument("--partition", default="REPLACE_WITH_PARTITION")
    init_cmd.add_argument("--environments-file", type=Path, help="Optional validated environments.json path")
    init_cmd.add_argument("--force", action="store_true", help="Overwrite an existing config file")
    init_cmd.add_argument("--json", action="store_true")

    doctor_cmd = commands.add_parser("doctor", help="Check Python, catalog pins, local model server, proxy, hardware, Slurm, and environments_file")
    doctor_cmd.add_argument("--config", type=Path, help="Optional config JSON file to diagnose")
    doctor_cmd.add_argument("--skills-root", type=Path, help="Optional CompBio Skills root if --config is omitted")
    doctor_cmd.add_argument("--skip-model", action="store_true", help="Skip live HTTP check of the local model server")
    doctor_cmd.add_argument("--json", action="store_true")

    disc_cmd = commands.add_parser("discover-envs", help="Perform a read-only L0/L1 scan of local/HPC tools and write environments.json")
    disc_cmd.add_argument("--output", type=Path, default=Path("environments.json"))
    disc_cmd.add_argument("--env-roots", nargs="+", type=Path, help="Optional extra directories containing Conda/Mamba or venv environments")
    disc_cmd.add_argument("--json", action="store_true")

    idx_cmd = commands.add_parser("index-docs", help="Build or refresh the opt-in local SQLite hybrid RAG index over readable workspace documents")
    idx_cmd.add_argument("--config", required=True, type=Path)
    idx_cmd.add_argument("--session", default="default")
    idx_cmd.add_argument("--force", action="store_true", help="Re-embed all readable files from scratch")
    idx_cmd.add_argument("--json", action="store_true")
    for action in ("chat", "prepare-smoke", "prepare-job", "inspect-plan", "job-logs", "approve", "status", "verify-artifact"):
        item = commands.add_parser(action)
        item.add_argument("--config", required=True, type=Path)
        item.add_argument("--session", default="default")
        if action == "chat":
            item.add_argument("--message")
            item.add_argument("--json", action="store_true")
            item.add_argument("--no-color", action="store_true", help="Disable ANSI terminal colors")
            item.add_argument("-w", "--workdir", type=Path, help="Optional project directory for workspace folder/file creation (defaults to isolated session workspace)")
        if action == "prepare-job":
            item.add_argument("--spec", required=True, type=Path, help="Reviewed scientific-script specification; sources must be under readable_roots")
        if action == "prepare-smoke":
            item.add_argument("--job-name", default="compbio-smoke")
        if action in {"approve", "verify-artifact", "inspect-plan", "job-logs"}:
            item.add_argument("--plan-id", required=True)
        if action == "approve":
            item.add_argument("--authorize-plan", required=True)
        if action == "status":
            item.add_argument("--job-id", required=True)
    return program


def main(argv=None) -> int:
    program = parser()
    args = program.parse_args(argv)
    try:
        if args.command == "demo":
            if args.run_dir:
                parent = args.run_dir.resolve()
                parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                display(demo(Path(tempfile.mkdtemp(prefix="compbio-demo-", dir=parent))))
            else:
                with tempfile.TemporaryDirectory(prefix="compbio-demo-") as folder:
                    display(demo(Path(folder)))
            return 0
        if args.command == "verify-skills":
            result = checked_catalog(args.skills_root, args.sha256, agent_root=args.agent_skills_root,
                                     agent_expected=args.agent_sha256).verify()
            display(result)
            return int(not result["ok"])
        if args.command == "init":
            result = run_init(
                mode=args.mode,
                skills_root=args.skills_root,
                output=args.output,
                run_root=args.run_root,
                model_kind=args.model_kind,
                model_url=args.model_url,
                model_name=args.model_name,
                send_chat_template_kwargs=not args.no_chat_template_kwargs,
                account=args.account,
                partition=args.partition,
                environments_file=args.environments_file,
                force=args.force,
                checked_catalog_fn=checked_catalog,
                scientific_sha=SCIENTIFIC_CATALOG_SHA256,
            )
            if args.json:
                display(result)
            else:
                print(
                    f"Initialized {result['mode']} config at {result['config_path']}\n"
                    f"  Skills verified: {result['scientific_skills']} scientific + {result['operational_skills']} operational\n"
                    f"  Next steps:\n"
                    f"    {result['next_steps'][0]}\n"
                    f"    {result['next_steps'][1]}"
                )
            return 0
        if args.command == "doctor":
            report = run_doctor(
                config_path=args.config,
                skills_root=args.skills_root,
                skip_model=args.skip_model,
                checked_catalog_fn=checked_catalog,
            )
            display(report if args.json else format_doctor_report(report))
            return int(not report["ok"])
        if args.command == "discover-envs":
            raw_out = args.output.expanduser()
            if raw_out.is_symlink():
                raise ValueError(f"Refusing to write environment inventory through a symlink: {raw_out}")
            inventory = discover_environments(env_roots=args.env_roots)
            out_path = raw_out.resolve()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(inventory, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            try:
                os.chmod(out_path, 0o600)
            except OSError:
                pass
            summary = {
                "status": "discovered",
                "output": str(out_path),
                "environments_count": len(inventory["environments"]),
                "gpu_status": inventory["gpu_status"],
                "caches_count": len(inventory["caches"]),
                "modules_count": len(inventory["modules"]),
            }
            if args.json:
                display(summary)
            else:
                print(
                    f"Wrote read-only environment inventory to {out_path}\n"
                    f"  Environments: {summary['environments_count']} | Caches: {summary['caches_count']} | "
                    f"Modules: {summary['modules_count']} | GPU status: {summary['gpu_status']}\n"
                    f'  Add "environments_file": "{out_path}" to your config JSON to enable /env and list_environments.'
                )
            return 0
        approval = None
        if args.command == "approve":
            if args.plan_id != args.authorize_plan:
                raise PolicyError("Authorization must match the exact prepared plan ID")
            approval = args.plan_id
        config_path = args.config.resolve(strict=True)
        config = json.loads(config_path.read_text(encoding="utf-8"))
        if getattr(args, "workdir", None) is not None:
            config["workspace_dir"] = str(args.workdir.expanduser().resolve())
        current = runtime(config, args.session, config_path.parent, approval=approval, config_path=config_path)
        if args.command == "chat":
            return _chat(current, args.message, args.json, config.get("controller"), no_color=args.no_color)
        if args.command == "index-docs":
            if current.doc_index is None:
                raise PolicyError("Workspace RAG is disabled; set embeddings.enabled=true in config first")
            result = current.doc_index.index_workspace(force=bool(args.force))
            if args.json:
                display(result)
            else:
                print(
                    f"Indexed local workspace documents ({result['model']}, dim={result['embedding_dim']})\n"
                    f"  Files indexed: {result['files_indexed']} | Unchanged: {result['files_skipped_unchanged']} | "
                    f"Removed: {result['files_removed']} | Total chunks: {result['chunks_total']}\n"
                    f"  SQLite index: {result['index_path']}"
                )
            return 0
        if current.scheduler is None:
            raise PolicyError("The configured scheduler is disabled")
        if args.command == "prepare-smoke":
            result = current.scheduler.prepare(job_name=args.job_name)
        elif args.command == "prepare-job":
            spec_path = args.spec.resolve(strict=True)
            if spec_path.stat().st_size > 262144:
                raise PolicyError("Scientific job specification exceeds 256 KiB")
            result = current.scheduler.prepare_scientific(json.loads(spec_path.read_text()))
        elif args.command == "inspect-plan":
            result = {"plan_id": args.plan_id, "plan": current.scheduler._plan(args.plan_id)}
        elif args.command == "job-logs":
            result = current.scheduler.logs(args.plan_id)
        elif args.command == "approve":
            result = current.scheduler.submit(args.plan_id)
            display(result)
            return int(result["status"] not in {"submitted", "reused-submission"})
        elif args.command == "status":
            result = current.scheduler.status(args.job_id)
        else:
            result = current.scheduler.verify(args.plan_id)
            display(result)
            return int(result["status"] != "passed")
        display(result)
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        program.exit(2, f"compbio-agent: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
