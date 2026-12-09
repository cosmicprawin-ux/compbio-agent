"""Offline release contracts using synthetic data and patched transports."""
from contextlib import redirect_stderr
from email.message import Message
import hashlib
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import Mock, patch

from compbio_agent.backends import BackendError, LocalModel
from compbio_agent.cli import checked_catalog, demo, main, packaged_agent_skills_root, runtime, run_turn
from compbio_agent.policy import PolicyError
from compbio_agent.public_docs import PublicDocs, _PinnedHTTPSConnection


DEMO_LIBRARY = Path(__import__('compbio_agent').__file__).with_name('demo_skills')


def response(portion, content_type=None, status=200):
    body = BytesIO(portion)
    body.status = status
    body.headers = Message()
    if content_type:
        body.headers['Content-Type'] = content_type
    return body


class BackendContracts(unittest.TestCase):
    def test_loopback_only_before_transport(self):
        for invalid in ('https://example.com/v1', 'http://localhost:80/v1', 'http://127.0.0.1:88/v1?secret=1',
                        'http://user@127.0.0.1:80/v1', 'http://127.0.0.1/v1', 'http://127.0.0.1:89/not-v1'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                LocalModel(invalid, 'synthetic')

    def test_structured_calls_and_gemma_runtime_parameters(self):
        backend = LocalModel('http://127.0.0.1:8080/v1', 'synthetic')
        item = {'id': 'tool-1', 'function': {'name': 'read_skill', 'arguments': '{"skill_id":"demo-rmsd"}'}}
        body = json.dumps({'choices': [{'message': {'tool_calls': [item]}, 'finish_reason': 'tool_calls'}]}).encode()
        with patch.object(backend.opener, 'open', return_value=response(body)) as transport:
            result = backend.complete([{'role': 'user', 'content': 'Read the guide'}], tools=[{'demo': True}])
        sent = json.loads(transport.call_args.args[0].data)
        self.assertEqual(sent['chat_template_kwargs'], {'enable_thinking': False})
        self.assertEqual(sent['tool_choice'], 'auto')
        self.assertEqual(result['tool_calls'], [{'id': 'tool-1', 'name': 'read_skill', 'arguments': {'skill_id': 'demo-rmsd'}}])

    def test_unparsed_control_packets_and_malformed_arguments_rejected(self):
        backend = LocalModel('http://127.0.0.1:8080/v1', 'synthetic')
        malformed = {'tool_calls': [{'id': 'one', 'function': {'name': 'read_skill', 'arguments': '"not an object"'}}]}
        for message in ({'content': '<|tool_call>unexpected'}, malformed):
            body = json.dumps({'choices': [{'message': message, 'finish_reason': 'stop'}]}).encode()
            with patch.object(backend.opener, 'open', return_value=response(body)), self.assertRaises(BackendError):
                backend.complete([])


class BrowseContracts(unittest.TestCase):
    url = 'https://docs.example.org/guide'

    def test_unlisted_and_nonpublic_never_connect(self):
        docs = PublicDocs([self.url])
        with patch('socket.getaddrinfo') as resolve:
            with self.assertRaisesRegex(PolicyError, 'allowlist'):
                docs.read('https://docs.example.org/other')
            with self.assertRaises(PolicyError):
                docs.read(self.url + '?private=value')
            resolve.assert_not_called()
        for address in ('127.0.0.1', '224.0.0.1', '169.254.1.1', '::ffff:127.0.0.1'):
            with self.subTest(address=address), patch('socket.getaddrinfo', return_value=[(0, 0, 0, '', (address, 443))]), \
                    patch('compbio_agent.public_docs._PinnedHTTPSConnection') as connect:
                with self.assertRaisesRegex(PolicyError, 'non-public'):
                    docs.read(self.url)
                connect.assert_not_called()

    def test_tls_keeps_hostname_and_pins_tcp_peer(self):
        conn = _PinnedHTTPSConnection('docs.example.org', '8.8.8.8')
        self.assertEqual(conn.host, 'docs.example.org')
        with patch('socket.create_connection') as tcp:
            conn._create_connection((conn.host, 443), 15, None)
            tcp.assert_called_once_with(('8.8.8.8', 443), 15, None)

    def test_extraction_and_redirect_stop(self):
        html = b'<p>Visible text</p><script>hidden code</script>'
        with patch('socket.getaddrinfo', return_value=[(socket.AF_INET, socket.SOCK_STREAM, 0, '', ('8.8.8.8', 443))]), \
                patch('compbio_agent.public_docs._PinnedHTTPSConnection') as connect:
            connection = connect.return_value
            connection.getresponse.return_value = response(html, 'text/html')
            read = PublicDocs([self.url]).read(self.url)
            connect.assert_called_once_with('docs.example.org', '8.8.8.8')
            connection.request.assert_called_once()
            self.assertEqual(connection.request.call_args.args, ('GET', '/guide'))
            self.assertEqual(read['text'], 'Visible text')
            self.assertEqual(read['sha256'], hashlib.sha256(html).hexdigest())
            connection.getresponse.return_value = response(b'', 'text/plain', status=302)
            with self.assertRaisesRegex(PolicyError, 'redirects'):
                PublicDocs([self.url]).read(self.url)


class ReleaseContracts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.config = {'skills_root': str(DEMO_LIBRARY), 'run_root': './run',
                       'skills_catalog_sha256': hashlib.sha256((DEMO_LIBRARY / 'catalog.json').read_bytes()).hexdigest()}

    def test_demo_returns_native_readback_resume_and_mock_approval(self):
        result = demo(self.root)
        self.assertEqual(result['skills'], ['demo-rmsd'])
        self.assertTrue(result['native_tool_readback'])
        self.assertEqual(result['turns'], 2)
        self.assertEqual(result['operator_approval'], 'submitted')
        self.assertEqual(result['repeat_approval'], 'reused-submission')
        self.assertEqual(result['artifact_validation'], 'missing-output')

    def test_approval_readback_model_cannot_submit_and_session_isolation(self):
        first = runtime(self.config, 'first', self.root)
        self.assertNotIn('submit_prepared_job', first.tools)
        a = first.scheduler.prepare(job_name='a')['plan_id']
        b = first.scheduler.prepare(job_name='b')['plan_id']
        first.model = Mock()
        result = run_turn(first, 'Please submit that job.')
        self.assertIn(a, result['response'])
        self.assertIn(b, result['response'])
        self.assertEqual(result['model_calls'], 0)
        first.model.complete.assert_not_called()
        second = runtime(self.config, 'second', self.root, approval=a)
        with self.assertRaisesRegex(PolicyError, 'not found'):
            second.scheduler.submit(a)
        self.assertFalse(list(first.policy.output('submissions/.index').parent.glob('*.json')))

    def test_native_slurm_requires_enable_and_site_profile(self):
        native = {'profile': 'slurm', 'scheduler': 'slurm', 'enable_real_submission': False}
        with self.assertRaisesRegex(PolicyError, 'does not permit'):
            runtime(self.config | {'site': native}, 'no-submit', self.root, approval='a' * 64)
        with self.assertRaisesRegex(ValueError, 'requires'):
            runtime(self.config | {'site': native | {'profile': 'none'}}, 'off', self.root)

    def test_public_browsing_is_opt_in(self):
        current = runtime(self.config, 'plain', self.root)
        self.assertNotIn('read_public_doc', current.tools)
        configured = self.config | {'public_docs': {'enabled': True, 'urls': ['https://docs.example.org/guide']}}
        current = runtime(configured, 'docs', self.root)
        with patch('socket.getaddrinfo') as network:
            self.assertEqual(current.tools['list_public_docs']()['urls'], ['https://docs.example.org/guide'])
            network.assert_not_called()

    def test_catalog_entrypoint_hash_and_palmetto_scope(self):
        folder = self.root / 'agent'
        pin = write_catalog(folder, [('palmetto-synthetic', 'palmetto', 'guide.md', 'palmetto synthetic guide')])
        cfg = self.config | {'agent_skills_root': str(folder), 'agent_skills_catalog_sha256': pin}
        no_site = runtime(cfg, 'generic', self.root)
        self.assertNotIn('palmetto-synthetic', {item['id'] for item in no_site.catalog.search('palmetto synthetic')})
        with self.assertRaisesRegex(ValueError, 'Palmetto profile'):
            no_site.tools['read_skill']('palmetto-synthetic')
        site = runtime(cfg | {'site': {'profile': 'palmetto'}}, 'site', self.root)
        first = site.tools['read_skill']('palmetto-synthetic')
        self.assertEqual(first['sha256'], hashlib.sha256(b'palmetto synthetic guide').hexdigest())
        self.assertEqual(first['catalog'], 'agent')
        (folder / 'guide.md').write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'integrity mismatch'):
            site.tools['read_skill']('palmetto-synthetic')

    @unittest.skipUnless(os.environ.get('COMPBIO_TEST_SKILLS'), 'paired CompBio Skills checkout not selected')
    def test_real_companion_catalog_retrieval(self):
        catalog = checked_catalog(Path(os.environ['COMPBIO_TEST_SKILLS']), include_site=True)
        report = catalog.verify()
        self.assertTrue(report['ok'])
        self.assertEqual(report['catalogs']['scientific']['verified'], 372)
        self.assertEqual(report['catalogs']['agent']['verified'], 97)
        continuation = catalog.load('gromacs-continuation')
        self.assertEqual(continuation['catalog'], 'scientific')
        self.assertEqual(continuation['source_path'],
                         'skills/molecular-dynamics/02-run-or-resume/gromacs-continuation/SKILL.md')
        science_paths = [entry['path'] for entry in catalog.entries.values()
                         if entry['catalog'] == 'scientific']
        self.assertTrue(all(path.startswith('skills/') for path in science_paths))
        passages = catalog.evidence('GROMACS checkpoint continuation', limit=4)
        self.assertTrue(any(item['skill_id'] == 'gromacs-continuation'
                            and item['source_path'] == continuation['source_path'] for item in passages))
        self.assertEqual(catalog.load('scientific-job-lifecycle')['catalog'], 'agent')
        self.assertEqual(catalog.load('palmetto-slurm-jobs')['catalog'], 'agent')
        cases = {'MBAR overlap uncertainty and u_kn reduced potentials': 'free-energy-bar-audit',
                 'GROMACS continuation from a checkpoint': 'gromacs-continuation',
                 'Bulk RNA-seq differential expression': 'bulk-rnaseq-differential-expression'}
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertIn(expected, {item['id'] for item in catalog.search(query, limit=4)})



