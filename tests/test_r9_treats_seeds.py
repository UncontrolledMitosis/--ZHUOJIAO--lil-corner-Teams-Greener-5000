import unittest,tempfile,sys
from pathlib import Path
from datetime import datetime,date
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.store import Store
from core import mystery
from backend.actions import Actions,ActionError
from backend.api import LocalApiServer

class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'data.json'
        self.store=Store(self.path);self.actions=Actions(self.store)
        self.store.farm['coins']=1000
        self.store.settings.update(pet_visible=True,afternoon_end='18:00',workdays=[0,1,2,3,4])
        self.store.pet.update(hidden=False,sleeping=False)
    def tearDown(self): self.tmp.cleanup()
    def test_buy_feed_persist_and_exhaust(self):
        api=LocalApiServer(self.actions)
        _,res=api.call('POST',{'action':'pet/buy_treat'},{'id':'fish'})
        self.assertTrue(res['ok']);self.assertEqual(self.store.farm['coins'],976)
        self.assertEqual(Store(self.path).pet['treats']['fish'],1)
        _,res=api.call('POST',{'action':'pet/feed'},{'type':'treat','id':'fish'})
        self.assertTrue(res['ok']);self.assertFalse(Store(self.path).pet['treats'].get('fish'))
        _,res=api.call('POST',{'action':'pet/feed'},{'type':'treat','id':'fish'})
        self.assertFalse(res['ok'])
    def test_no_coins_no_inventory_change(self):
        self.store.farm['coins']=0
        with self.assertRaises(ActionError):self.actions.pet_buy_treat('fish')
        self.assertFalse(self.store.pet.get('treats',{}).get('fish'))
    def test_mystery_endpoint_cannot_bulk_or_repeat(self):
        with self.assertRaises(ActionError):self.actions.farm_buy_seed('mystery',5)
        cost=mystery.daily_offer()['price']
        self.assertTrue(self.actions.farm_buy_seed('mystery',1)['ok'])
        self.assertEqual(self.store.farm['coins'],1000-cost)
        restarted=Actions(Store(self.path))
        with self.assertRaises(ActionError):restarted.farm_buy_seed('mystery',1)
        self.assertEqual(restarted.store.farm['seeds']['mystery'],1)
    def test_mystery_next_day(self):
        self.assertTrue(mystery.buy(self.store.farm,date(2026,12,1))[0])
        self.assertFalse(mystery.buy(self.store.farm,date(2026,12,1))[0])
        self.assertTrue(mystery.buy(self.store.farm,date(2026,12,2))[0])
    def test_gift_once_independent_of_purchase(self):
        now=datetime(2026,12,1,18,1);rng=Mock();rng.random.return_value=0
        mystery.buy(self.store.farm,now.date())
        self.assertTrue(self.actions.overtime_seed(now,True,rng)['gifted'])
        self.assertEqual(self.store.farm['seeds']['mystery'],2)
        restarted=Actions(Store(self.path))
        self.assertFalse(restarted.overtime_seed(now,True,rng)['changed'])
        self.assertEqual(rng.random.call_count,1)
    def test_unsuccessful_roll_persists(self):
        now=datetime(2026,12,1,18,1);rng=Mock();rng.random.return_value=.99
        self.assertFalse(self.actions.overtime_seed(now,True,rng)['gifted'])
        self.assertFalse(Actions(Store(self.path)).overtime_seed(now,True,rng)['changed'])
        self.assertEqual(rng.random.call_count,1)
    def test_no_gift_inactive_before_end_or_weekend(self):
        rng=Mock();rng.random.return_value=0
        for now,active in [(datetime(2026,12,1,18,1),False),(datetime(2026,12,1,17),True),(datetime(2026,12,5,19),True)]:
            self.assertFalse(self.actions.overtime_seed(now,active,rng)['changed'])
        rng.random.assert_not_called()

if __name__=='__main__':unittest.main()
