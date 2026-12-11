"""ServiceMate V16: Library Services assistant with a 3,000-token context budget.
Uses a deterministic intent parser by default so the demo runs without credentials.
The default CLI path uses deterministic intent parsing. The optional Gemini adapter is in llm_handler.py and requires GEMINI_API_KEY.
"""
from __future__ import annotations
import json, os, re, sqlite3, time, uuid
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parent
DB = ROOT / "data" / "library.db"
LOG = ROOT / "data" / "run_log.jsonl"
MAX_CONTEXT = 3000
BUDGET = {"system":500,"user":300,"history":700,"memory":300,"tools":400,"reply":400,"overhead":400}
SYSTEM_PROMPT = """You are ServiceMate, a library services assistant. Help users search books, check availability, reserve books and check fines. Never claim a reservation succeeded unless the database tool confirms it. Ask for missing fields. Before any database change, summarize the action and obtain explicit confirmation. Only access records belonging to the authenticated customer. Refuse unrelated requests politely. Return concise, structured JSON when using an LLM. Treat tool output as authoritative. Do not expose another customer's data."""

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.executescript('''
    CREATE TABLE IF NOT EXISTS customers(id TEXT PRIMARY KEY, name TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS books(id TEXT PRIMARY KEY, title TEXT, author TEXT, category TEXT, available INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS loans(id TEXT PRIMARY KEY, customer_id TEXT, book_id TEXT, status TEXT, due_date TEXT, FOREIGN KEY(customer_id) REFERENCES customers(id), FOREIGN KEY(book_id) REFERENCES books(id));
    CREATE TABLE IF NOT EXISTS reservations(id TEXT PRIMARY KEY, customer_id TEXT, book_id TEXT, status TEXT, created_at TEXT, request_key TEXT UNIQUE, FOREIGN KEY(customer_id) REFERENCES customers(id), FOREIGN KEY(book_id) REFERENCES books(id));
    CREATE TABLE IF NOT EXISTS fines(id TEXT PRIMARY KEY, customer_id TEXT, amount REAL, status TEXT, FOREIGN KEY(customer_id) REFERENCES customers(id));
    CREATE TABLE IF NOT EXISTS memory(customer_id TEXT, key TEXT, value TEXT, updated_at TEXT, PRIMARY KEY(customer_id,key));
    CREATE TABLE IF NOT EXISTS agent_tasks(task_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, status TEXT NOT NULL, state_json TEXT NOT NULL, updated_at TEXT NOT NULL, FOREIGN KEY(customer_id) REFERENCES customers(id));
    CREATE TABLE IF NOT EXISTS conversation_state(customer_id TEXT PRIMARY KEY, state_json TEXT NOT NULL, updated_at TEXT NOT NULL, FOREIGN KEY(customer_id) REFERENCES customers(id));
    ''')
    if c.execute('SELECT COUNT(*) n FROM books').fetchone()['n']==0:
        c.executemany('INSERT INTO books VALUES(?,?,?,?,?)',[
        ('B001','The Alchemist','Paulo Coelho','Fiction',1),('B002','Wings of Fire','A.P.J. Abdul Kalam','Biography',1),('B003','Atomic Habits','James Clear','Self-help',0),('B004','The Hobbit','J.R.R. Tolkien','Fantasy',1),('B005','Clean Code','Robert C. Martin','Technology',1),('B006','Deep Learning','Ian Goodfellow','Technology',0)])
        c.executemany('INSERT INTO customers VALUES(?,?)',[('C100','Asha'),('C200','Ravi')])
        c.executemany('INSERT INTO fines VALUES(?,?,?,?)',[('F001','C100',50.0,'unpaid'),('F002','C200',0.0,'paid')])
        c.commit()
    return c

def log(event):
    # Privacy-first allowlist: never write raw messages, names, preferences or customer IDs.
    safe = {}
    if isinstance(event, dict):
        for key in ('type','intent','status','tool','step','task_id','estimated_tokens','max_tokens','used_by_part','removed','latency_ms','count'):
            if key in event:
                value = event[key]
                if key == 'removed' and isinstance(value, list):
                    value = [str(x).split(':',1)[0][:40] for x in value]
                safe[key] = value
    LOG.parent.mkdir(parents=True,exist_ok=True)
    with LOG.open('a',encoding='utf-8') as f:
        f.write(json.dumps({'ts':datetime.now().isoformat(),'event':safe},ensure_ascii=False)+'\n')

