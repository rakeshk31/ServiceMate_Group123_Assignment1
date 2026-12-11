import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import servicemate
from task3_tools import tool_check_fines, tool_check_availability, tool_reserve_book
from task3_react import run_react, load_task

class Task3Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        servicemate.DB=Path(self.tmp.name)/"test.db"
        servicemate.LOG=Path(self.tmp.name)/"run.jsonl"
        c=servicemate.connect(); c.close()
    def tearDown(self): self.tmp.cleanup()
    def test_fines_are_customer_scoped(self):
        self.assertEqual(tool_check_fines("C100")["unpaid_total"],50.0)
        self.assertEqual(tool_check_fines("C200")["unpaid_total"],0.0)
    def test_invalid_customer_rejected(self):
        with self.assertRaises(PermissionError): tool_check_fines("C999")
    def test_invalid_book_id_rejected(self):
        self.assertEqual(tool_check_availability("C100","DROP")["status"],"error")
    def test_reservation_requires_confirmation(self):
        r=tool_reserve_book("C100","B001",False,"SM-request-123")
        self.assertEqual(r["status"],"confirmation_required")
    def test_duplicate_request_is_idempotent(self):
        a=tool_reserve_book("C100","B001",True,"SM-same-request-123")
        b=tool_reserve_book("C100","B001",True,"SM-same-request-123")
        self.assertEqual(a["status"],"success")
        self.assertIn(b["status"],("already_processed","success"))
        c=servicemate.connect()
        self.assertEqual(c.execute("SELECT COUNT(*) FROM reservations WHERE request_key=?",("SM-same-request-123",)).fetchone()[0],1)
        c.close()
    def test_react_multistep_requires_confirmation_then_completes(self):
        first=run_react("C100","Find The Alchemist and reserve it",False,"TASK-ABC123")
        self.assertEqual(first["status"],"awaiting_confirmation")
        second=run_react("C100","Find The Alchemist and reserve it",True,"TASK-ABC123")
        self.assertEqual(second["status"],"completed")
        self.assertIn("Reference:",second["message"])
    def test_saved_state_survives_resume(self):
        first=run_react("C100","Find The Alchemist and reserve it",False,"TASK-RESUME1")
        saved=load_task("TASK-RESUME1","C100")
        self.assertIsNotNone(saved)
        resumed=run_react("C100","Find The Alchemist and reserve it",True,"TASK-RESUME1")
        self.assertEqual(resumed["status"],"completed")
    def test_unknown_book_does_not_claim_success(self):
        result=run_react("C100","Find Nonexistent Library Book and reserve it",False,"TASK-FAIL123")
        self.assertEqual(result["status"],"failed")
        self.assertNotIn("successful",result["message"].lower())
    
    def test_react_cancellation_is_persisted_without_reservation(self):
        task_id = "TASK-CANCEL1"

        first = run_react(
            "C100",
            "Find The Alchemist and reserve it",
            False,
            task_id
        )

        self.assertEqual(first["status"], "awaiting_confirmation")

        cancelled = run_react(
            "C100",
            "Find The Alchemist and reserve it",
            task_id=task_id,
            cancel=True
        )

        self.assertEqual(cancelled["status"], "cancelled")

        saved = load_task(task_id, "C100")
        self.assertEqual(saved["status"], "cancelled")

        c = servicemate.connect()
        try:
            count = c.execute(
                "SELECT COUNT(*) FROM reservations WHERE book_id=?",
                ("B001",)
            ).fetchone()[0]

            self.assertEqual(count, 0)
        finally:
            c.close()

    def test_react_ambiguous_search_can_resume_after_selection(self):
        task_id = "TASK-SELECT1"

        first = run_react(
            "C100",
            "Reserve The",
            False,
            task_id
        )

        self.assertEqual(first["status"], "needs_clarification")
        self.assertGreater(len(first["state"]["matches"]), 1)

        resumed = run_react(
            "C100",
            "Reserve The",
            task_id=task_id,
            selected_book_id="B004"
        )

        self.assertEqual(resumed["status"], "awaiting_confirmation")
        self.assertEqual(resumed["state"]["book_id"], "B004")
        self.assertEqual(resumed["state"]["book_title"], "The Hobbit")

        completed = run_react(
            "C100",
            "Reserve The",
            confirm=True,
            task_id=task_id
        )

        self.assertEqual(completed["status"], "completed")
        self.assertIn("Reservation confirmed", completed["message"])
     

if __name__=="__main__": unittest.main()
