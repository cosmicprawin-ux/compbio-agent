"""Slurm submission with host-sealed scientific plans and durable receipts."""
from __future__ import annotations
import datetime, fcntl, getpass, hashlib, json, os, re, shlex, subprocess, sys, uuid
from pathlib import Path
from .policy import PolicyError

_JOB_ID_RE = re.compile(r"[1-9][0-9]*(?:_[0-9]+)?")
_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{1,80}")
_QOS_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")
_ARRAY_RE = re.compile(r"[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*(?::[1-9][0-9]*)?(?:%[1-9][0-9]*)?")
_SIGNAL_RE = re.compile(r"(?:B:)?(?:USR1|USR2|TERM|INT|HUP|XCPU)(?:@[1-9][0-9]{0,4})?")
_CONSTRAINT_RE = re.compile(r"[A-Za-z0-9_&|()\[\]-]{1,160}")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def validate_dependency_afterok(value) -> list[str]:
    """Validate one or more explicit numeric Slurm job IDs for afterok chaining."""
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, list):
        items = value
    else:
        raise PolicyError("dependency_afterok must be a job ID string or a list of job IDs")
    if not 1 <= len(items) <= 16:
        raise PolicyError("dependency_afterok must contain 1..16 Slurm job IDs")
    cleaned = []
    for item in items:
        if not isinstance(item, str) or not _JOB_ID_RE.fullmatch(item):
            raise PolicyError("dependency_afterok requires explicit numeric Slurm job IDs")
        if item not in cleaned:
            cleaned.append(item)
    return cleaned


def validate_array_spec(value) -> str:
    if not isinstance(value, str) or not value or len(value) > 64 or not _ARRAY_RE.fullmatch(value):
        raise PolicyError("Invalid Slurm array_spec")
    return value


def validate_qos(value) -> str:
    if not isinstance(value, str) or not _QOS_RE.fullmatch(value):
        raise PolicyError("Invalid Slurm qos")
    return value


def validate_signal(value) -> str:
    if not isinstance(value, str) or not _SIGNAL_RE.fullmatch(value):
        raise PolicyError("Invalid Slurm signal specification")
    return value


def sbatch_directives(*, job_name: str, account: str, partition: str, cpus: int, memory_gb: int,
                      minutes: int, nodes: int = 1, tasks: int = 1, constraint: str | None = None,
                      gpus: int = 0, gpu_type: str | None = None,
                      dependency_afterok: list[str] | None = None,
                      array_spec: str | None = None, qos: str | None = None,
                      signal: str | None = None, requeue: bool = False) -> list[str]:
    """Build strictly validated #SBATCH header lines."""
    if not isinstance(requeue, bool):
        raise PolicyError("requeue must be a boolean")
    lines = [
        "#!/bin/bash",
        f"#SBATCH --job-name={job_name}",
        f"#SBATCH --account={account}",
        f"#SBATCH --partition={partition}",
        f"#SBATCH --nodes={nodes}",
        f"#SBATCH --ntasks={tasks}",
        f"#SBATCH --cpus-per-task={cpus}",
        f"#SBATCH --mem={memory_gb}G",
        f"#SBATCH --time={minutes // 60:02d}:{minutes % 60:02d}:00",
    ]
    if qos is not None:
        lines.append(f"#SBATCH --qos={validate_qos(qos)}")
    if constraint is not None:
        if not isinstance(constraint, str) or not _CONSTRAINT_RE.fullmatch(constraint):
            raise PolicyError("Invalid Slurm node constraint")
        lines.append("#SBATCH --constraint=" + constraint)
    if gpus:
        gpu = f"{gpu_type}:" if gpu_type else ""
        lines.append(f"#SBATCH --gpus={gpu}{gpus}")
    if dependency_afterok:
        deps = validate_dependency_afterok(dependency_afterok)
        lines.append("#SBATCH --dependency=afterok:" + ":".join(deps))
    if array_spec is not None:
        lines.append("#SBATCH --array=" + validate_array_spec(array_spec))
    if signal is not None:
        lines.append("#SBATCH --signal=" + validate_signal(signal))
    if requeue:
        lines.append("#SBATCH --requeue")
    return lines


