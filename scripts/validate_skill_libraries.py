#!/usr/bin/env python3
"""Validate the scientific/operational ownership boundary without network access."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

FORBIDDEN_SECRET_KEYS = ('license_key', 'api_key', 'token', 'secret', 'password', 'key_modeller')
UNOFFICIAL_MIRROR_RE = re.compile(
    r'(?:https?://(?:www\.)?(?:mega\.nz|drive\.google\.com|dropbox\.com|mediafire\.com|'
    r'1fichier\.com|anonfiles\.com|pan\.baidu\.com)|magnet:\?)',
    re.I,
)
YAML_SECRET_KEY_RE = re.compile(
    r'^\s*(?:-\s*)?[\'"]?(?:[A-Za-z0-9_-]*(?:license_key|licensekey|api_key|apikey|key_modeller|modeller_key)[A-Za-z0-9_-]*|'
    r'(?:[A-Za-z0-9]+[_-])*(?:token|secret|password|passwd)(?:[_-][A-Za-z0-9]+)*)[\'"]?\s*:',
    re.I | re.M,
)


def _is_forbidden_key(key: str) -> bool:
    norm = str(key).strip().lower().replace('-', '_')
    if norm in FORBIDDEN_SECRET_KEYS:
        return True
    if any(
        compound in norm
        for compound in ('license_key', 'licensekey', 'api_key', 'apikey', 'key_modeller', 'modeller_key')
    ):
        return True
    parts = set(norm.split('_'))
    return bool(parts & {'token', 'secret', 'password', 'passwd'})


def _check_json_secret_keys(obj, rel_path: str, errors: list[str], key_path: str = '') -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            loc = f'{key_path}.{k}' if key_path else str(k)
            if _is_forbidden_key(str(k)):
                errors.append(f'Forbidden credential/license-key field in {rel_path}: {loc}')
            _check_json_secret_keys(v, rel_path, errors, loc)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_json_secret_keys(item, rel_path, errors, f'{key_path}[{idx}]')


def check_repo_compliance(agent: Path) -> list[str]:
    """Reject credential/license-key config fields and unofficial weight mirrors."""
    errors: list[str] = []
    # 1. JSON configs/inventories under examples/ and repo root
    json_targets = list((agent / 'examples').rglob('*.json')) if (agent / 'examples').is_dir() else []
    json_targets.extend(p for p in agent.glob('environments*.json') if p.is_file())
    for jpath in json_targets:
        try:
            payload = json.loads(jpath.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            errors.append(f'Unreadable JSON in compliance check ({jpath.relative_to(agent)}): {exc}')
            continue
        _check_json_secret_keys(payload, str(jpath.relative_to(agent)), errors)

    # 2. YAML templates under examples/
    if (agent / 'examples').is_dir():
        for ext in ('*.yml', '*.yaml'):
            for ypath in (agent / 'examples').rglob(ext):
                text = ypath.read_text(encoding='utf-8', errors='replace')
                if YAML_SECRET_KEY_RE.search(text):
                    errors.append(f'Forbidden credential/license-key field in {ypath.relative_to(agent)}')

    # 3. Unofficial weight mirrors across skills, examples, docs, README, and WORKFLOWS
    scan_dirs = [agent / d for d in ('skills', 'examples', 'docs') if (agent / d).is_dir()]
    scan_files = [agent / name for name in ('README.md', 'WORKFLOWS.md') if (agent / name).is_file()]
    for folder in scan_dirs:
        for fpath in folder.rglob('*'):
            if fpath.is_file() and fpath.suffix in {'.md', '.json', '.yml', '.yaml', '.sh', '.sbatch'}:
                scan_files.append(fpath)
    for fpath in scan_files:
        text = fpath.read_text(encoding='utf-8', errors='replace')
        match = UNOFFICIAL_MIRROR_RE.search(text)
        if match:
            errors.append(f'Unofficial weight/software mirror URL in {fpath.relative_to(agent)}: {match.group(0)}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scientific-root', type=Path, required=True)
    args = parser.parse_args()
    scientific = args.scientific_root.resolve(strict=True)
    agent = Path(__file__).resolve().parents[1]
    operations = agent / 'skills'
    subprocess.run([sys.executable, str(scientific / 'scripts/validate_library.py')], check=True)
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('library_checks', scientific / 'scripts/validate_library.py')
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    errors = []
    catalogs = {}
    all_entries = {}
    for name, root, layers in [('scientific', scientific, {'scientific'}),
                               ('operations', operations, {'execution', 'palmetto'})]:
        data = json.loads((root / 'catalog.json').read_text())
        rows = data['entries']
        entries = {row['id']: row for row in rows}
        catalogs[name] = entries
        expected_counts = {'entries': len(rows), 'layers': dict(Counter(row['layer'] for row in rows))}
        if data['counts'] != expected_counts or len(entries) != len(rows):
            errors.append(f'{name}: invalid counts or duplicate IDs')
        for row in rows:
            relative = Path(row['path'])
            path = (root / relative).resolve()
            if row['layer'] not in layers or relative.is_absolute() or '..' in relative.parts or not path.is_relative_to(root):
                errors.append(f'{name}: invalid ownership/path for {row["id"]}')
                continue
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
                errors.append(f'{name}: missing or changed entrypoint {row["id"]}')
            if row['id'] in all_entries:
                errors.append(f'Duplicate cross-repository ID: {row["id"]}')
            all_entries[row['id']] = row
        for filename, key, identity in [('navigation/skills.json', 'skills', 'id'),
                                         ('navigation/qualification.json', 'entries', 'id'),
                                         ('citations/skills.json', 'skills', 'skill_id'),
                                         ('citations/refinement-review.json', 'entries', 'id')]:
            indexed = json.loads((root / filename).read_text())[key]
            if len(indexed) != len(entries) or {r[identity] for r in indexed} != set(entries):
                errors.append(f'{name}: catalog membership mismatch in {filename}')
            for row in indexed:
                if 'path' in row and row['path'] != entries[row[identity]]['path']:
                    errors.append(f'{name}: stale path for {row[identity]}')
        sources = {s['id'] for s in json.loads((root / 'citations/sources.json').read_text())['sources']}
        for row in json.loads((root / 'citations/skills.json').read_text())['skills']:
            if not set(row['source_ids']).issubset(sources) or not (root / row['citation_file']).is_file():
                errors.append(f'{name}: incomplete citations for {row["skill_id"]}')
        for row in json.loads((root / 'navigation/references.json').read_text())['entries']:
            path = root / row['path']
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
                errors.append(f'{name}: missing or changed guide {row["path"]}')
            if not (set(row['skill_ids']) | set(row['indirect_skill_ids'])).issubset(entries):
                errors.append(f'{name}: guide links to a foreign skill ID')
        tree_links = helpers.markdown_links((root / 'TREE.md').read_text())
        if Counter(link for link in tree_links if link.endswith('/SKILL.md')) != Counter(e['path'] for e in rows):
            errors.append(f'{name}: tree does not list every owned skill exactly once')
    for workflow in json.loads((operations / 'navigation/workflows.json').read_text())['workflows']:
        members = set()
        for layer in ('scientific', 'execution', 'palmetto'):
            for skill_id in workflow[layer + '_skill_ids']:
                if skill_id not in all_entries or all_entries[skill_id]['layer'] != layer:
                    errors.append(f'Workflow {workflow["id"]}: unknown or wrong-layer skill {skill_id}')
                members.add(skill_id)
        if any(not set(branch['skill_ids']).issubset(members) for branch in workflow['branches']):
            errors.append(f'Workflow {workflow["id"]}: branch outside declared members')
    disk_scientific = {p for p in scientific.rglob('SKILL.md') if '.git' not in p.parts}
    if len(disk_scientific) != len(catalogs['scientific']) or (scientific / 'execution').exists() or (scientific / 'sites').exists():
        errors.append('Scientific repository contains non-scientific skill packages')
    disk_operations = {p.resolve() for folder in ('execution', 'sites') for p in (operations / folder).rglob('SKILL.md')}
    if disk_operations != {(operations / e['path']).resolve() for e in catalogs['operations'].values()}:
        errors.append('Operational skill files and catalog entries differ')
    link_count = 0
    github_roots = {}
    for repo in (scientific, agent):
        if not (repo / '.git').exists():
            continue
        try:
            origin = subprocess.check_output(
                ['git', '-C', str(repo), 'remote', 'get-url', 'origin'],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            continue
        if origin:
            github_roots[urlsplit(origin.removesuffix('.git')).path + '/blob/main/'] = repo
    for repo in (scientific, agent):
        for path in repo.rglob('*.md'):
            if any(part in {'.git', '.venv', 'build', 'dist'} or part.endswith('.egg-info') for part in path.relative_to(repo).parts):
                continue
            body = helpers.MARKDOWN_FENCES.sub('', path.read_text())
            for link in helpers.markdown_links(body):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    target = None
                    if url.netloc == 'github.com':
                        for prefix, root in github_roots.items():
                            if url.path.startswith(prefix):
                                target = root / unquote(url.path[len(prefix):])
                                break
                    if target is None:
                        continue
                else:
                    target = (path.parent / unquote(url.path)).resolve() if url.path else path
                    if not target.is_relative_to(repo):
                        errors.append(f'Out-of-repository relative link: {path.relative_to(repo)}: {link}')
                        continue
                link_count += 1
                if not target.exists():
                    errors.append(f'Missing link: {path.relative_to(repo)}: {link}')
                elif url.fragment and target.suffix == '.md':
                    if unquote(url.fragment) not in helpers.markdown_anchors(helpers.MARKDOWN_FENCES.sub('', target.read_text())):
                        errors.append(f'Missing anchor: {path.relative_to(repo)}: {link}')
    errors.extend(check_repo_compliance(agent))
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'Validated {len(catalogs["scientific"])} scientific skills and {len(catalogs["operations"])} operational skills, with {link_count} documentation links across both repositories.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
