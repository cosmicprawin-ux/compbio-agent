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
import time
import uuid
from .policy import PolicyError
from .scheduler import (
    sbatch_directives,
    validate_array_spec,
    validate_dependency_afterok,
    validate_qos,
    validate_signal,
)


_ALLOWED_SPEC_FIELDS = frozenset({
    'schema', 'script', 'script_content', 'script_name', 'interpreter', 'arguments', 'inputs', 'inputs_from_plan',
    'after_plan_id', 'resources', 'outputs', 'job_name', 'prepared_inputs', 'clean_env',
    'dependency_afterok', 'array_spec', 'qos', 'signal', 'requeue', 'log_checks', 'gpu_idle_seconds',
})


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def copy_and_digest(source: Path, destination: Path) -> str:
    """Copy source to destination in a single pass while computing SHA-256."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    st_before = source.stat()
    hasher = hashlib.sha256()
    copied = 0
    with source.open('rb') as inp, destination.open('xb') as out:
        for block in iter(lambda: inp.read(1024 * 1024), b''):
            hasher.update(block)
            out.write(block)
            copied += len(block)
    st_after = source.stat()
    if (st_after.st_size != st_before.st_size
            or st_after.st_mtime_ns != st_before.st_mtime_ns
            or st_after.st_ino != st_before.st_ino
            or destination.stat().st_size != copied):
        try:
            destination.unlink()
        except OSError:
            pass
        raise PolicyError('Input changed while staging')
    destination.chmod(0o400)
    return hasher.hexdigest()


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


def _validate_pattern_list(value, label: str) -> list[str]:
    if not isinstance(value, list) or len(value) > 32:
        raise PolicyError(f'{label} must be a list of at most 32 strings')
    cleaned = []
    for item in value:
        if not isinstance(item, str) or not item or len(item) > 256 or '\x00' in item:
            raise PolicyError(f'{label} entries must be non-empty strings up to 256 characters')
        cleaned.append(item)
    return cleaned


def validate_log_checks(raw) -> dict:
    if not isinstance(raw, dict) or set(raw) - {'must_contain', 'must_not_contain', 'streams'}:
        raise PolicyError('log_checks allows only must_contain, must_not_contain, and streams')
    must_contain = _validate_pattern_list(raw.get('must_contain', []), 'log_checks.must_contain')
    must_not_contain = _validate_pattern_list(raw.get('must_not_contain', []), 'log_checks.must_not_contain')
    streams = raw.get('streams', ['out', 'err'])
    if (not isinstance(streams, list) or not streams
            or any(s not in {'out', 'err'} for s in streams)):
        raise PolicyError('log_checks.streams must be a non-empty subset of ["out", "err"]')
    if not must_contain and not must_not_contain:
        raise PolicyError('log_checks requires at least one must_contain or must_not_contain assertion')
    return {'must_contain': must_contain, 'must_not_contain': must_not_contain, 'streams': list(dict.fromkeys(streams))}


def output_specs(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise PolicyError('Declare 1..64 expected outputs')
    paths = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {'path', 'format', 'min_bytes', 'checks', 'must_contain', 'must_not_contain'}:
            raise PolicyError('Invalid output declaration')
        name = str(relative(row.get('path')))
        if name in paths:
            raise PolicyError('Duplicate expected output')
        paths.add(name)
        fmt = row.get('format', 'file')
        if fmt not in {'file', 'json', 'text'}:
            raise PolicyError('Output format must be file, json, or text')
        integer(row.get('min_bytes', 1), 'min_bytes', 1, 1024**4)
        checks = row.get('checks', [])
        if not isinstance(checks, list) or len(checks) > 64 or (checks and fmt != 'json'):
            raise PolicyError('Checks require a JSON output')
        for check in checks:
            if not isinstance(check, dict) or set(check) != {'field', 'op', 'value'}:
                raise PolicyError('Checks require field, op and value')
            if not isinstance(check['field'], str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,160}', check['field']):
                raise PolicyError('Invalid JSON field selector')
            if check['op'] not in {'eq', 'gt', 'ge', 'lt', 'le', 'finite'}:
                raise PolicyError('Unknown output check operator')
        if 'must_contain' in row:
            _validate_pattern_list(row['must_contain'], 'outputs.must_contain')
        if 'must_not_contain' in row:
            _validate_pattern_list(row['must_not_contain'], 'outputs.must_not_contain')
    return rows


def _resolve_plan_inputs(executor, raw_plan_inputs, existing_dests: set[str]) -> tuple[dict[str, Path], dict[str, dict]]:
    if raw_plan_inputs is None:
        return {}, {}
    if not isinstance(raw_plan_inputs, dict) or len(raw_plan_inputs) > 64:
        raise PolicyError('inputs_from_plan must map at most 64 relative names to prior plan artifacts')
    resolved_paths: dict[str, Path] = {}
    provenance: dict[str, dict] = {}
    for dest_raw, ref in raw_plan_inputs.items():
        dest = str(relative(dest_raw))
        if dest in existing_dests or dest in resolved_paths:
            raise PolicyError('Duplicate staged input destination: ' + dest)
        if not isinstance(ref, dict) or set(ref) != {'plan_id', 'artifact'}:
            raise PolicyError('inputs_from_plan entries must specify plan_id and artifact')
        prior_plan_id = ref['plan_id']
        prior_payload = executor._plan(prior_plan_id)
        artifact_rel = relative(ref['artifact'])
        prior_work = Path(prior_payload['work_dir']).resolve()
        candidate = (prior_work / artifact_rel)
        if candidate.is_symlink():
            raise PolicyError('Prior plan artifact symlink refused: ' + str(artifact_rel))
        resolved = candidate.resolve(strict=True)
        if not resolved.is_relative_to(prior_work) or not resolved.is_file():
            raise PolicyError('Prior plan artifact must be a regular file inside its work directory')
        resolved_paths[dest] = resolved
        provenance[dest] = {'plan_id': prior_plan_id, 'artifact': str(artifact_rel)}
    return resolved_paths, provenance


def prepare(executor, spec):
    executor.policy.require('prepare')
    if executor.mode != 'slurm':
        raise PolicyError('Scientific submission requires the native Slurm scheduler; configure site.scheduler=slurm')
    if not isinstance(spec, dict) or set(spec) - _ALLOWED_SPEC_FIELDS:
        raise PolicyError('Invalid scientific job specification fields')
    if spec.get('schema') != 1:
        raise PolicyError('Expected scientific job specification schema 1')
    name = spec.get('job_name', 'compbio-science')
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', name):
        raise PolicyError('Invalid job name')
    if not executor.account or not executor.partition:
        raise PolicyError('Configure the site account and partition')
    interpreter = spec.get('interpreter') or executor.python
    if not isinstance(interpreter, str) or not Path(interpreter).is_absolute() or any(ord(c) < 32 for c in interpreter):
        raise PolicyError('Specify an absolute interpreter path available on compute nodes')
    args = spec.get('arguments', [])
    if not isinstance(args, list) or len(args) > 128 or any(not isinstance(x, str) or len(x) > 4096 or '\x00' in x for x in args):
        raise PolicyError('arguments must be a bounded list of strings')
    inputs = spec.get('inputs', {})
    if not isinstance(inputs, dict) or len(inputs) > 256:
        raise PolicyError('inputs must map at most 256 relative names to source files')
    clean_env = spec.get('clean_env', False)
    if not isinstance(clean_env, bool):
        raise PolicyError('clean_env must be a boolean')
    gpu_idle_seconds = integer(spec.get('gpu_idle_seconds', 1200), 'gpu_idle_seconds', 60, 7200)
    deps = validate_dependency_afterok(spec['dependency_afterok']) if spec.get('dependency_afterok') is not None else None
    after_plan_id = spec.get('after_plan_id')
    after_plan_work_dir = None
    if after_plan_id is not None:
        if not isinstance(after_plan_id, str) or not re.fullmatch(r'[a-f0-9]{64}', after_plan_id):
            raise PolicyError('after_plan_id must be a 64-character lowercase SHA-256 hex plan ID')
        prior_payload = executor._plan(after_plan_id)
        if prior_payload.get('work_dir'):
            after_plan_work_dir = str(Path(prior_payload['work_dir']).resolve())
        elif prior_payload.get('attempt_dir'):
            after_plan_work_dir = str(Path(prior_payload['attempt_dir']).resolve())
    array_spec = validate_array_spec(spec['array_spec']) if spec.get('array_spec') is not None else None
    qos = validate_qos(spec['qos']) if spec.get('qos') is not None else None
    sig = validate_signal(spec['signal']) if spec.get('signal') is not None else None
    requeue = spec.get('requeue', False)
    if not isinstance(requeue, bool):
        raise PolicyError('requeue must be a boolean')
    log_checks = validate_log_checks(spec['log_checks']) if spec.get('log_checks') is not None else None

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
    has_script = bool(spec.get('script'))
    has_content = spec.get('script_content') is not None
    if has_script == has_content:
        raise PolicyError('Provide exactly one of script (existing file path) or script_content (inline script text)')
    script = None
    script_content_bytes = None
    script_name = spec.get('script_name')
    if script_name is not None:
        if not isinstance(script_name, str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,80}', script_name) or script_name in {'.', '..'}:
            raise PolicyError('script_name must be a simple filename (1-80 chars)')
    if has_script:
        script = executor.policy.resolve_input(spec.get('script'))
        if script.stat().st_size > 1024 * 1024:
            raise PolicyError('Scientific script exceeds 1 MiB')
    else:
        raw_content = spec.get('script_content')
        if not isinstance(raw_content, str) or not raw_content.strip() or '\x00' in raw_content:
            raise PolicyError('script_content must be a non-empty UTF-8 text string without NUL bytes')
        script_content_bytes = raw_content.encode('utf-8')
        if len(script_content_bytes) > 1024 * 1024:
            raise PolicyError('Inline script_content exceeds 1 MiB')
    source_inputs = {str(relative(k)): executor.policy.resolve_input(v) for k, v in inputs.items()}
    plan_inputs, plan_inputs_prov = _resolve_plan_inputs(executor, spec.get('inputs_from_plan'), set(source_inputs))
    all_inputs = {**source_inputs, **plan_inputs}
    if sum(p.stat().st_size for p in all_inputs.values()) > 16 * 1024**3:
        raise PolicyError('Stage larger datasets separately; this plan supports up to 16 GiB of copied inputs')
    seed = uuid.uuid4().hex
    attempt = executor.policy.output('prepared/' + seed + '/.keep').parent
    staged = attempt / 'inputs'
    staged.mkdir(mode=0o700)
    work = attempt / 'work'
    work.mkdir(mode=0o700)
    files = {}

    def copy(source: Path, destination: Path):
        files[str(destination.relative_to(attempt))] = copy_and_digest(source, destination)

    if script is not None:
        copy(script, attempt / 'job-script')
    else:
        dest_script = attempt / 'job-script'
        with dest_script.open('xb') as out_handle:
            out_handle.write(script_content_bytes)
        dest_script.chmod(0o400)
        files['job-script'] = hashlib.sha256(script_content_bytes).hexdigest()
    for dest, source in all_inputs.items():
        copy(source, staged / dest)
    copy(Path(__file__).with_name('job_worker.py'), attempt / 'job-worker.py')
    payload = {'schema': 2, 'task_kind': 'scientific_script', 'scheduler': executor.mode, 'seed': seed,
               'job_name': name + '-' + seed[:10], 'account': executor.account, 'partition': executor.partition,
               'resources': resources, 'interpreter': interpreter, 'arguments': args, 'files': files,
               'outputs': outputs, 'attempt_dir': str(attempt), 'work_dir': str(work),
               'worker_python': executor.python, 'gpu_idle_seconds': gpu_idle_seconds,
               'prepared_inputs': spec.get('prepared_inputs', False)}
    if script_name:
        payload['script_name'] = script_name
    if clean_env:
        payload['clean_env'] = True
    if plan_inputs_prov:
        payload['inputs_from_plan'] = plan_inputs_prov
    if deps is not None:
        payload['dependency_afterok'] = deps
    if after_plan_id is not None:
        payload['after_plan_id'] = after_plan_id
        if after_plan_work_dir is not None:
            payload['after_plan_work_dir'] = after_plan_work_dir
    if array_spec is not None:
        payload['array_spec'] = array_spec
    if qos is not None:
        payload['qos'] = qos
    if sig is not None:
        payload['signal'] = sig
    if requeue:
        payload['requeue'] = True
    if log_checks is not None:
        payload['log_checks'] = log_checks

    launch = attempt / 'launch.json'
    launch.write_text(json.dumps(payload, indent=2) + '\n')
    payload['launch_sha256'] = digest(launch)
    r = resources
    lines = sbatch_directives(
        job_name=payload['job_name'], account=executor.account, partition=executor.partition,
        cpus=r['cpus'], memory_gb=r['memory_gb'], minutes=r['minutes'],
        nodes=r['nodes'], tasks=r['tasks'], constraint=constraint,
        gpus=r['gpus'], gpu_type=gpu_type,
        dependency_afterok=deps, array_spec=array_spec, qos=qos, signal=sig,
        requeue=requeue,
    )
    lines += [
        'set -euo pipefail', 'umask 077',
        'export OMP_NUM_THREADS=' + str(r['cpus']),
    ]
    if after_plan_work_dir is not None:
        lines.append('export COMPBIO_PREV_WORK_DIR=' + shlex.quote(after_plan_work_dir))
    lines += [
        'exec ' + ' '.join(shlex.quote(x) for x in [executor.python, '-B', str(attempt / 'job-worker.py'), str(launch), payload['launch_sha256']]), '',
    ]
    run = attempt / 'run.sbatch'
    run.write_text('\n'.join(lines))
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


def _wait_for_file(path: Path, retry_attempts: int, retry_delay: float) -> bool:
    """Wait with bounded exponential backoff for NFS attribute-cache visibility."""
    attempts = max(1, int(retry_attempts))
    for idx in range(attempts):
        if path.is_file():
            return True
        if idx + 1 < attempts and retry_delay > 0:
            time.sleep(retry_delay * (2 ** idx))
    return path.is_file()


def _check_log_assertions(attempt: Path, job_id: str, log_checks: dict) -> tuple[dict, list[str]]:
    failures: list[str] = []
    combined_parts: list[str] = []
    checked_streams: dict[str, bool] = {}
    for suffix in log_checks['streams']:
        p = attempt / f'slurm-{job_id}.{suffix}'
        if p.is_symlink():
            failures.append(f'Log symlink refused: slurm-{job_id}.{suffix}')
            checked_streams[suffix] = False
            continue
        if p.is_file():
            with p.open('rb') as stream:
                size = p.stat().st_size
                stream.seek(max(0, size - 262144))
                combined_parts.append(stream.read(262144).decode('utf-8', errors='replace'))
            checked_streams[suffix] = True
        else:
            checked_streams[suffix] = False
    corpus = '\n'.join(combined_parts)
    if not any(checked_streams.values()) and log_checks['must_contain']:
        failures.append('Required log stream missing for log_checks')
    for needle in log_checks['must_contain']:
        if needle not in corpus:
            failures.append(f'Log assertion failed (missing): {needle}')
    for forbidden in log_checks['must_not_contain']:
        if forbidden in corpus:
            failures.append(f'Log assertion failed (forbidden match): {forbidden}')
    summary = {
        'status': 'passed' if not failures else 'failed',
        'streams_found': checked_streams,
        'must_contain_count': len(log_checks['must_contain']),
        'must_not_contain_count': len(log_checks['must_not_contain']),
    }
    return summary, failures


def verify(executor, plan_id, *, write_report: bool = True, retry_attempts: int = 3, retry_delay: float = 0.05):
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
    if not _wait_for_file(completion, retry_attempts, retry_delay):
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
            _wait_for_file(telemetry, retry_attempts, retry_delay)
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

    log_check_summary = None
    if payload.get('log_checks'):
        log_check_summary, log_failures = _check_log_assertions(attempt, receipt['job_id'], payload['log_checks'])
        failures.extend(log_failures)

    artifacts = []
    work = Path(payload['work_dir'])
    for spec in payload['outputs']:
        p = work / relative(spec['path'])
        if not p.is_symlink():
            _wait_for_file(p, retry_attempts, retry_delay)
        if p.is_symlink() or not p.resolve().is_relative_to(work) or not p.is_file():
            failures.append('Missing or unsafe output: ' + spec['path'])
            continue
        if p.stat().st_size < spec.get('min_bytes', 1):
            failures.append('Output too small: ' + spec['path'])
            continue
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
        if spec.get('must_contain') or spec.get('must_not_contain'):
            try:
                with p.open('rb') as stream:
                    text = stream.read(4 * 1024**2).decode('utf-8', errors='replace')
                for needle in spec.get('must_contain', ()):
                    if needle not in text:
                        failures.append(f"{spec['path']}: missing required text {needle!r}")
                for forbidden in spec.get('must_not_contain', ()):
                    if forbidden in text:
                        failures.append(f"{spec['path']}: forbidden text found {forbidden!r}")
            except OSError as exc:
                failures.append(spec['path'] + ': ' + str(exc))

    report = {'status': 'passed' if not failures else 'failed', 'plan_id': plan_id, 'job_id': receipt['job_id'],
              'scheduler': executor.mode, 'artifacts': artifacts, 'failures': failures,
              'gpu_monitor': gpu_monitor,
              'scientific_status': 'unestablished', 'scope': 'Native process, output identity and declared checks only; method-specific scientific acceptance remains separate'}
    if log_check_summary is not None:
        report['log_checks'] = log_check_summary
    if write_report:
        executor.policy.create_json('verifications/' + plan_id + '-' + uuid.uuid4().hex + '.json', report)
    return report
