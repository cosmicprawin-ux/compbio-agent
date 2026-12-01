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


def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def activity(group):
    """Return True/False only with usable pmon telemetry for this process group."""
    try:
        result = subprocess.run(['nvidia-smi', 'pmon', '-c', '1', '-s', 'u'], capture_output=True, text=True, timeout=12)
        if result.returncode:
            return None
        observed = False
        for row in result.stdout.splitlines():
            fields = row.split()
            if not fields or fields[0] == '#':
                continue
            if len(fields) < 4 or not fields[1].isdigit():
                continue
            try:
                if os.getpgid(int(fields[1])) != group:
                    continue
            except OSError:
                continue
            if fields[3].isdigit():
                observed = True
                if int(fields[3]) > 0:
                    return True
        # An empty/unreadable owned-process sample is unknown, not proof of idle.
        return False if observed else None
    except (OSError, subprocess.TimeoutExpired):
        return None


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
    work = root / 'work'
    if work.resolve() != work or any(work.iterdir()):
        raise ValueError('Scientific workspace must be fresh; create a new plan for a restart')
    if plan['scheduler'] != 'slurm' or not os.environ.get('SLURM_JOB_ID', '').isdigit():
        raise ValueError('Scientific worker requires a real Slurm allocation')
    env = dict(os.environ, COMPBIO_INPUT_DIR=str(root / 'inputs'), COMPBIO_OUTPUT_DIR=str(work),
               TMPDIR=str(work / 'tmp'), PYTHONDONTWRITEBYTECODE='1')
    for key in ('OMP_NUM_THREADS', 'OPENMM_CPU_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        env[key] = str(plan['resources']['cpus'])
    if not plan['resources']['gpus']:
        env['CUDA_VISIBLE_DEVICES'] = ''
        env['ROCR_VISIBLE_DEVICES'] = ''
    (work / 'tmp').mkdir(mode=0o700)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    child = subprocess.Popen([plan['interpreter'], str(root / 'job-script'), *plan['arguments']],
                             cwd=work, env=env, start_new_session=True)
    def terminate(_signum=None, _frame=None):
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    reason = 'process-exit'
    last = time.monotonic()
    # Unknown intervals reset the demonstrable-idle interval. Never treat a
    # monitoring outage as evidence to kill a job. Record each observation.
    telemetry = root / 'gpu-activity.jsonl'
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
                                  'owned_gpu_work': sample, 'seconds_since_work_or_unknown': now-last}) + '\n')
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
    temporary = root / 'completion.tmp'
    temporary.write_text(json.dumps(record, indent=2) + '\n')
    os.replace(temporary, root / 'completion.json')
    return 124 if reason == 'owned-gpu-idle-limit' else (0 if code == 0 else 1)


if __name__ == '__main__':
    raise SystemExit(main())
