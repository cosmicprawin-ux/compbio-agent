"""Staged native worker; standard library only. Does not install scientific tools."""
from __future__ import annotations
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


_CLEAN_ENV_VARS = ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV')


def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def descendant_pids(root_pid: int, proc_root: Path = Path('/proc')) -> set[int]:
    """Return root_pid plus all currently visible descendant PIDs from /proc."""
    children: dict[int, list[int]] = {}
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return {root_pid}
    for entry in entries:
        name = entry.name
        if not name.isdigit():
            continue
        pid = int(name)
        try:
            raw = (entry / 'stat').read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        rparen = raw.rfind(')')
        if rparen < 0:
            continue
        fields = raw[rparen + 2:].split()
        if len(fields) < 2 or not fields[1].isdigit():
            continue
        ppid = int(fields[1])
        children.setdefault(ppid, []).append(pid)
    owned: set[int] = {root_pid}
    queue = [root_pid]
    while queue:
        current = queue.pop()
        for child_pid in children.get(current, ()):
            if child_pid not in owned:
                owned.add(child_pid)
                queue.append(child_pid)
    return owned


def is_owned_pid(pid: int, group: int, owned_pids: set[int] | None = None) -> bool:
    """Return True if pid belongs to the worker's process tree or process group."""
    if pid == group:
        return True
    if owned_pids and pid in owned_pids:
        return True
    try:
        return os.getpgid(pid) == group
    except OSError:
        return False


def activity(group, *, proc_root: Path = Path('/proc')):
    """Return True/False only with usable pmon telemetry for this owned process tree/group."""
    try:
        result = subprocess.run(['nvidia-smi', 'pmon', '-c', '1', '-s', 'u'], capture_output=True, text=True, timeout=12)
        if result.returncode:
            return None
        owned_pids = descendant_pids(group, proc_root=proc_root)
        observed = False
        for row in result.stdout.splitlines():
            fields = row.split()
            if not fields or fields[0] == '#':
                continue
            if len(fields) < 4 or not fields[1].isdigit():
                continue
            if not is_owned_pid(int(fields[1]), group, owned_pids):
                continue
            if fields[3].isdigit():
                observed = True
                if int(fields[3]) > 0:
                    return True
        # An empty/unreadable owned-process sample is unknown, not proof of idle.
        return False if observed else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def build_child_env(base_env: dict[str, str], plan: dict, root: Path, work: Path,
                    array_task_id: str | None = None) -> dict[str, str]:
    """Build the child environment, optionally stripping parent Python env vars."""
    env = dict(base_env)
    if plan.get('clean_env') is True:
        for var in _CLEAN_ENV_VARS:
            env.pop(var, None)
        env['PYTHONNOUSERSITE'] = '1'
    env.update(
        COMPBIO_INPUT_DIR=str(root / 'inputs'),
        COMPBIO_OUTPUT_DIR=str(work),
        TMPDIR=str(work / 'tmp'),
        PYTHONDONTWRITEBYTECODE='1',
    )
    if array_task_id is not None:
        env['COMPBIO_ARRAY_TASK_ID'] = array_task_id
    for key in ('OMP_NUM_THREADS', 'OPENMM_CPU_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        env[key] = str(plan['resources']['cpus'])
    if not plan['resources']['gpus']:
        env['CUDA_VISIBLE_DEVICES'] = ''
        env['ROCR_VISIBLE_DEVICES'] = ''
    return env


def main():
    launch, seal = Path(sys.argv[1]), sys.argv[2]
    if digest(launch) != seal:
        raise ValueError('Launch specification seal changed')
    plan = json.loads(launch.read_text())
    root = launch.parent.resolve()
    if root != Path(plan['attempt_dir']).resolve():
        raise ValueError('Unexpected attempt directory')
    for name, expected in plan['files'].items():
        p = root / name
        if p.is_symlink() or not p.resolve().is_relative_to(root) or digest(p) != expected:
            raise ValueError('Scientific input/worker seal changed')
    work_base = root / 'work'
    if plan['scheduler'] != 'slurm' or not os.environ.get('SLURM_JOB_ID', '').isdigit():
        raise ValueError('Scientific worker requires a real Slurm allocation')
    array_task_id = os.environ.get('SLURM_ARRAY_TASK_ID') if plan.get('array_spec') else None
    if array_task_id is not None:
        if not array_task_id.isdigit():
            raise ValueError('Invalid SLURM_ARRAY_TASK_ID')
        work = work_base / f'task-{array_task_id}'
        work.mkdir(mode=0o700, exist_ok=True)
    else:
        work = work_base
    if work.resolve() != work or any(work.iterdir()):
        raise ValueError('Scientific workspace must be fresh; create a new plan for a restart')
    env = build_child_env(os.environ, plan, root, work, array_task_id=array_task_id)
    (work / 'tmp').mkdir(mode=0o700)
    # Expose staged read-only inputs directly in work/ as well as $COMPBIO_INPUT_DIR
    # so scripts opening relative input filenames (e.g. "1u72.pdb") work out of the box.
    inputs_dir = root / 'inputs'
    if inputs_dir.is_dir():
        for name in plan.get('files', {}):
            if not name.startswith('inputs/'):
                continue
            rel = Path(name[len('inputs/'):])
            src = inputs_dir / rel
            dst = work / rel
            if src.is_file() and not dst.exists() and not dst.is_symlink():
                dst.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                dst.symlink_to(src)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    child = subprocess.Popen([plan['interpreter'], str(root / 'job-script'), *plan['arguments']],
                             cwd=work, env=env, start_new_session=True)
    def terminate(_signum=None, _frame=None):
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
    def forward_usr1(_signum=None, _frame=None):
        if child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGUSR1)
            except OSError:
                pass
    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    if hasattr(signal, 'SIGUSR1'):
        signal.signal(signal.SIGUSR1, forward_usr1)
    reason = 'process-exit'
    last = time.monotonic()
    # Unknown intervals reset the demonstrable-idle interval. Never treat a
    # monitoring outage as evidence to kill a job. Record each observation.
    telemetry_name = f'gpu-activity-{array_task_id}.jsonl' if array_task_id is not None else 'gpu-activity.jsonl'
    telemetry = root / telemetry_name
    while child.poll() is None:
        if not plan['resources']['gpus']:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            continue
        sample = activity(child.pid)
        now = time.monotonic()
        with telemetry.open('a') as out:
            out.write(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                  'owned_gpu_work': sample, 'seconds_since_work_or_unknown': now - last}) + '\n')
        if sample is True or sample is None:
            last = now
        if sample is False and now - last >= plan['gpu_idle_seconds']:
            reason = 'owned-gpu-idle-limit'
            terminate()
            try:
                child.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
            break
        try:
            child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            pass
    code = child.wait()
    record = {'schema': 1, 'seed': plan['seed'], 'launch_sha256': seal, 'scheduler': 'slurm',
              'job_id': os.environ['SLURM_JOB_ID'], 'exit_code': code,
              'started_utc': started, 'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'termination_reason': reason, 'scientific_status': 'unestablished'}
    if array_task_id is not None:
        record['array_task_id'] = array_task_id
    completion_name = f'completion-{array_task_id}.json' if array_task_id is not None else 'completion.json'
    temporary = root / f'.{completion_name}.tmp'
    temporary.write_text(json.dumps(record, indent=2) + '\n')
    os.replace(temporary, root / completion_name)
    return 124 if reason == 'owned-gpu-idle-limit' else (0 if code == 0 else 1)


if __name__ == '__main__':
    raise SystemExit(main())
