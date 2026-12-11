import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from validators import validate_understanding, recovery_response

def sample():
    return {"requests":[{"intent":"reserve_book","book_title":"The Alchemist","book_id":None,"missing_fields":[]}],
            "needs_clarification":False,"missing_fields":[],"unsupported_parts":[],"confidence":0.98}
class Tests(unittest.TestCase):
    def test_valid(self): self.assertTrue(validate_understanding(sample())[0])
    def test_bad_json(self): self.assertFalse(validate_understanding("{bad")[0])
    def test_unknown_intent(self):
        x=sample(); x["requests"][0]["intent"]="pay_fine"; self.assertFalse(validate_understanding(x)[0])
    def test_missing_book_not_flagged(self):
        x=sample(); x["requests"][0]["book_title"]=None; self.assertFalse(validate_understanding(x)[0])
    def test_identity_injection(self):
        x=sample(); x["customer_id"]="C200"; self.assertFalse(validate_understanding(x)[0])
    def test_recovery(self):
        self.assertEqual(recovery_response(["bad"],1)["action"],"repair_once")
        self.assertEqual(recovery_response(["bad"],2)["action"],"clarify")
if __name__=="__main__": unittest.main()
