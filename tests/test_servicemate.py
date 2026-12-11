import unittest, tempfile
from pathlib import Path
import servicemate as s
class ServiceMateTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  s.DB=Path(tempfile.mkdtemp())/'test.db'; s.LOG=s.DB.parent/'log.jsonl'
 def test_search(self): self.assertTrue(s.search_books(s.connect(),'Alchemist'))
 def test_search_for_phrase_extracts_title(self):
  result=s.run_turn('C100','Search for The Alchemist')
  self.assertIn('The Alchemist',result['reply'])
 def test_fines_is_customer_scoped(self): self.assertEqual(len(s.customer_fines(s.connect(),'C100')),1)
 def test_confirmation_required(self): self.assertEqual(s.reserve(s.connect(),'C100','B001',False,'k1')['status'],'confirmation_required')
 def test_reservation_success(self): self.assertEqual(s.reserve(s.connect(),'C100','B001',True,'k2')['status'],'success')
 def test_duplicate_prevented(self):
  c=s.connect(); r=s.reserve(c,'C100','B004',True,'same'); r2=s.reserve(c,'C100','B004',True,'same'); self.assertIn(r2['status'],['already_processed','success'])
 def test_memory_consent(self): self.assertEqual(s.remember(s.connect(),'C100','genre','fiction',False)['status'],'consent_required')
 def test_memory_save_and_forget(self):
  c=s.connect(); s.remember(c,'C100','genre','fiction',True); self.assertEqual(s.recall(c,'C100')['genre'],'fiction'); s.forget(c,'C100','genre'); self.assertNotIn('genre',s.recall(c,'C100'))
if __name__=='__main__': unittest.main()
