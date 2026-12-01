
"""Original bounded deterministic checks; no scientific/model-performance claim."""
import subprocess, tempfile, unittest
from pathlib import Path
from compbio_agent.policy import Policy,PolicyError
from compbio_agent.scheduler import SlurmExecutor

class Runner:
    def __init__(self,unknown=False):self.calls=[];self.unknown=unknown
    def __call__(self,args,**kwargs):
        self.calls.append(args)
        if self.unknown:raise subprocess.TimeoutExpired(args,1)
        return subprocess.CompletedProcess(args,0,"12345\n","")

class OperationalContracts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.p=Policy(self.root,(self.root,),frozenset({"inspect","prepare","status","submit"}))
    def test_submit_requires_exact_plan_authorization(self):
        runner=Runner();e=SlurmExecutor(self.p,"test_account","test_partition",runner=runner)
        plan=e.prepare()
        with self.assertRaises(PolicyError):e.submit(plan["plan_id"])
        self.assertEqual(runner.calls,[])
        self.assertTrue(Path(plan["plan"]["script_path"]).is_file())
    def test_seal_and_idempotence(self):
        runner=Runner();e=SlurmExecutor(self.p,"test_account","test_partition",runner=runner)
        plan=e.prepare();self.p.authorized_plan_ids=frozenset({plan["plan_id"]})
        r=e.submit(plan["plan_id"]);again=e.submit(plan["plan_id"])
        self.assertEqual(r["status"],"submitted");self.assertEqual(again["status"],"reused-submission")
        self.assertEqual(len(runner.calls),1)
        self.assertEqual(again["scientific_status"],"unestablished")
    def test_uncertain_submission_never_blindly_retries(self):
        runner=Runner(True);e=SlurmExecutor(self.p,"test_account","test_partition",runner=runner)
        plan=e.prepare();self.p.authorized_plan_ids=frozenset({plan["plan_id"]})
        self.assertEqual(e.submit(plan["plan_id"])["status"],"submission-unknown")
        self.assertEqual(e.submit(plan["plan_id"])["status"],"reconciliation-required")
        self.assertEqual(len(runner.calls),1)
    def test_tampered_script_and_unregistered_task_rejected(self):
        runner=Runner();e=SlurmExecutor(self.p,"test_account","test_partition",runner=runner)
        with self.assertRaises(PolicyError):e.prepare("arbitrary_shell","x")
        plan=e.prepare();self.p.authorized_plan_ids=frozenset({plan["plan_id"]})
        Path(plan["plan"]["script_path"]).write_text("# altered\n")
        with self.assertRaises(PolicyError):e.submit(plan["plan_id"])
        self.assertEqual(runner.calls,[])
    def test_partial_hash_scope_not_fullfile_claim(self):
        f=self.root/"input.txt";f.write_text("0123456789abcdef")
        self.p.max_read_bytes=8
        path,data,meta=self.p.read_file(f)
        self.assertEqual(data,b"01234567");self.assertEqual(meta["sha256_scope"],"captured-prefix")
        self.assertTrue(meta["truncated"])
    def test_network_and_scheduler_arguments_rejected_before_effect(self):
        e=SlurmExecutor(self.p,"test_account","test_partition",runner=Runner())
        with self.assertRaises(PolicyError):e.status("12;touch /tmp/x")
        self.assertEqual(e.runner.calls,[])

if __name__=="__main__":unittest.main()

class CatalogPinContract(unittest.TestCase):
    def test_mismatched_catalog_pin_stops_before_runtime_effects(self):
        from compbio_agent.cli import runtime
        import tempfile
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        library=root/"library";library.mkdir();(library/"catalog.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"Pinned skills catalog hash mismatch"):
            runtime({"skills_root":str(library),"skills_catalog_sha256":"0"*64,"run_root":str(root/"must-not-exist")}, "pin", root)
        self.assertFalse((root/"must-not-exist").exists())