def write_catalog(root, definitions):
    root.mkdir()
    entries = []
    for name, layer, filename, body in definitions:
        skill = root / filename
        skill.parent.mkdir(exist_ok=True, parents=True)
        skill.write_text(body, encoding='utf-8')
        entries.append({'id': name, 'layer': layer, 'path': filename, 'description': body,
                        'sha256': hashlib.sha256(body.encode()).hexdigest()})
    index = json.dumps({'schema': 1, 'entries': entries}).encode()
    (root / 'catalog.json').write_bytes(index)
    return hashlib.sha256(index).hexdigest()


class PairedCatalogContracts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.science = self.root / 'science'
        self.agent = self.root / 'agent'
        self.science_pin = write_catalog(self.science, [
            ('science-guide', 'scientific', 'shared/example.md', 'Scope review for MD trajectories.')])
        self.agent_pin = write_catalog(self.agent, [
            ('execution-guide', 'execution', 'shared/example.md', 'Scope review for job receipts.'),
            ('palmetto-guide', 'palmetto', 'palmetto.md', 'Scope review for Palmetto jobs.')])

    def checked(self, **options):
        return checked_catalog(self.science, self.science_pin, agent_root=self.agent,
                               agent_expected=self.agent_pin, **options)

    def test_joint_retrieval_resolves_and_labels_each_owner(self):
        catalog = self.checked()
        rows = catalog.search('scope review', limit=6)
        self.assertEqual({row['id']: row['catalog'] for row in rows},
                         {'science-guide': 'scientific', 'execution-guide': 'agent'})
        self.assertIn('trajectories', catalog.load('science-guide')['text'])
        self.assertIn('receipts', catalog.load('execution-guide')['text'])
        passages = catalog.evidence('scope review', limit=6)
        self.assertEqual({item['catalog'] for item in passages}, {'scientific', 'agent'})
        self.assertTrue(all(item['source_path'] == 'shared/example.md' for item in passages))
        report = catalog.verify()
        self.assertTrue(report['ok'])
        self.assertEqual(report['catalogs']['scientific'], {'sha256': self.science_pin, 'total': 1, 'verified': 1})
        self.assertEqual(report['catalogs']['agent'], {'sha256': self.agent_pin, 'total': 2, 'verified': 2})
        self.assertIn('palmetto-guide', {item['id'] for item in self.checked(include_site=True).search('scope review')})

    def test_tampered_catalog_pins_fail_independently_and_custom_pin_required(self):
        with self.assertRaisesRegex(ValueError, r'mismatch \(scientific\)'):
            checked_catalog(self.science, 'a' * 64, agent_root=self.agent, agent_expected=self.agent_pin)
        with self.assertRaisesRegex(ValueError, r'mismatch \(agent\)'):
            checked_catalog(self.science, self.science_pin, agent_root=self.agent, agent_expected='a' * 64)
        with self.assertRaisesRegex(ValueError, 'requires its catalog SHA-256'):
            checked_catalog(self.science, self.science_pin, agent_root=self.agent)

    def test_default_scientific_pin_rejects_other_catalog_before_runtime_effects(self):
        run_root = self.root / 'untouched-run'
        config = {'skills_root': str(self.science), 'run_root': str(run_root)}
        with self.assertRaisesRegex(ValueError, r'mismatch \(scientific\)'):
            runtime(config, 'bad-pin', self.root)
        self.assertFalse(run_root.exists())
        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as failure:
            main(['verify-skills', '--skills-root', str(self.science)])
        self.assertEqual(failure.exception.code, 2)
        self.assertIn('mismatch (scientific)', stderr.getvalue())

    def test_agent_pin_cannot_change_bundled_catalog_before_runtime_effects(self):
        run_root = self.root / 'untouched-run'
        config = {'skills_root': str(self.science), 'skills_catalog_sha256': self.science_pin,
                  'agent_skills_catalog_sha256': self.agent_pin, 'run_root': str(run_root)}
        with self.assertRaisesRegex(ValueError, 'requires a custom Agent skill root'):
            runtime(config, 'bad-pin', self.root)
        self.assertFalse(run_root.exists())
        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as failure:
            main(['verify-skills', '--skills-root', str(self.science), '--sha256', self.science_pin,
                  '--agent-sha256', self.agent_pin])
        self.assertEqual(failure.exception.code, 2)
        self.assertIn('requires a custom Agent skill root', stderr.getvalue())

    def test_explicit_alias_of_bundled_agent_still_requires_compiled_pin(self):
        alias = self.root / 'bundled-alias'
        alias.symlink_to(packaged_agent_skills_root(), target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'bundled Agent catalog requires its compiled SHA-256'):
            checked_catalog(self.science, self.science_pin, agent_root=alias, agent_expected=self.agent_pin)

    def test_source_checkout_fallback_is_not_used_for_installed_package(self):
        checkout = self.root / 'checkout'
        checkout.mkdir()
        write_catalog(checkout / 'skills', [('execution-fixture', 'execution', 'fixture.md', 'fixture')])
        (checkout / 'pyproject.toml').write_text('[build-system]\n')
        source = checkout / 'src' / 'compbio_agent' / 'cli.py'
        with patch('compbio_agent.cli.__file__', str(source)):
            self.assertEqual(packaged_agent_skills_root(), checkout.resolve() / 'skills')
        installed = checkout / 'site-packages' / 'compbio_agent' / 'cli.py'
        with patch('compbio_agent.cli.__file__', str(installed)), self.assertRaisesRegex(ValueError, 'Bundled Agent skill catalog is missing'):
            packaged_agent_skills_root()

    def test_duplicate_ids_and_incorrect_layer_rejected_across_catalogs(self):
        duplicate = self.root / 'duplicate'
        pin = write_catalog(duplicate, [('science-guide', 'execution', 'draft.md', 'Duplicate name')])
        with self.assertRaisesRegex(ValueError, 'Duplicate skill ID'):
            checked_catalog(self.science, self.science_pin, agent_root=duplicate, agent_expected=pin)
        wrong = self.root / 'wrong'
        pin = write_catalog(wrong, [('wrong-layer', 'scientific', 'draft.md', 'Wrong layer')])
        with self.assertRaisesRegex(ValueError, 'outside the agent catalog'):
            checked_catalog(self.science, self.science_pin, agent_root=wrong, agent_expected=pin)

    def test_paths_cannot_resolve_through_the_other_catalog(self):
        index = self.agent / 'catalog.json'
        data = json.loads(index.read_text())
        data['entries'][0]['path'] = '../science/shared/example.md'
        index.write_text(json.dumps(data))
        pin = hashlib.sha256(index.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, 'path traversal'):
            checked_catalog(self.science, self.science_pin, agent_root=self.agent, agent_expected=pin)
        data['entries'][0]['path'] = 'alias.md'
        (self.agent / 'alias.md').symlink_to(self.science / 'shared/example.md')
        index.write_text(json.dumps(data))
        pin = hashlib.sha256(index.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, 'escapes skills root'):
            checked_catalog(self.science, self.science_pin, agent_root=self.agent, agent_expected=pin)

    def test_mutated_entrypoint_is_reported_under_its_owner(self):
        catalog = self.checked()
        (self.agent / 'shared/example.md').write_text('changed')
        report = catalog.verify()
        self.assertFalse(report['ok'])
        self.assertEqual(report['catalogs']['scientific']['verified'], 1)
        self.assertEqual(report['catalogs']['agent']['verified'], 1)
        self.assertEqual(report['failures'][0]['catalog'], 'agent')


if __name__ == '__main__':
    unittest.main()
