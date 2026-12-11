"""Compare zero-shot and few-shot prompts. Run from project root."""
import csv,json,os,time,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from llm_handler import understand
CASES=ROOT/"experiments"/"task2_test_cases.csv"; OUT=ROOT/"experiments"/"results"
def main():
    if not os.getenv("OPENAI_API_KEY"): raise SystemExit("Set OPENAI_API_KEY first.")
    rows=list(csv.DictReader(CASES.open(encoding="utf-8"))); OUT.mkdir(exist_ok=True)
    summaries=[]
    for approach in ("zero_shot","few_shot"):
        detail=[]
        for r in rows:
            start=time.time(); result=understand(r["user_message"],approach)
            parsed=result.get("parsed") or {}; reqs=parsed.get("requests",[])
            first=reqs[0] if reqs else {}
            entity=(first.get("book_title") or first.get("book_id") or "").lower()
            detail.append({"case_id":r["case_id"],"intent_correct":int(first.get("intent")==r["expected_primary_intent"]),
              "entity_correct":int(not r["expected_entity"] or r["expected_entity"].lower() in entity),
              "missing_detail_correct":int(bool(parsed.get("needs_clarification"))==(r["missing_detail_case"]=="True")),
              "request_count":len(reqs),"valid_output":int(bool(parsed)),"repaired":int(result.get("repaired",False)),
              "latency_seconds":round(time.time()-start,3),"prediction":json.dumps(parsed,ensure_ascii=False)})
        with (OUT/f"{approach}_results.csv").open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=detail[0].keys()); w.writeheader(); w.writerows(detail)
        n=len(detail)
        summaries.append({"approach":approach,"n":n,
          "intent_accuracy_pct":round(100*sum(x["intent_correct"] for x in detail)/n,1),
          "entity_accuracy_pct":round(100*sum(x["entity_correct"] for x in detail)/n,1),
          "missing_detail_accuracy_pct":round(100*sum(x["missing_detail_correct"] for x in detail)/n,1),
          "valid_output_pct":round(100*sum(x["valid_output"] for x in detail)/n,1),
          "repair_rate_pct":round(100*sum(x["repaired"] for x in detail)/n,1),
          "mean_latency_seconds":round(sum(x["latency_seconds"] for x in detail)/n,3)})
    (OUT/"summary.json").write_text(json.dumps(summaries,indent=2),encoding="utf-8")
    print(json.dumps(summaries,indent=2))
if __name__=="__main__": main()
