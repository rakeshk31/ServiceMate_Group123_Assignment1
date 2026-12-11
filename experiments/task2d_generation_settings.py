"""Task 2(d): controlled Groq temperature experiment for ServiceMate.

Uses the same Qwen model, V2 core prompt, output contract, and fixed cases;
only temperature changes. Each attempt is appended to JSONL immediately.
This is a supplementary settings experiment, not part of the 180-call Task 2
prompt/model comparison. Requires GROQ_API_KEY in environment or .env.
"""
from __future__ import annotations
import json, os, time, statistics
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq
from validators import validate_understanding

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
API_KEY = os.getenv('GROQ_API_KEY')
if not API_KEY:
    raise SystemExit('GROQ_API_KEY is missing. Add it to .env; never commit or share .env.')
MODEL = os.getenv('TASK2D_MODEL', 'qwen/qwen3.8-27b')
TEMPERATURES = [0.0, 0.3, 0.7]
# Fixed representative cases: simple, missing-detail, multi-intent, out-of-scope.
SELECTED_CASE_IDS = {'L01','L05','L06','L09','L12','L15','L18','L21','L24','L27','L29','L30'}
CASES = json.loads((ROOT / 'task2_llm_cases.json').read_text(encoding='utf-8'))
CASES = [c for c in CASES if c['case_id'] in SELECTED_CASE_IDS]
PROMPT = (ROOT / 'prompts' / 'system_prompt_v2_core.txt').read_text(encoding='utf-8')
CONTRACT = '''\n\nReturn exactly one JSON object with keys requests, needs_clarification, missing_fields, unsupported_parts, confidence. Each request has intent, book_title, book_id, missing_fields. Allowed intents: search_book, check_availability, reserve_book, check_fines, out_of_scope. Do not add keys. Use null for unknown entities and preserve multiple request order.'''
OUT = ROOT / 'experiments' / 'task2d_generation_settings.jsonl'
SUMMARY = ROOT / 'experiments' / 'task2d_generation_settings_summary.json'
client = Groq(api_key=API_KEY)
run_id = 'task2d_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
records=[]

for temp in TEMPERATURES:
    for case in CASES:
        start=time.perf_counter()
        error=None; raw=''; parsed=None; valid=False; usage=None
        try:
            response=client.chat.completions.create(
                model=MODEL,
                messages=[{'role':'system','content':PROMPT+CONTRACT},
                          {'role':'user','content':case['input']}],
                temperature=temp,
                max_completion_tokens=1200,
                response_format={'type':'json_object'},
            )
            raw=response.choices[0].message.content or ''
            valid, parsed, errors=validate_understanding(raw)
            usage=response.usage
        except Exception as exc:
            errors=[f'{type(exc).__name__}: {exc}']; error=str(exc)
        latency=(time.perf_counter()-start)*1000
        actual=[r.get('intent') for r in (parsed or {}).get('requests',[])]
        intent_correct=bool(valid and actual==case['expected_intents'])
        record={
            'run_id':run_id,'timestamp_utc':datetime.now(timezone.utc).isoformat(),
            'provider':'groq','model':MODEL,'temperature':temp,'top_p':1.0,
            'max_completion_tokens':1200,'prompt_version':'v2_core','approach':'zero_shot',
            'case_id':case['case_id'],'category':case['category'],
            'valid':bool(valid),'validation_errors':errors,'intent_correct':intent_correct,
            'expected_intents':case['expected_intents'],'actual_intents':actual,
            'latency_ms':round(latency,2),
            'input_tokens':getattr(usage,'prompt_tokens',None) if usage else None,
            'output_tokens':getattr(usage,'completion_tokens',None) if usage else None,
            'raw_output':raw,'api_error':error,
        }
        with OUT.open('a',encoding='utf-8') as f:
            f.write(json.dumps(record,ensure_ascii=False)+'\n')
        records.append(record)
        print(f"temp={temp:.1f} {case['case_id']} valid={valid} intent_correct={intent_correct} latency={latency:.0f}ms")

summary={'run_id':run_id,'provider':'groq','model':MODEL,'cases':[c['case_id'] for c in CASES],
         'conditions':TEMPERATURES,'design':'Same V2 zero-shot prompt, model, cases, top_p and output cap; temperature is the only changed setting.',
         'results':[]}
for temp in TEMPERATURES:
    rs=[r for r in records if r['temperature']==temp]
    lats=[r['latency_ms'] for r in rs]
    summary['results'].append({
        'temperature':temp,'attempts':len(rs),'valid_rate':round(sum(r['valid'] for r in rs)/len(rs),4),
        'intent_accuracy_all_attempts':round(sum(r['intent_correct'] for r in rs)/len(rs),4),
        'mean_latency_ms':round(statistics.mean(lats),2) if lats else None,
        'median_latency_ms':round(statistics.median(lats),2) if lats else None,
        'input_tokens':sum(r['input_tokens'] or 0 for r in rs),
        'output_tokens':sum(r['output_tokens'] or 0 for r in rs),
        'api_errors':sum(bool(r['api_error']) for r in rs),
    })
summary['limitations']=['12-case exploratory subset, not a statistically generalisable benchmark.',
 'Intent exact match does not measure entity extraction, tool execution or end-to-end task success.',
 'Sequential latency is affected by provider/network variability.',
 'Do not merge these records with the 180-call primary Task 2 experiment.']
SUMMARY.write_text(json.dumps(summary,indent=2),encoding='utf-8')
print('\nSaved:',OUT,'and',SUMMARY)
print(json.dumps(summary['results'],indent=2))
