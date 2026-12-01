import sys,unittest,tempfile,threading,time
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.api import LocalApiServer
from backend.actions import Actions
from core.store import Store
from backend.art import ArtLibrary

class ResponsivenessTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.actions=Actions(Store(Path(self.tmp.name)/'data.json'))
        self.server=LocalApiServer(self.actions)
    def tearDown(self):self.tmp.cleanup()
    def test_busy_request_has_deadline(self):
        self.server.lock.acquire();start=time.monotonic()
        try:status,result=self.server.call('GET',{'action':'state'},{})
        finally:self.server.lock.release()
        self.assertEqual(int(status),503);self.assertFalse(result['ok']);self.assertLess(time.monotonic()-start,3)
    def test_host_runs_outside_data_lock(self):
        class Host:
            def sync_pet(host):
                self.assertTrue(self.server.lock.acquire(blocking=False));self.server.lock.release()
        self.server.host_api=Host()
        status,result=self.server.call('POST',{'action':'pet/show'},{})
        self.assertTrue(result['ok'])
    def test_art_paths_cached(self):
        art=ArtLibrary();art.url.cache_clear()
        one=art.url('pets/cat/awake.png');two=art.url('pets/cat/awake.png')
        self.assertEqual(one,two);self.assertEqual(art.url.cache_info().hits,1)
    def test_rapid_actions_preserve_inventory(self):
        self.actions.store.farm['coins']=1000
        results=[]
        def buy():results.append(self.server.call('POST',{'action':'pet/buy_treat'},{'id':'fish'}))
        threads=[threading.Thread(target=buy) for _ in range(15)]
        for t in threads:t.start()
        for t in threads:t.join(5);self.assertFalse(t.is_alive())
        self.assertTrue(all(res['ok'] for _,res in results))
        self.assertEqual(self.actions.store.pet['treats']['fish'],15)
        self.assertEqual(self.actions.store.farm['coins'],640)

if __name__=='__main__':unittest.main()
