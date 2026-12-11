"""Reproducible short-term memory comparison using the first-session transcript."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from servicemate import tok

turns=[
 "Hello, I am Asha.",
 "Find The Alchemist.",
 "The Alchemist is by Paulo Coelho and is available.",
 "Please check my fines.",
 "Your unpaid fine is ₹50.",
 "I prefer fiction books.",
 "Can you reserve The Alchemist?",
 "Please confirm the reservation.",
 "Yes, I confirm.",
 "Reservation completed with reference R12345678."
]
WINDOW_SIZE=4
def run():
    full="\n".join(turns)
    window="\n".join(turns[-WINDOW_SIZE:])
    # Summary is state-focused, not a verbatim transcript.
    summary="Customer requested The Alchemist; book was available; fines ₹50 unpaid; preference fiction; reservation confirmed."
    result={
      "full_history":{"tokens":tok(full),"retained_turns":len(turns),"forgotten":[]},
      "sliding_window":{"window_size":WINDOW_SIZE,"tokens":tok(window),"retained_turns":WINDOW_SIZE,"forgotten_turns":turns[:-WINDOW_SIZE]},
      "compact_summary":{"tokens":tok(summary),"retained_turns":"summary of key facts","forgotten":["greeting","exact wording","intermediate phrasing"],"summary":summary}
    }
    out=Path(__file__).parent/"short_term_memory_results.json"
    out.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__": run()
