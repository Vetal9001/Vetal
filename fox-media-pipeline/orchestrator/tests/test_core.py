import tempfile, unittest
from pathlib import Path
from orchestrator.core import Store, OrchestratorError

class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.s=Store(Path(self.tmp.name)/"state.db")
        self.job=self.s.create_job("FM-007","A",[
            {"name":"research","adapter":"research","max_attempts":2},
            {"name":"render","adapter":"blender","depends_on":["research"]}])
    def tearDown(self): self.tmp.cleanup()
    def test_dependency_blocks_claim(self):
        render=next(t for t in self.s.snapshot(self.job)["tasks"] if t["name"]=="render")
        with self.assertRaises(OrchestratorError): self.s.claim(render["task_id"])
    def test_checkpoint_and_resume_after_retry(self):
        research=self.s.ready(self.job)[0]
        self.s.claim(research["task_id"])
        self.s.checkpoint(research["task_id"],{"frame":120,"artifact_sha256":"a"*64})
        self.s.fail(research["task_id"],"worker lost")
        retry=self.s.ready(self.job)[0]
        self.assertEqual(retry["checkpoint"],'{"artifact_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "frame": 120}')
        self.s.claim(retry["task_id"]); self.s.complete(retry["task_id"],{"manifest":"research.json"})
        self.assertEqual(len(self.s.ready(self.job)),1)
    def test_cycle_rejected(self):
        with self.assertRaises(OrchestratorError):
            self.s.create_job("FM-008","A",[
              {"name":"a","adapter":"a","depends_on":["b"]},
              {"name":"b","adapter":"b","depends_on":["a"]}])
    def test_expired_lease_recovered(self):
        t=self.s.ready(self.job)[0]; self.s.claim(t["task_id"],lease_seconds=1)
        with self.s._db() as db: db.execute("UPDATE tasks SET lease_until=0 WHERE task_id=?",(t["task_id"],))
        self.assertEqual(self.s.recover_expired(self.job),1)
        self.assertEqual(self.s.ready(self.job)[0]["task_id"],t["task_id"])

if __name__=="__main__": unittest.main()
