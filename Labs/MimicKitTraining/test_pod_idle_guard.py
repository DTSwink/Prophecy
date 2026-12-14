import tempfile,unittest
from pathlib import Path
from pod_idle_guard import live_trainers,should_stop

class GuardTests(unittest.TestCase):
    def test_shared_gpu_keeps_remaining_trainer(self):
        self.assertEqual(should_stop(100,[7],{},80),(False,None))
        self.assertEqual(should_stop(100,[],{},80),(True,80))
    def test_retention_does_not_bypass_stop(self):
        self.assertTrue(should_stop(100,[],{'retain_allocation':True,'until_stopped':True},80)[0])
    def test_bounded_startup(self):
        self.assertEqual(should_stop(20,[],{'created':0,'until':100},None),(False,None))
        self.assertEqual(should_stop(1201,[],{'created':0,'until':1e15},None),(False,1201))
        self.assertTrue(should_stop(1216,[],{'created':0,'until':1e15},1201)[0])
    def test_zombies_and_reused_pids_are_not_training(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for pid,cmd,state in [(1,b'python\0/workspace/a/pipeline/train.py\0', 'S'),(2,b'python\0/workspace/b/pipeline/train.py\0','Z'),(3,b'python\0observer.py\0','S')]:
                p=root/str(pid);p.mkdir();(p/'cmdline').write_bytes(cmd);(p/'stat').write_text(f'{pid} (python) {state} 0')
            self.assertEqual(live_trainers(root),[1])
    def test_failed_backup_requires_no_storage_access(self):
        self.assertTrue(should_stop(100,[],{},85)[0])

if __name__=='__main__':unittest.main()
