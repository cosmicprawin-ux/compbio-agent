"""Scientific-script plans. Scripts are reviewed executable code, not a sandbox.

Inputs are copied and hashed completely; native jobs run only after exact-plan
approval. Engine installation and scientific acceptance remain separate.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import uuid
from .policy import PolicyError


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def relative(value):
    if not isinstance(value, str) or not value or '\\' in value:
        raise PolicyError('Expected a nonempty relative file path')
    path = Path(value)
    if path.is_absolute() or any(part in {'', '.', '..'} for part in value.split('/')):
        raise PolicyError('File path must stay within its declared directory')
    if any(ord(c) < 32 for c in value):
        raise PolicyError('Control characters in a file path are forbidden')
    return path


def integer(value, name, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise PolicyError(f'{name} must be an integer in {minimum}..{maximum}')
    return value


def output_specs(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise PolicyError('Declare 1..64 expected outputs')
    paths = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {'path', 'format', 'min_bytes', 'checks'}:
            raise PolicyError('Invalid output declaration')
        name = str(relative(row.get('path')))
        if name in paths:
            raise PolicyError('Duplicate expected output')
        paths.add(name)
        if row.get('format', 'file') not in {'file', 'json'}:
            raise PolicyError('Output format must be file or json')
        integer(row.get('min_bytes', 1), 'min_bytes', 1, 1024**4)
        checks = row.get('checks', [])
        if not isinstance(checks, list) or len(checks) > 64 or (checks and row.get('format') != 'json'):
            raise PolicyError('Checks require a JSON output')
        for check in checks:
            if not isinstance(check, dict) or set(check) != {'field', 'op', 'value'}:
                raise PolicyError('Checks require field, op and value')
            if not isinstance(check['field'], str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,160}', check['field']):
                raise PolicyError('Invalid JSON field selector')
            if check['op'] not in {'eq', 'gt', 'ge', 'lt', 'le', 'finite'}:
                raise PolicyError('Unknown output check operator')
    return rows


def prepare(executor, spec):
    executor.policy.require('prepare')
    if executor.mode != 'slurm':
        raise PolicyError('Scientific submission requires the native Slurm scheduler; configure site.scheduler=slurm')
    if not isinstance(spec, dict) or set(spec) - {'schema', 'script', 'interpreter', 'arguments', 'inputs', 'resources', 'outputs', 'job_name', 'prepared_inputs'}:
        raise PolicyError('Invalid scientific job specification fields')
    if spec.get('schema') != 1:
        raise PolicyError('Expected scientific job specification schema 1')
    name = spec.get('job_name', 'compbio-science')
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', name):
        raise PolicyError('Invalid job name')
    if not executor.account or not executor.partition:
        raise PolicyError('Configure the site account and partition')
    interpreter = spec.get('interpreter')
    if not isinstance(interpreter, str) or not Path(interpreter).is_absolute() or any(ord(c) < 32 for c in interpreter):
        raise PolicyError('Specify an absolute interpreter path available on compute nodes')
    args = spec.get('arguments', [])
    if not isinstance(args, list) or len(args) > 128 or any(not isinstance(x, str) or len(x) > 4096 or '\x00' in x for x in args):
        raise PolicyError('arguments must be a bounded list of strings')
    inputs = spec.get('inputs', {})
    if not isinstance(inputs, dict) or len(inputs) > 256:
        raise PolicyError('inputs must map at most 256 relative names to source files')
    resources = spec.get('resources', {})
    if not isinstance(resources, dict) or set(resources) - {'cpus', 'memory_gb', 'minutes', 'gpus', 'gpu_type', 'nodes', 'tasks', 'constraint'}:
        raise PolicyError('Unsupported resource field')
    resources = {**{'cpus': 1, 'memory_gb': 4, 'minutes': 10, 'gpus': 0, 'nodes': 1, 'tasks': 1}, **resources}
    for key, lo, hi in [('cpus', 1, 4096), ('memory_gb', 1, 1048576), ('minutes', 1, 43200), ('gpus', 0, 16), ('nodes', 1, 1), ('tasks', 1, 1)]:
        integer(resources[key], key, lo, hi)
    constraint = resources.get('constraint')
    if constraint is not None and (not isinstance(constraint, str) or not re.fullmatch(r'[A-Za-z0-9_&|()\[\]-]{1,160}', constraint)):
        raise PolicyError('Invalid Slurm node constraint')
    gpu_type = resources.get('gpu_type')
    if gpu_type is not None and (not isinstance(gpu_type, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', gpu_type) or not resources['gpus']):
        raise PolicyError('gpu_type requires a valid GPU request')
    if resources['gpus'] and spec.get('prepared_inputs') is not True:
        raise PolicyError('Complete CPU input preparation before requesting GPUs; set prepared_inputs=true after review')
    outputs = output_specs(spec.get('outputs'))
    # Validate every source before creating a plan. Copies become the submitted inputs.
    script = executor.policy.resolve_input(spec.get('script'))
    if script.stat().st_size > 1024 * 1024:
        raise PolicyError('Scientific script exceeds 1 MiB')
    source_inputs = {str(relative(k)): executor.policy.resolve_input(v) for k, v in inputs.items()}
    if sum(p.stat().st_size for p in source_inputs.values()) > 16 * 1024**3:
        raise PolicyError('Stage larger datasets separately; this plan supports up to 16 GiB of copied inputs')
    seed = uuid.uuid4().hex
    attempt = executor.policy.output('prepared/' + seed + '/.keep').parent
    staged = attempt / 'inputs'; staged.mkdir(mode=0o700)
    work = attempt / 'work'; work.mkdir(mode=0o700)
    files = {}
    def copy(source, destination):
        destination.parent.mkdir(parents=True, exist_ok=True)
        before = digest(source)
        with source.open('rb') as inp, destination.open('xb') as out:
            shutil.copyfileobj(inp, out)
        if digest(source) != before or digest(destination) != before:
            raise PolicyError('Input changed while staging')
        destination.chmod(0o400)
        files[str(destination.relative_to(attempt))] = before
    copy(script, attempt / 'job-script')
    for dest, source in source_inputs.items():
        copy(source, staged / dest)
    copy(Path(__file__).with_name('job_worker.py'), attempt / 'job-worker.py')
    payload = {'schema': 2, 'task_kind': 'scientific_script', 'scheduler': executor.mode, 'seed': seed,
               'job_name': name + '-' + seed[:10], 'account': executor.account, 'partition': executor.partition,
               'resources': resources, 'interpreter': interpreter, 'arguments': args, 'files': files,
               'outputs': outputs, 'attempt_dir': str(attempt), 'work_dir': str(work),
               'worker_python': executor.python, 'gpu_idle_seconds': 1200,
               'prepared_inputs': spec.get('prepared_inputs', False)}
    launch = attempt / 'launch.json'
    launch.write_text(json.dumps(payload, indent=2) + '\n')
    payload['launch_sha256'] = digest(launch)
    r = resources
    lines = ['#!/bin/bash', f'#SBATCH --job-name={payload["job_name"]}', f'#SBATCH --account={executor.account}',
             f'#SBATCH --partition={executor.partition}', '#SBATCH --nodes=1', '#SBATCH --ntasks=1',
             f'#SBATCH --cpus-per-task={r["cpus"]}', f'#SBATCH --mem={r["memory_gb"]}G',
             f'#SBATCH --time={r["minutes"] // 60:02d}:{r["minutes"] % 60:02d}:00']
    if constraint:
        lines.append('#SBATCH --constraint=' + constraint)
    if r['gpus']:
        gpu = f'{gpu_type}:' if gpu_type else ''
        lines.append(f'#SBATCH --gpus={gpu}{r["gpus"]}')
    lines += ['set -euo pipefail', 'umask 077',
              'export OMP_NUM_THREADS=' + str(r['cpus']),
              'exec ' + ' '.join(shlex.quote(x) for x in [executor.python, '-B', str(attempt / 'job-worker.py'), str(launch), payload['launch_sha256']]), '']
    run = attempt / 'run.sbatch'; run.write_text('\n'.join(lines))
    payload.update(script_path=str(run), script_sha256=digest(run))
    plan_id = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    executor.policy.create_json('plans/' + plan_id + '.json', {'plan_id': plan_id, 'payload': payload})
    return {'status': 'prepared', 'plan_id': plan_id, 'plan': payload, 'submission_status': 'not-submitted',
            'required_authorization': 'Review the script, staged inputs and resources; authorize this exact plan ID',
            'scientific_status': 'unestablished'}


def validate_plan(executor, payload):
    attempt = Path(payload['attempt_dir']).resolve()
    if not attempt.is_relative_to(executor.policy.run_root) or payload.get('schema') != 2:
        raise PolicyError('Scientific attempt escapes the session')
    for name, expected in {**payload['files'], 'launch.json': payload['launch_sha256']}.items():
        path = attempt / relative(name)
        if path.is_symlink() or not path.resolve().is_relative_to(attempt) or digest(path) != expected:
            raise PolicyError('Staged scientific input or worker identity changed')
    if Path(payload['work_dir']).resolve() != attempt / 'work':
        raise PolicyError('Invalid scientific output workspace')


def logs(executor, plan_id):
    executor.policy.require('inspect')
    payload = executor._plan(plan_id)
    receipt = json.loads(executor.policy.output('submissions/' + plan_id + '.json').read_text())
    job = receipt.get('job_id', '')
    if receipt.get('plan_id') != plan_id or not re.fullmatch(r'[1-9][0-9]*', job):
        raise PolicyError('A confirmed plan-linked job receipt is required')
    rows = {}
    for suffix in ('out', 'err'):
        p = Path(payload['attempt_dir']) / f'slurm-{job}.{suffix}'
        if p.is_symlink():
            raise PolicyError('Log symlink refused')
        if p.exists():
            with p.open('rb') as stream:
                stream.seek(max(0, p.stat().st_size - 16000))
                rows[suffix] = stream.read(16000).decode('utf-8', errors='replace')
        else:
            rows[suffix] = None
    return {'status': 'read', 'plan_id': plan_id, 'job_id': job, 'logs': rows, 'scope': 'Bounded log tails; not scientific validation'}


def verify(executor, plan_id):
    executor.policy.require('inspect')
    payload = executor._plan(plan_id)
    if payload['task_kind'] == 'cpu_smoke':
        return executor.validate_smoke(plan_id)
    receipt_path = executor.policy.output('submissions/' + plan_id + '.json')
    if not receipt_path.exists():
        return {'status': 'not-submitted', 'plan_id': plan_id, 'scientific_status': 'unestablished'}
    receipt = json.loads(receipt_path.read_text())
    attempt = Path(payload['attempt_dir'])
    completion = attempt / 'completion.json'
    if not completion.is_file():
        return {'status': 'missing-output', 'plan_id': plan_id, 'scientific_status': 'unestablished'}
    if completion.is_symlink() or completion.stat().st_size > 65536:
        raise PolicyError('Invalid completion receipt')
    run = json.loads(completion.read_text())
    if (receipt.get('plan_id') != plan_id or not receipt.get('job_id') or run.get('job_id') != receipt['job_id']
            or run.get('seed') != payload['seed'] or run.get('launch_sha256') != payload['launch_sha256']
            or run.get('scheduler') != 'slurm' or executor.mode != 'slurm'):
        raise PolicyError('Scientific completion does not match the native submission')
    failures = []
    if run.get('exit_code') != 0 or run.get('termination_reason') != 'process-exit':
        failures.append('Scientific process did not complete normally')
    gpu_monitor = None
    if payload['resources']['gpus']:
        telemetry = attempt / 'gpu-activity.jsonl'
        counts = {'active': 0, 'idle': 0, 'unknown': 0}
        try:
            if telemetry.is_symlink() or telemetry.stat().st_size > 16 * 1024**2:
                raise ValueError('Unsafe or oversized GPU telemetry')
            with telemetry.open() as stream:
                for line in stream:
                    sample = json.loads(line).get('owned_gpu_work')
                    if sample is True:
                        counts['active'] += 1
                    elif sample is False:
                        counts['idle'] += 1
                    elif sample is None:
                        counts['unknown'] += 1
                    else:
                        raise ValueError('Invalid GPU activity observation')
            gpu_monitor = {'status': 'observed-work' if counts['active'] else 'unconfirmed',
                           'samples': counts, 'sha256': digest(telemetry),
                           'scope': 'Owned-process GPU SM activity; allocation alone is not computation'}
            if not counts['active']:
                failures.append('No owned-process GPU work observed; native GPU execution remains unconfirmed')
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            gpu_monitor = {'status': 'unconfirmed', 'samples': counts}
            failures.append('GPU monitoring evidence unavailable: ' + str(exc))
    artifacts = []
    work = Path(payload['work_dir'])
    for spec in payload['outputs']:
        p = work / relative(spec['path'])
        if p.is_symlink() or not p.resolve().is_relative_to(work) or not p.is_file():
            failures.append('Missing or unsafe output: ' + spec['path']); continue
        if p.stat().st_size < spec.get('min_bytes', 1):
            failures.append('Output too small: ' + spec['path']); continue
        before = digest(p)
        artifacts.append({'path': spec['path'], 'bytes': p.stat().st_size, 'sha256': before})
        if spec.get('format') == 'json':
            try:
                if p.stat().st_size > 16 * 1024**2:
                    raise ValueError('JSON output exceeds 16 MiB')
                data = json.loads(p.read_text())
                for check in spec.get('checks', []):
                    value = data
                    for field in check['field'].split('.'):
                        value = value[field]
                    op, expected = check['op'], check['value']
                    if op != 'eq' and (type(value) not in (int, float) or not math.isfinite(value)):
                        raise ValueError('Expected finite numeric output')
                    passed = {'eq': lambda: value == expected, 'gt': lambda: value > expected,
                              'ge': lambda: value >= expected, 'lt': lambda: value < expected,
                              'le': lambda: value <= expected, 'finite': lambda: True}[op]()
                    if not passed:
                        raise ValueError('Output check failed: ' + check['field'])
                if digest(p) != before:
                    raise ValueError('Output changed during validation')
            except (ValueError, KeyError, TypeError, UnicodeError) as exc:
                failures.append(spec['path'] + ': ' + str(exc))
    report = {'status': 'passed' if not failures else 'failed', 'plan_id': plan_id, 'job_id': receipt['job_id'],
              'scheduler': executor.mode, 'artifacts': artifacts, 'failures': failures,
              'gpu_monitor': gpu_monitor,
              'scientific_status': 'unestablished', 'scope': 'Native process, output identity and declared checks only; method-specific scientific acceptance remains separate'}
    executor.policy.create_json('verifications/' + plan_id + '-' + uuid.uuid4().hex + '.json', report)
    return report