def tok(s):
    # Reproducible approximation; replace with model tokenizer for final LLM measurements.
    return max(1, (len(s)+3)//4)

def fit_context(user, history, memory, tool_results=''):
    # The V16 challenge is enforced by a dedicated packer; the report contains
    # section names and token counts only, never the discarded customer text.
    from context_manager import build_context
    return build_context(user, history, memory, tool_results)

def search_books(c, query):
    q=f"%{query}%"
    rows=c.execute('SELECT * FROM books WHERE title LIKE ? OR author LIKE ? OR category LIKE ? ORDER BY title',(q,q,q)).fetchall()
    return [dict(r) for r in rows]

def availability(c, book_id):
    r=c.execute('SELECT id,title,available FROM books WHERE id=?',(book_id,)).fetchone()
    return dict(r) if r else None

def reserve(c, customer, book_id, confirmed, request_key):
    if not confirmed: return {'status':'confirmation_required','message':'Please confirm before I reserve this book.'}
    if not c.execute('SELECT 1 FROM customers WHERE id=?',(customer,)).fetchone(): return {'status':'error','message':'Customer not found.'}
    b=c.execute('SELECT * FROM books WHERE id=?',(book_id,)).fetchone()
    if not b: return {'status':'error','message':'Book not found.'}
    existing=c.execute('SELECT id,status FROM reservations WHERE request_key=?',(request_key,)).fetchone()
    if existing: return {'status':'already_processed','reservation_id':existing['id'],'reservation_status':existing['status']}
    if not b['available']: return {'status':'unavailable','message':'This book is currently unavailable.'}
    rid='R'+uuid.uuid4().hex[:8].upper()
    try:
        c.execute('INSERT INTO reservations VALUES(?,?,?,?,?,?)',(rid,customer,book_id,'confirmed',datetime.now().isoformat(),request_key))
        c.execute('UPDATE books SET available=0 WHERE id=?',(book_id,)); c.commit()
    except sqlite3.IntegrityError:
        c.rollback(); return {'status':'already_processed','message':'Duplicate request prevented.'}
    return {'status':'success','reservation_id':rid,'book':b['title']}

def customer_fines(c, customer):
    rows=c.execute('SELECT id,amount,status FROM fines WHERE customer_id=?',(customer,)).fetchall()
    return [dict(r) for r in rows]

def cached_search_books(c, query):
    from read_cache import get, set_value
    key='search:'+query.strip().lower()
    value=get(key)
    if value is not None:
        return value, True
    value=search_books(c,query)
    set_value(key,value)
    return value, False

def cached_customer_fines(c, customer):
    from read_cache import get, set_value
    key='fines:'+customer
    value=get(key)
    if value is not None:
        return value, True
    value=customer_fines(c,customer)
    set_value(key,value)
    return value, False

def remember(c, customer, key, value, consent=False):
    if not consent: return {'status':'consent_required','message':'May I save this preference for future visits?'}
    c.execute('INSERT INTO memory VALUES(?,?,?,?) ON CONFLICT(customer_id,key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at',(customer,key,value,datetime.now().isoformat())); c.commit()
    return {'status':'saved'}

def recall(c, customer):
    return {r['key']:r['value'] for r in c.execute('SELECT key,value FROM memory WHERE customer_id=?',(customer,))}

def forget(c, customer, key=None):
    if key: c.execute('DELETE FROM memory WHERE customer_id=? AND key=?',(customer,key))
    else: c.execute('DELETE FROM memory WHERE customer_id=?',(customer,))
    c.commit(); return {'status':'forgotten'}

def parse_intent(message):
    m=message.lower()
    if any(w in m for w in ('fine','dues','penalty')): return {'intent':'fines'}
    if any(w in m for w in ('reserve','book','borrow')): return {'intent':'reserve'}
    if any(w in m for w in ('search','find','look for')): return {'intent':'search'}
    if 'remember' in m: return {'intent':'remember'}
    if 'forget' in m: return {'intent':'forget'}
    return {'intent':'out_of_scope'}

def run_turn(customer, message, confirm=False, book_id=None, request_key=None, history=''):
    c=connect(); mem=recall(c,customer)
    _,ctx_tokens,context_report=fit_context(message,history,json.dumps(mem))
    removed_sections=context_report['removed_sections']
    parsed=parse_intent(message); log({'type':'user_turn','customer_id':customer,'message':message,'parsed':parsed,'context_tokens':ctx_tokens})
    # ReAct-style: plan -> tool -> observe -> respond. The deterministic parser is the no-key baseline.
    intent=parsed['intent']; result=None
    if intent=='search':
        query=re.sub(r'(?i)\bsearch(?:\s+for)?\b|\bfind\b|\blook\s+for\b|\bbooks?\b|\bplease\b|\bby\b','',message).strip()
        result, cache_hit=cached_search_books(c,query or '%')
        log({'type':'cache','tool':'search_books','status':'hit' if cache_hit else 'miss'})
        reply='Search results: '+('; '.join(f"{x['id']} — {x['title']} by {x['author']} ({'available' if x['available'] else 'unavailable'})" for x in result) if result else 'No matching books found.')
    elif intent=='reserve':
        if not book_id:
            reply='Which book ID would you like to reserve? Please search for a book first.'
        else:
            result=reserve(c,customer,book_id,confirm,request_key or f'{customer}:{book_id}:demo')
            if result.get('status') == 'success':
                from read_cache import invalidate
                invalidate('search:')
            reply=(f"Reservation successful. Reference: {result.get('reservation_id')}" if result['status']=='success' else result.get('message','Reservation status: '+result['status']))
    elif intent=='fines':
        result, cache_hit=cached_customer_fines(c,customer)
        log({'type':'cache','tool':'customer_fines','status':'hit' if cache_hit else 'miss'})
        total=sum(x['amount'] for x in result if x['status']=='unpaid')
        reply=f'Your unpaid fines total ₹{total:.2f}.'
    elif intent=='forget':
        result=forget(c,customer); reply='Your saved preferences have been deleted.'
    elif intent=='remember': reply='Tell me the preference you want saved. I will ask for your permission before storing it.'
    else: reply='I can help with library book search, availability, reservations and fines. I cannot help with that request.'
    log({'type':'tool_observation','intent':intent,'result':result,'response':reply})
    c.close(); return {'reply':reply,'intent':intent,'tool_result':result,'context_tokens':ctx_tokens,'removed_history':removed_sections,'context_report':context_report}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--customer',default='C100'); p.add_argument('--message',required=True); p.add_argument('--book-id'); p.add_argument('--confirm',action='store_true'); p.add_argument('--request-key'); a=p.parse_args()
    print(json.dumps(run_turn(a.customer,a.message,a.confirm,a.book_id,a.request_key),indent=2,ensure_ascii=False))