class SlurmExecutor:
    def __init__(self, policy, account=None, partition=None, python=None, runner=None):
        self.policy = policy
        self.account = account
        self.partition = partition
        self.python = str(python or sys.executable)
        self.runner = runner or subprocess.run
        self.mode = "mock" if isinstance(self.runner, MockScheduler) else "slurm"
        for value in [account, partition]:
            if value is not None and not _TOKEN_RE.fullmatch(value):
                raise PolicyError("Invalid site configuration token")

    def _run(self, args, timeout=15):
        return self.runner(args, capture_output=True, text=True, timeout=timeout, check=False,
                           env={k: v for k, v in os.environ.items() if not k.startswith("SBATCH_")})

    def status(self, job_id):
        self.policy.require("status")
        if not isinstance(job_id, str) or not _JOB_ID_RE.fullmatch(job_id):
            raise PolicyError("Expected explicit numeric Slurm job/task ID")
        observations = []
        for args in [
            ["squeue", "--jobs", job_id, "--noheader", "--format=%i|%u|%T|%R"],
            ["sacct", "--jobs", job_id, "--noheader", "--parsable2", "--format=JobIDRaw,User,State,ExitCode,Elapsed,AllocTRES"],
        ]:
            try:
                p = self._run(args)
                lines = []
                for row in p.stdout.splitlines():
                    fields = row.split("|")
                    if len(fields) > 1 and fields[1].strip() == getpass.getuser():
                        lines.append(row)
                observations.append({"argv": args, "exit_code": p.returncode,
                                     "stdout": "\n".join(lines)[:20000], "stderr": p.stderr[:4000]})
            except (OSError, subprocess.TimeoutExpired) as e:
                observations.append({"argv": args, "error": str(e)})
        return {"status": "observed", "job_id": job_id, "scheduler_observations": observations,
                "scheduler": self.mode, "scientific_status": "unestablished",
                "scope": "Scheduler/accounting only; a COMPLETED state is not scientific acceptance"}

    def preflight_check(self, *, partition: str | None = None, account: str | None = None,
                        gpu_type: str | None = None) -> dict:
        """Read-only Slurm preflight via sinfo/sacctmgr; safe mock no-op under MockScheduler."""
        self.policy.require("status")
        part = partition if partition is not None else self.partition
        acct = account if account is not None else self.account
        for label, value in (("partition", part), ("account", acct), ("gpu_type", gpu_type)):
            if value is not None and (not isinstance(value, str) or not _TOKEN_RE.fullmatch(value)):
                raise PolicyError(f"Invalid preflight {label} token")
        if self.mode == "mock":
            return {
                "status": "mock-skipped",
                "scheduler": "mock",
                "ok": True,
                "partition": part,
                "account": acct,
                "gpu_type": gpu_type,
                "partition_available": None,
                "account_authorized": None,
                "gpu_type_observed": None,
                "observations": [],
                "warnings": [],
                "scope": "Read-only scheduler preflight; mock mode performs no cluster query",
            }
        observations = []
        warnings = []
        partition_available = None
        account_authorized = None
        gpu_type_observed = None

        if part:
            sinfo_args = ["sinfo", "--noheader", "-p", part, "-o", "%P|%a|%D|%t|%G"]
            try:
                p = self._run(sinfo_args, timeout=15)
                rows = [line.strip() for line in p.stdout.splitlines() if line.strip()]
                observations.append({"argv": sinfo_args, "exit_code": p.returncode,
                                     "stdout": "\n".join(rows)[:8000], "stderr": p.stderr[:2000]})
                if p.returncode == 0 and rows:
                    partition_available = any(
                        len(r.split("|")) >= 2 and r.split("|")[1].strip().lower() == "up"
                        for r in rows
                    )
                    if not partition_available:
                        warnings.append(f"Partition {part} is not reporting UP in sinfo")
                    if gpu_type:
                        needle = gpu_type.lower()
                        gpu_type_observed = any(
                            len(r.split("|")) >= 5 and needle in r.split("|")[4].lower()
                            for r in rows
                        )
                        if not gpu_type_observed:
                            warnings.append(f"GPU type {gpu_type} not observed in sinfo GRES for partition {part}")
                else:
                    partition_available = False
                    warnings.append(f"Partition {part} returned no sinfo rows (exit {p.returncode})")
            except (OSError, subprocess.TimeoutExpired) as exc:
                observations.append({"argv": sinfo_args, "error": str(exc)})
                warnings.append(f"sinfo unavailable: {exc}")

        if acct:
            user = getpass.getuser()
            sacctmgr_args = [
                "sacctmgr", "--noheader", "--parsable2", "show", "associations",
                f"where", f"user={user}", f"account={acct}",
                "format=Account,User,Partition,QOS",
            ]
            try:
                p = self._run(sacctmgr_args, timeout=15)
                rows = [line.strip() for line in p.stdout.splitlines() if line.strip()]
                observations.append({"argv": sacctmgr_args, "exit_code": p.returncode,
                                     "stdout": "\n".join(rows)[:8000], "stderr": p.stderr[:2000]})
                if p.returncode == 0:
                    account_authorized = any(
                        len(r.split("|")) >= 2
                        and r.split("|")[0].strip() == acct
                        and r.split("|")[1].strip() == user
                        for r in rows
                    )
                    if not account_authorized:
                        warnings.append(f"No sacctmgr association found for user {user} and account {acct}")
                else:
                    warnings.append(f"sacctmgr returned exit code {p.returncode}")
            except (OSError, subprocess.TimeoutExpired) as exc:
                observations.append({"argv": sacctmgr_args, "error": str(exc)})
                warnings.append(f"sacctmgr unavailable: {exc}")

        hard_fail = (partition_available is False) or (account_authorized is False) or (gpu_type_observed is False)
        any_error = any("error" in obs for obs in observations)
        status = "degraded" if any_error else "observed"
        return {
            "status": status,
            "scheduler": self.mode,
            "ok": not hard_fail and not any_error,
            "partition": part,
            "account": acct,
            "gpu_type": gpu_type,
            "partition_available": partition_available,
            "account_authorized": account_authorized,
            "gpu_type_observed": gpu_type_observed,
            "observations": observations,
            "warnings": warnings,
            "scope": "Read-only Slurm preflight; live availability can change before submission",
        }

    def prepare_scientific(self, spec):
        from .scientific_jobs import prepare
        return prepare(self, spec)

    def verify(self, plan_id, **kwargs):
        from .scientific_jobs import verify
        return verify(self, plan_id, **kwargs)

    def logs(self, plan_id):
        from .scientific_jobs import logs
        return logs(self, plan_id)

    def prepare(self, task_kind="cpu_smoke", job_name="scientific-smoke", *,
                dependency_afterok=None, array_spec=None, qos=None, signal=None,
                requeue: bool = False):
        self.policy.require("prepare")
        if task_kind != "cpu_smoke":
            raise PolicyError("prepare-smoke accepts only cpu_smoke; use prepare-job for a reviewed scientific specification")
        if not isinstance(job_name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", job_name):
            raise PolicyError("Invalid job name")
        if not isinstance(requeue, bool):
            raise PolicyError("requeue must be a boolean")
        if not self.account or not self.partition:
            raise PolicyError("Configure the actual site account and partition first")
        deps = validate_dependency_afterok(dependency_afterok) if dependency_afterok is not None else None
        arr = validate_array_spec(array_spec) if array_spec is not None else None
        qos_val = validate_qos(qos) if qos is not None else None
        sig_val = validate_signal(signal) if signal is not None else None
        seed = uuid.uuid4().hex
        # Paths and actual command are sealed into the content-addressed plan.
        attempt = self.policy.output("prepared/" + seed + "/.keep").parent
        payload = {"schema": 1, "task_kind": task_kind, "scheduler": self.mode, "seed": seed,
                   "job_name": job_name + "-" + seed[:10], "account": self.account, "partition": self.partition,
                   "cpus": 1, "memory_gb": 2, "minutes": 2,
                   "python": self.python, "attempt_dir": str(attempt), "expected_output": str(attempt / "result.json")}
        if deps is not None:
            payload["dependency_afterok"] = deps
        if arr is not None:
            payload["array_spec"] = arr
        if qos_val is not None:
            payload["qos"] = qos_val
        if sig_val is not None:
            payload["signal"] = sig_val
        if requeue:
            payload["requeue"] = True
        result = {"schema": 1, "task_kind": "controller-cpu-smoke", "attempt_seed": seed, "scientific_status": "unestablished"}
        program = "import json,platform;from pathlib import Path;v=" + repr(result) + ";v['python']=platform.python_version();Path('result.json').write_text(json.dumps(v,indent=2)+chr(10));print(json.dumps(v))"
        lines = sbatch_directives(
            job_name=payload["job_name"], account=self.account, partition=self.partition,
            cpus=1, memory_gb=2, minutes=2, dependency_afterok=deps,
            array_spec=arr, qos=qos_val, signal=sig_val, requeue=requeue,
        ) + [
            "set -euo pipefail", "umask 077", "export PYTHONDONTWRITEBYTECODE=1",
            "cd -- " + shlex.quote(str(attempt)),
            "mkdir -p " + shlex.quote(str(attempt / "tmp")),
            "export TMPDIR=" + shlex.quote(str(attempt / "tmp")),
            shlex.quote(self.python) + " -B -c " + shlex.quote(program), "",
        ]
        script = "\n".join(lines)
        path = attempt / "run.sbatch"
        path.write_text(script)
        payload["script_path"] = str(path)
        payload["script_sha256"] = _sha(script.encode())
        plan_id = _sha(_canonical(payload))
        plan = {"plan_id": plan_id, "payload": payload}
        self.policy.create_json("plans/" + plan_id + ".json", plan)
        return {"status": "prepared", "plan_id": plan_id, "plan": payload, "submission_status": "not-submitted",
                "required_authorization": "Host must authorize this exact content-addressed plan before submit",
                "scientific_status": "unestablished"}

    def _plan(self, plan_id):
        if not isinstance(plan_id, str) or not re.fullmatch(r"[a-f0-9]{64}", plan_id):
            raise PolicyError("Invalid content-addressed plan ID")
        p = self.policy.output("plans/" + plan_id + ".json")
        if not p.is_file():
            raise PolicyError("Prepared plan not found")
        obj = json.loads(p.read_text())
        payload = obj["payload"]
        if obj.get("plan_id") != plan_id or _sha(_canonical(payload)) != plan_id:
            raise PolicyError("Plan identity/seal mismatch")
        script = Path(payload["script_path"]).resolve()
        if not script.is_relative_to(self.policy.run_root) or _sha(script.read_bytes()) != payload["script_sha256"]:
            raise PolicyError("Prepared script identity mismatch")
        if payload.get("task_kind") == "scientific_script":
            from .scientific_jobs import validate_plan
            validate_plan(self, payload)
        elif payload.get("task_kind") != "cpu_smoke":
            raise PolicyError("Unsupported prepared task")
        if payload.get("scheduler") != self.mode:
            raise PolicyError("Plan scheduler does not match this runtime")
        return payload

    def submit(self, plan_id):
        self.policy.require("submit")
        if plan_id not in self.policy.authorized_plan_ids:
            raise PolicyError("This exact plan has no host submission authorization")
        payload = self._plan(plan_id)
        after_plan_id = payload.get("after_plan_id")
        after_plan_job_id = None
        if after_plan_id:
            prev_receipt_path = self.policy.run_root / "submissions" / f"{after_plan_id}.json"
            if not prev_receipt_path.is_file() or prev_receipt_path.is_symlink():
                raise PolicyError(
                    f"Prerequisite plan {after_plan_id[:12]} must be approved and submitted first "
                    f"(run /approve {after_plan_id[:12]})"
                )
            prev_receipt = json.loads(prev_receipt_path.read_text())
            prev_job = str(prev_receipt.get("job_id") or "").strip()
            if not re.fullmatch(r"[1-9][0-9]*", prev_job):
                raise PolicyError(
                    f"Prerequisite plan {after_plan_id[:12]} does not have a confirmed Slurm job ID yet"
                )
            after_plan_job_id = prev_job
        lock = self.policy.output("submissions/" + plan_id + ".lock")
        fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            receipt_path = self.policy.output("submissions/" + plan_id + ".json")
            if receipt_path.exists():
                existing = json.loads(receipt_path.read_text())
                return {**existing, "status": "reused-submission" if existing.get("job_id") else "reconciliation-required",
                        "repeated_sbatch": False}
            receipt = {"plan_id": plan_id, "status": "submission-intent",
                       "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       "owner": getpass.getuser(), "scheduler": self.mode,
                       "script_sha256": payload["script_sha256"], "scientific_status": "unestablished"}
            if after_plan_id and after_plan_job_id:
                receipt["after_plan_id"] = after_plan_id
                receipt["after_plan_job_id"] = after_plan_job_id
            self.policy.create_json("submissions/" + plan_id + ".json", receipt)
            attempt = Path(payload["attempt_dir"])
            log_pattern = "slurm-%A_%a" if payload.get("array_spec") else "slurm-%j"
            args = ["sbatch", "--parsable", "--comment=compbio:" + plan_id[:24],
                    "--chdir=" + str(attempt), "--output=" + str(attempt / f"{log_pattern}.out"),
                    "--error=" + str(attempt / f"{log_pattern}.err")]
            if after_plan_job_id:
                dep_ids = [after_plan_job_id]
                for existing_dep in payload.get("dependency_afterok") or []:
                    if str(existing_dep) not in dep_ids:
                        dep_ids.append(str(existing_dep))
                args.append("--dependency=afterok:" + ":".join(dep_ids))
            args.append(payload["script_path"])
            try:
                p = self._run(args, timeout=30)
                receipt.update({"argv": args, "exit_code": p.returncode, "stdout": p.stdout[:8000], "stderr": p.stderr[:4000]})
                job = p.stdout.strip().split(";")[0]
                if p.returncode == 0 and re.fullmatch(r"[1-9][0-9]*", job):
                    receipt.update(status="submitted", job_id=job)
                elif p.returncode != 0:
                    receipt["status"] = "submission-rejected"
                else:
                    receipt["status"] = "submission-unknown"
            except (OSError, subprocess.TimeoutExpired) as e:
                receipt.update(status="submission-unknown", error=str(e))
            temp = self.policy.output("submissions/" + plan_id + ".result-" + uuid.uuid4().hex + ".json")
            temp.write_text(json.dumps(receipt, indent=2) + "\n")
            os.replace(temp, receipt_path)
            return receipt
        finally:
            os.close(fd)

    def validate_smoke(self, plan_id):
        payload = self._plan(plan_id)
        p = self.policy.output(Path(payload["expected_output"]).relative_to(self.policy.run_root))
        if not p.is_file():
            return {"status": "missing-output", "plan_id": plan_id, "scientific_status": "unestablished"}
        o = json.loads(p.read_text())
        ok = o.get("attempt_seed") == payload["seed"] and o.get("task_kind") == "controller-cpu-smoke"
        return {"status": "passed" if ok else "wrong-output-identity", "plan_id": plan_id, "output": str(p),
                "sha256": _sha(p.read_bytes()), "native_status": "controller-cpu-smoke" if ok else "not-established",
                "scientific_status": "unestablished", "scope": "Controller CPU artifact check, not scientific-engine validation"}


class MockScheduler:
    """Deterministic scheduler calls without subprocesses or scientific output."""

    def __call__(self, args, **_):
        if args[0] == "sbatch":
            # Use the plan digest fragment in the sealed submit command.
            marker = next(arg for arg in args if arg.startswith("--comment=compbio:"))
            job_id = 100_000_000 + int(marker[-12:], 16)
            return subprocess.CompletedProcess(args, 0, f"{job_id}\n", "")
        return subprocess.CompletedProcess(args, 0, "", "")
