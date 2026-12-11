import sys,tempfile,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import servicemate
from memory_manager import (save_preference,get_memories,answer_memory_question,forget_memory,
                            retrieve_ranked,append_turn,load_state,clear_session)
class Task4Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); servicemate.DB=Path(self.tmp.name)/"test.db"; servicemate.LOG=Path(self.tmp.name)/"log.jsonl"; servicemate.connect().close()
 def tearDown(self): self.tmp.cleanup()
 def test_consent_required(self):
  self.assertEqual(save_preference("C100","genre","fiction")["status"],"consent_required")
  self.assertEqual(get_memories("C100"),[])
 def test_consent_and_customer_separation(self):
  save_preference("C100","genre","fiction",True)
  self.assertEqual(len(get_memories("C100")),1); self.assertEqual(get_memories("C200"),[])
 def test_changed_fact_replaces_old(self):
  save_preference("C100","genre","fiction",True); save_preference("C100","genre","mystery",True)
  self.assertEqual(get_memories("C100")[0]["value"],"mystery")
 def test_forget_removes_memory_and_matching_state(self):
  save_preference("C100","genre","fiction",True); append_turn("C100","user","I like fiction")
  forget_memory("C100","genre")
  self.assertEqual(get_memories("C100"),[])
  self.assertNotIn("fiction",json.dumps(load_state("C100")).lower())
 def test_memory_question_truthful(self):
  self.assertIn("don't currently",answer_memory_question("C100"))
  save_preference("C100","genre","fiction",True)
  self.assertIn("fiction",answer_memory_question("C100"))
 def test_ranked_retrieval(self):
  save_preference("C100","genre","fiction",True); save_preference("C100","language","English",True)
  self.assertEqual(retrieve_ranked("C100","fiction books")[0]["key"],"genre")
 def test_short_term_state_and_clear(self):
  append_turn("C100","user","Find The Alchemist"); self.assertEqual(len(load_state("C100")["turns"]),1)
  clear_session("C100"); self.assertEqual(load_state("C100")["turns"],[])
 def test_log_does_not_store_raw_message(self):
  servicemate.log({"type":"user_turn","customer_id":"C100","message":"I like fiction and my name is Asha","intent":"search"})
  text=servicemate.LOG.read_text()
  self.assertNotIn("Asha",text); self.assertNotIn("I like fiction",text)
if __name__=="__main__": unittest.main()
