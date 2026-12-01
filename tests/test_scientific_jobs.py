"""Scientific submission contracts without allocating cluster resources."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from compbio_agent.policy import Policy, PolicyError
from compbio_agent.scheduler import SlurmExecutor, MockScheduler
from compbio_agent.scientific_jobs import digest
from compbio_agent.job_worker import activity

class NativeRunner:
    def __init__(self): self.calls=[]
    def __call__(self,args,**kw):
        self.calls.append((args,kw));return subprocess.CompletedProcess(args,0,'12345\n','')

class ScientificJobs(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.inputs=self.root/'source';self.inputs.mkdir()
        (self.inputs/'analysis.py').write_text("print('science')\n")
        (self.inputs/'input.csv').write_text('x,y\n1,2\n')
        self.policy=Policy(self.root/'runs',(self.inputs,),frozenset({'inspect','prepare','submit','status'}))
        self.runner=NativeRunner();self.executor=SlurmExecutor(self.policy,'account','work',runner=self.runner)
        self.spec={'schema':1,'script':str(self.inputs/'analysis.py'),'interpreter':'/usr/bin/python3',
                   'inputs':{'data.csv':str(self.inputs/'input.csv')},'resources':{'cpus':2,'memory_gb':4,'minutes':8},
                   'outputs':[{'path':'result.json','format':'json','checks':[{'field':'energy','op':'lt','value':0}]}]}
    def plan(self): return self.executor.prepare_scientific(self.spec)
    def complete(self,plan,result={'energy':-1},code=0,job='12345'):
        payload=plan['plan'];p=Path(payload['attempt_dir']);work=Path(payload['work_dir'])
        (work/'result.json').write_text(json.dumps(result))
        (p/'completion.json').write_text(json.dumps({'seed':payload['seed'],'job_id':job,'scheduler':'slurm',
                   'launch_sha256':payload['launch_sha256'],'exit_code':code,'termination_reason':'process-exit'}))
    def submit(self,plan):
        self.policy.authorized_plan_ids=frozenset({plan['plan_id']})
        return self.executor.submit(plan['plan_id'])
    def test_real_script_plan_preserves_inputs_and_resources(self):
        plan=self.plan();p=plan['plan'];self.assertEqual(p['task_kind'],'scientific_script')
        self.assertEqual(p['resources']['cpus'],2)
        self.assertEqual((Path(p['attempt_dir'])/'inputs/data.csv').read_bytes(),(self.inputs/'input.csv').read_bytes())
        self.assertIn('--mem=4G',Path(p['script_path']).read_text())
        with self.assertRaises(PolicyError):self.executor.submit(plan['plan_id'])
        with patch.dict(os.environ,{'SBATCH_MEM_PER_NODE':'999G'}):self.submit(plan)
        self.assertNotIn('SBATCH_MEM_PER_NODE',self.runner.calls[0][1]['env'])
        self.assertEqual(self.executor.submit(plan['plan_id'])['status'],'reused-submission')
        self.assertEqual(len(self.runner.calls),1)
    def test_changed_staged_input_or_worker_rejected_before_sbatch(self):
        for name in ('inputs/data.csv','job-script','job-worker.py','launch.json'):
            with self.subTest(name=name):
                plan=self.plan();p=Path(plan['plan']['attempt_dir'])/name;p.chmod(0o600);p.write_text('changed')
                with self.assertRaises(PolicyError):self.submit(plan)
        self.assertEqual(self.runner.calls,[])
    def test_original_input_change_does_not_mutate_staged_copy(self):
        plan=self.plan();(self.inputs/'input.csv').write_text('later version')
        self.submit(plan);self.assertEqual(len(self.runner.calls),1)
    def test_traversal_outside_input_and_bad_resources_rejected(self):
        bad=[{'inputs':{'../escape':str(self.inputs/'input.csv')}},
             {'script':str(self.root/'unapproved.py')}, {'resources':{'cpus':True}},
             {'resources':{'gpus':1}}, {'resources':{'nodes':2}},
             {'outputs':[{'path':'../escape'}]}, {'resources':{'misspelt_memory':4}}, {'resources':{'constraint':'cpu\n#SBATCH --mem=999G'}}]
        (self.root/'unapproved.py').write_text('x')
        for update in bad:
            with self.subTest(update=update),self.assertRaises((PolicyError,ValueError)):
                self.executor.prepare_scientific(self.spec|update)
        self.assertEqual(self.runner.calls,[])
    def test_native_completion_and_output_checks(self):
        plan=self.plan();self.submit(plan);self.assertEqual(self.executor.verify(plan['plan_id'])['status'],'missing-output')
        self.complete(plan);self.assertEqual(self.executor.verify(plan['plan_id'])['status'],'passed')
        self.complete(plan,{'energy':5});self.assertEqual(self.executor.verify(plan['plan_id'])['status'],'failed')
        self.complete(plan,{'energy':float('nan')});self.assertEqual(self.executor.verify(plan['plan_id'])['status'],'failed')
        self.complete(plan,code=1);self.assertEqual(self.executor.verify(plan['plan_id'])['status'],'failed')
        self.complete(plan,job='999')
        with self.assertRaises(PolicyError):self.executor.verify(plan['plan_id'])
    def test_idle_termination_cannot_pass_even_if_child_exits_zero(self):
        plan=self.plan();self.submit(plan);self.complete(plan)
        path=Path(plan['plan']['attempt_dir'])/'completion.json'
        receipt=json.loads(path.read_text());receipt['termination_reason']='owned-gpu-idle-limit'
        path.write_text(json.dumps(receipt))
        self.assertEqual(self.executor.verify(plan['plan_id'])['status'],'failed')

    def test_output_symlink_is_not_accepted(self):
        plan=self.plan();self.submit(plan);self.complete(plan)
        p=Path(plan['plan']['work_dir'])/'result.json';p.unlink();p.symlink_to(self.inputs/'input.csv')
        self.assertEqual(self.executor.verify(plan['plan_id'])['status'],'failed')
    def test_chat_tool_prepares_the_same_native_spec_and_never_submits(self):
        from compbio_agent.tools import make_tools
        path = self.inputs/'job.json';path.write_text(json.dumps(self.spec))
        tools = make_tools(self.policy, None, self.executor)
        plan = tools['prepare_job'](spec_path=str(path))
        self.assertEqual(plan['plan']['task_kind'], 'scientific_script')
        inline = tools['prepare_job'](spec_json=json.dumps(self.spec))
        self.assertEqual(inline['plan']['task_kind'], 'scientific_script')
        self.assertNotIn('submit_prepared_job', tools)
        self.assertEqual(self.runner.calls, [])

    def test_scientific_job_cannot_report_mock_submission(self):
        scheduler = SlurmExecutor(self.policy, 'account', 'work', runner=MockScheduler())
        with self.assertRaisesRegex(PolicyError, 'native Slurm'):
            scheduler.prepare_scientific(self.spec)

    def test_gpu_plan_has_watchdog_and_explicit_resources(self):
        self.spec.update(prepared_inputs=True,resources={'gpus':1,'gpu_type':'a100','cpus':4,'memory_gb':32,'minutes':10,'constraint':'cpu_gen_icelake'})
        plan=self.plan();self.assertIn('--gpus=a100:1',Path(plan['plan']['script_path']).read_text())
        self.assertEqual(plan['plan']['gpu_idle_seconds'],1200)
        self.assertIn('--constraint=cpu_gen_icelake',Path(plan['plan']['script_path']).read_text())
    def test_gpu_telemetry_ignores_other_processes_and_missing_data(self):
        with patch('compbio_agent.job_worker.subprocess.run',return_value=subprocess.CompletedProcess([],0,'0 123 C 99 0\n','')),patch('os.getpgid',return_value=555):
            self.assertIsNone(activity(222))
        with patch('compbio_agent.job_worker.subprocess.run',return_value=subprocess.CompletedProcess([],0,'0 123 C 8 0\n','')),patch('os.getpgid',return_value=222):
            self.assertIs(activity(222),True)
        with patch('compbio_agent.job_worker.subprocess.run',return_value=subprocess.CompletedProcess([],0,'0 123 C 0 0\n','')),patch('os.getpgid',return_value=222):
            self.assertIs(activity(222),False)
        with patch('compbio_agent.job_worker.subprocess.run',side_effect=OSError()):
            self.assertIsNone(activity(222))
    def test_gpu_verification_requires_actual_owned_process_work(self):
        self.spec.update(prepared_inputs=True, resources={'gpus':1,'gpu_type':'a100'})
        plan=self.plan();self.submit(plan);self.complete(plan)
        telemetry=Path(plan['plan']['attempt_dir'])/'gpu-activity.jsonl'
        telemetry.write_text(json.dumps({'owned_gpu_work':None})+'\n')
        report=self.executor.verify(plan['plan_id'])
        self.assertEqual(report['status'],'failed')
        self.assertEqual(report['gpu_monitor']['status'],'unconfirmed')
        telemetry.write_text(json.dumps({'owned_gpu_work':True})+'\n')
        report=self.executor.verify(plan['plan_id'])
        self.assertEqual(report['status'],'passed')
        self.assertEqual(report['gpu_monitor']['samples']['active'],1)

    def run_worker_control(self, sample):
        from compbio_agent import job_worker
        attempt=self.root/'control';attempt.mkdir()
        (attempt/'work').mkdir()
        launch=attempt/'launch.json'
        launch.write_text(json.dumps({'attempt_dir':str(attempt),'files':{},'scheduler':'slurm',
             'resources':{'gpus':1,'cpus':1},'interpreter':'/not-executed', 'arguments':[],
             'gpu_idle_seconds':1200,'seed':'offline-control'}))
        class Child:
            pid=98765
            done=False
            def poll(self): return 0 if self.done else None
            def wait(self, timeout=None): self.done=True;return 0
        with patch.dict(os.environ,{'SLURM_JOB_ID':'123'}), \
             patch('sys.argv',['job-worker',str(launch),digest(launch)]), \
             patch('compbio_agent.job_worker.subprocess.Popen',return_value=Child()), \
             patch('compbio_agent.job_worker.signal.signal'), \
             patch('compbio_agent.job_worker.activity',return_value=sample), \
             patch('compbio_agent.job_worker.time.monotonic',side_effect=[0,1201]), \
             patch('compbio_agent.job_worker.os.killpg') as kill:
            code=job_worker.main()
        return code,kill,json.loads((attempt/'completion.json').read_text())

    def test_idle_control_stops_only_the_owned_group(self):
        code,kill,receipt=self.run_worker_control(False)
        self.assertEqual(code,124)
        self.assertEqual(kill.call_args.args[0],98765)
        self.assertEqual(receipt['termination_reason'],'owned-gpu-idle-limit')

    def test_unknown_gpu_telemetry_does_not_trigger_idle_stop(self):
        code,kill,receipt=self.run_worker_control(None)
        self.assertEqual(code,0)
        kill.assert_not_called()
        self.assertEqual(receipt['termination_reason'],'process-exit')

    def test_unknown_submission_is_not_repeated(self):
        plan=self.plan();self.policy.authorized_plan_ids=frozenset({plan['plan_id']})
        def timeout(*args,**kw):raise subprocess.TimeoutExpired('sbatch',30)
        self.executor.runner=timeout
        self.assertEqual(self.executor.submit(plan['plan_id'])['status'],'submission-unknown')
        self.assertEqual(self.executor.submit(plan['plan_id'])['status'],'reconciliation-required')
    def test_log_readback_requires_plan_receipt(self):
        plan=self.plan();self.submit(plan)
        p=Path(plan['plan']['attempt_dir'])/'slurm-12345.out';p.write_text('native engine log')
        self.assertEqual(self.executor.logs(plan['plan_id'])['logs']['out'],'native engine log')

if __name__=='__main__':unittest.main()
