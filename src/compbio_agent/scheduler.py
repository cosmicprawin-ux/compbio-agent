
"""Slurm submission with host-sealed scientific plans and durable receipts."""
from __future__ import annotations
import datetime,fcntl,getpass,hashlib,json,os,re,shlex,subprocess,sys,uuid
from pathlib import Path
from .policy import PolicyError

def _sha(data):return hashlib.sha256(data).hexdigest()
def _canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()

class SlurmExecutor:
    def __init__(self,policy,account=None,partition=None,python=None,runner=None):
        self.policy=policy;self.account=account;self.partition=partition
        self.python=str(python or sys.executable);self.runner=runner or subprocess.run
        self.mode = "mock" if isinstance(self.runner, MockScheduler) else "slurm"
        for value in [account,partition]:
            if value is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",value):raise PolicyError("Invalid site configuration token")
    def _run(self,args,timeout=15):
        return self.runner(args,capture_output=True,text=True,timeout=timeout,check=False,
                           env={k:v for k,v in os.environ.items() if not k.startswith("SBATCH_")})
    def status(self,job_id):
        self.policy.require("status")
        if not isinstance(job_id,str) or not re.fullmatch(r"[1-9][0-9]*(?:_[0-9]+)?",job_id):
            raise PolicyError("Expected explicit numeric Slurm job/task ID")
        observations=[]
        for args in [
            ["squeue","--jobs",job_id,"--noheader","--format=%i|%u|%T|%R"],
            ["sacct","--jobs",job_id,"--noheader","--parsable2","--format=JobIDRaw,User,State,ExitCode,Elapsed,AllocTRES"]]:
            try:
                p = self._run(args)
                lines = []
                for row in p.stdout.splitlines():
                    fields = row.split("|")
                    if len(fields) > 1 and fields[1].strip() == getpass.getuser():
                        lines.append(row)
                observations.append({"argv":args,"exit_code":p.returncode,
                                     "stdout":"\n".join(lines)[:20000],"stderr":p.stderr[:4000]})
            except (OSError,subprocess.TimeoutExpired) as e:observations.append({"argv":args,"error":str(e)})
        return {"status":"observed","job_id":job_id,"scheduler_observations":observations,
                "scheduler":self.mode,"scientific_status":"unestablished","scope":"Scheduler/accounting only; a COMPLETED state is not scientific acceptance"}
    def prepare_scientific(self, spec):
        from .scientific_jobs import prepare
        return prepare(self, spec)

    def verify(self, plan_id):
        from .scientific_jobs import verify
        return verify(self, plan_id)

    def logs(self, plan_id):
        from .scientific_jobs import logs
        return logs(self, plan_id)

    def prepare(self,task_kind="cpu_smoke",job_name="scientific-smoke"):
        self.policy.require("prepare")
        if task_kind!="cpu_smoke":raise PolicyError("prepare-smoke accepts only cpu_smoke; use prepare-job for a reviewed scientific specification")
        if not isinstance(job_name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}",job_name):raise PolicyError("Invalid job name")
        if not self.account or not self.partition:raise PolicyError("Configure the actual site account and partition first")
        seed=uuid.uuid4().hex
        # Paths and actual command are sealed into the content-addressed plan.
        attempt=self.policy.output("prepared/"+seed+"/.keep").parent
        payload={"schema":1,"task_kind":task_kind,"scheduler":self.mode,"seed":seed,"job_name":job_name+"-"+seed[:10],
                 "account":self.account,"partition":self.partition,"cpus":1,"memory_gb":2,"minutes":2,
                 "python":self.python,"attempt_dir":str(attempt),"expected_output":str(attempt/"result.json")}
        result={"schema":1,"task_kind":"controller-cpu-smoke","attempt_seed":seed,"scientific_status":"unestablished"}
        program="import json,platform;from pathlib import Path;v="+repr(result)+";v['python']=platform.python_version();Path('result.json').write_text(json.dumps(v,indent=2)+chr(10));print(json.dumps(v))"
        script="\n".join([
            "#!/bin/bash",f"#SBATCH --job-name={payload['job_name']}",f"#SBATCH --account={self.account}",
            f"#SBATCH --partition={self.partition}","#SBATCH --nodes=1","#SBATCH --ntasks=1",
            "#SBATCH --cpus-per-task=1","#SBATCH --mem=2G","#SBATCH --time=00:02:00",
            "set -euo pipefail","umask 077","export PYTHONDONTWRITEBYTECODE=1",
            "cd -- "+shlex.quote(str(attempt)),
            "mkdir -p "+shlex.quote(str(attempt/"tmp")),
            "export TMPDIR="+shlex.quote(str(attempt/"tmp")),
            shlex.quote(self.python)+" -B -c "+shlex.quote(program),""])
        path=attempt/"run.sbatch";path.write_text(script);payload["script_path"]=str(path);payload["script_sha256"]=_sha(script.encode())
        plan_id=_sha(_canonical(payload));plan={"plan_id":plan_id,"payload":payload}
        self.policy.create_json("plans/"+plan_id+".json",plan)
        return {"status":"prepared","plan_id":plan_id,"plan":payload,"submission_status":"not-submitted",
                "required_authorization":"Host must authorize this exact content-addressed plan before submit",
                "scientific_status":"unestablished"}
    def _plan(self,plan_id):
        if not isinstance(plan_id,str) or not re.fullmatch(r"[a-f0-9]{64}",plan_id):raise PolicyError("Invalid content-addressed plan ID")
        p=self.policy.output("plans/"+plan_id+".json")
        if not p.is_file():raise PolicyError("Prepared plan not found")
        obj=json.loads(p.read_text());payload=obj["payload"]
        if obj.get("plan_id")!=plan_id or _sha(_canonical(payload))!=plan_id:raise PolicyError("Plan identity/seal mismatch")
        script=Path(payload["script_path"]).resolve()
        if not script.is_relative_to(self.policy.run_root) or _sha(script.read_bytes())!=payload["script_sha256"]:
            raise PolicyError("Prepared script identity mismatch")
        if payload.get("task_kind") == "scientific_script":
            from .scientific_jobs import validate_plan
            validate_plan(self, payload)
        elif payload.get("task_kind") != "cpu_smoke":
            raise PolicyError("Unsupported prepared task")
        if payload.get("scheduler") != self.mode:
            raise PolicyError("Plan scheduler does not match this runtime")
        return payload
    def submit(self,plan_id):
        self.policy.require("submit")
        if plan_id not in self.policy.authorized_plan_ids:raise PolicyError("This exact plan has no host submission authorization")
        payload=self._plan(plan_id)
        lock=self.policy.output("submissions/"+plan_id+".lock")
        fd=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            receipt_path=self.policy.output("submissions/"+plan_id+".json")
            if receipt_path.exists():
                existing=json.loads(receipt_path.read_text())
                return {**existing,"status":"reused-submission" if existing.get("job_id") else "reconciliation-required",
                        "repeated_sbatch":False}
            receipt={"plan_id":plan_id,"status":"submission-intent","created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                     "owner":getpass.getuser(),"scheduler":self.mode,"script_sha256":payload["script_sha256"],"scientific_status":"unestablished"}
            self.policy.create_json("submissions/"+plan_id+".json",receipt)
            attempt = Path(payload["attempt_dir"])
            args = ["sbatch", "--parsable", "--comment=compbio:" + plan_id[:24],
                    "--chdir=" + str(attempt), "--output=" + str(attempt / "slurm-%j.out"),
                    "--error=" + str(attempt / "slurm-%j.err"), payload["script_path"]]
            try:
                p=self._run(args,timeout=30)
                receipt.update({"argv":args,"exit_code":p.returncode,"stdout":p.stdout[:8000],"stderr":p.stderr[:4000]})
                job=p.stdout.strip().split(";")[0]
                if p.returncode==0 and re.fullmatch(r"[1-9][0-9]*",job):receipt.update(status="submitted",job_id=job)
                elif p.returncode!=0:receipt["status"]="submission-rejected"
                else:receipt["status"]="submission-unknown"
            except (OSError,subprocess.TimeoutExpired) as e:receipt.update(status="submission-unknown",error=str(e))
            temp=self.policy.output("submissions/"+plan_id+".result-"+uuid.uuid4().hex+".json")
            temp.write_text(json.dumps(receipt,indent=2)+"\n");os.replace(temp,receipt_path)
            return receipt
        finally:os.close(fd)
    def validate_smoke(self,plan_id):
        payload=self._plan(plan_id)
        p = self.policy.output(Path(payload["expected_output"]).relative_to(self.policy.run_root))
        if not p.is_file():return {"status":"missing-output","plan_id":plan_id,"scientific_status":"unestablished"}
        o=json.loads(p.read_text())
        ok=o.get("attempt_seed")==payload["seed"] and o.get("task_kind")=="controller-cpu-smoke"
        return {"status":"passed" if ok else "wrong-output-identity","plan_id":plan_id,"output":str(p),
                "sha256":_sha(p.read_bytes()),"native_status":"controller-cpu-smoke" if ok else "not-established",
                "scientific_status":"unestablished","scope":"Controller CPU artifact check, not scientific-engine validation"}


class MockScheduler:
    """Deterministic scheduler calls without subprocesses or scientific output."""

    def __call__(self, args, **_):
        if args[0] == "sbatch":
            # Use the plan digest fragment in the sealed submit command.
            marker = next(arg for arg in args if arg.startswith("--comment=compbio:"))
            job_id = 100_000_000 + int(marker[-12:], 16)
            return subprocess.CompletedProcess(args, 0, f"{job_id}\n", "")
        return subprocess.CompletedProcess(args, 0, "", "")
