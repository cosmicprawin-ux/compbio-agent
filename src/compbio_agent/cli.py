"""CompBio Agent command-line interface."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import os
import re
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread

from langsmith import tracing_context

from .backends import DemoModel, LocalModel
from .catalog import SkillCatalog
from .graph import build_graph
from .policy import Policy, PolicyError
from .public_docs import PublicDocs
from .scheduler import MockScheduler, SlurmExecutor
from .state import StateStore
from .tools import make_tools


SCIENTIFIC_CATALOG_SHA256 = "af6154aeedc6559612baf3e89a82ee957cb36ad6f937c728d6b4bcf5e280956e"
PACKAGED_AGENT_CATALOG_SHA256 = "62eaa55d85f45d5b2784bf8e8094c3b73b29e3f650e026aafd90cd19a8b74690"


@dataclass
class Runtime:
    catalog: SkillCatalog
    store: StateStore
    model: LocalModel | DemoModel | None
    tools: dict
    policy: Policy
    scheduler: SlurmExecutor | None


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


def runtime(config, session: str, base: Path, *, approval: str | None = None,
            use_agent_skills: bool = True) -> Runtime:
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
    roots = tuple(resolve_path(path, base) for path in config.get("readable_roots", []))
    actions = {"inspect", "status"}
    public_docs = config.get("public_docs", {})
    docs = None
    if public_docs.get("enabled") is True:
        docs = PublicDocs(public_docs.get("urls", []))
        actions.add("network")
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
    policy = Policy(work, roots, frozenset(actions), authorized_plan_ids=frozenset({approval} if approval else ()))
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
        model = LocalModel(model_cfg["base_url"], model_cfg.get("name", "gemma-4-31b-it"),
                           model_cfg.get("max_tokens", 1536), model_cfg.get("timeout_seconds", 120))
    else:
        raise ValueError("model.kind must be none or local")
    return Runtime(catalog, sessions, model, make_tools(policy, catalog, scheduler, docs), policy, scheduler)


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

        tools["prepare_job"] = prepare_job
    with locked_turn(current), tracing_context(enabled=False):
        readback = approval_readback(current, message)
        if readback is not None:
            return readback
        return build_graph(current.catalog, current.store, current.model, tools, controller).invoke({"message": message})


_QUEUE_COMMAND = re.compile(r"^\s*(?:please\s+|(?:can|could|would) you\s+|go ahead and\s+)?(?:queue|submit|launch)\b", re.I)


def approval_readback(current: Runtime, message: str) -> dict | None:
    """Report approval requirements from sealed host state on a direct queue request."""
    if not any(_QUEUE_COMMAND.match(clause) for clause in re.split(r"(?<=[.!?])\s+|\n", message)):
        return None
    pending = []
    if current.scheduler is not None:
        plans = current.policy.output("plans/.plan-index").parent
        receipts = current.policy.output("submissions/.receipt-index").parent
        for plan_file in sorted(plans.glob("*.json"))[-20:]:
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


def _chat(current: Runtime, message: str | None, json_mode: bool, controller: dict | None) -> int:
    if message:
        result = run_turn(current, message, controller)
        display(result if json_mode else result["response"])
        return int(not result["response_complete"])
    if json_mode or not sys.stdin.isatty():
        raise ValueError("Provide --message for non-interactive chat or structured output")
    print(f"CompBio · Session {current.store.session_id}\nType :quit to exit.\n")
    while True:
        try:
            question = input(_color("You > ", 36)).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if question == ":quit":
            return 0
        if question:
            with waiting():
                reply = run_turn(current, question, controller)
            print(f"\n{_color('CompBio', 32)}\n{reply['response']}\n")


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
    for action in ("chat", "prepare-smoke", "prepare-job", "inspect-plan", "job-logs", "approve", "status", "verify-artifact"):
        item = commands.add_parser(action)
        item.add_argument("--config", required=True, type=Path)
        item.add_argument("--session", default="default")
        if action == "chat":
            item.add_argument("--message")
            item.add_argument("--json", action="store_true")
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
        approval = None
        if args.command == "approve":
            if args.plan_id != args.authorize_plan:
                raise PolicyError("Authorization must match the exact prepared plan ID")
            approval = args.plan_id
        config_path = args.config.resolve(strict=True)
        config = json.loads(config_path.read_text(encoding="utf-8"))
        current = runtime(config, args.session, config_path.parent, approval=approval)
        if args.command == "chat":
            return _chat(current, args.message, args.json, config.get("controller"))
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
