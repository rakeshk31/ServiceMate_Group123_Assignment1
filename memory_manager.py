"""Per-customer conversation state and consent-based long-term memory."""
import json
from datetime import datetime
from servicemate import connect, tok

def load_state(customer_id):
    c=connect()
    try:
        r=c.execute("SELECT state_json FROM conversation_state WHERE customer_id=?",(customer_id,)).fetchone()
        return json.loads(r["state_json"]) if r else {"turns":[],"pending_action":None,"last_intent":None}
    finally: c.close()

def save_state(customer_id,state):
    c=connect()
    try:
        c.execute("""INSERT INTO conversation_state VALUES(?,?,?)
        ON CONFLICT(customer_id) DO UPDATE SET state_json=excluded.state_json,updated_at=excluded.updated_at""",
        (customer_id,json.dumps(state,ensure_ascii=False),datetime.now().isoformat()))
        c.commit()
    finally: c.close()

def append_turn(customer_id, role, text, max_turns=6):
    state=load_state(customer_id)
    state["turns"].append({"role":role,"text":text,"at":datetime.now().isoformat()})
    state["turns"]=state["turns"][-max_turns:]
    save_state(customer_id,state)
    return state

def clear_session(customer_id):
    save_state(customer_id,{"turns":[],"pending_action":None,"last_intent":None})

def save_preference(customer_id,key,value,consent=False):
    if not consent:
        return {"status":"consent_required","message":f"May I save '{key}' as a preference for your future library visits?"}
    c=connect()
    try:
        c.execute("""INSERT INTO memory(customer_id,key,value,updated_at) VALUES(?,?,?,?)
        ON CONFLICT(customer_id,key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at""",
        (customer_id,key,value,datetime.now().isoformat()))
        c.commit()
        return {"status":"saved","key":key}
    finally: c.close()

def get_memories(customer_id):
    c=connect()
    try:
        rows=c.execute("SELECT key,value,updated_at FROM memory WHERE customer_id=?",(customer_id,)).fetchall()
        return [{"key":r["key"],"value":r["value"],"updated_at":r["updated_at"]} for r in rows]
    finally: c.close()

def answer_memory_question(customer_id):
    items=get_memories(customer_id)
    if not items: return "I don't currently have any saved preferences for you."
    return "I remember: " + "; ".join(f"{x['key']} = {x['value']}" for x in items)

def forget_memory(customer_id,key=None):
    c=connect()
    try:
        old_value = None
        if key:
            prior=c.execute("SELECT value FROM memory WHERE customer_id=? AND key=?",(customer_id,key)).fetchone()
            old_value = prior["value"] if prior else None
            c.execute("DELETE FROM memory WHERE customer_id=? AND key=?",(customer_id,key))
        else:
            c.execute("DELETE FROM memory WHERE customer_id=?",(customer_id,))
        c.commit()
        # Also remove matching key/value references from saved short-term state.
        row=c.execute("SELECT state_json FROM conversation_state WHERE customer_id=?",(customer_id,)).fetchone()
        if row:
            state=json.loads(row["state_json"])
            if key:
                terms=[key.lower()]
                if old_value: terms.append(old_value.lower())
                state["turns"]=[t for t in state.get("turns",[]) if not any(term in t.get("text","").lower() for term in terms)]
            else:
                state={"turns":[],"pending_action":None,"last_intent":None}
            c.execute("UPDATE conversation_state SET state_json=?,updated_at=? WHERE customer_id=?",
                      (json.dumps(state,ensure_ascii=False),datetime.now().isoformat(),customer_id))
        c.commit()
        return {"status":"forgotten"}
    finally: c.close()

def retrieve_ranked(customer_id, query, limit=3):
    """Exact/keyword relevance first, recency as tie-breaker; strictly customer-scoped."""
    q=set(query.lower().split())
    items=get_memories(customer_id)
    ranked=[]
    for item in items:
        words=set((item["key"]+" "+item["value"]).lower().split())
        overlap=len(q & words)
        if overlap:
            ranked.append((overlap,item["updated_at"],item))
    ranked.sort(key=lambda x:(x[0],x[1]),reverse=True)
    return [x[2] for x in ranked[:limit]]

def short_term_summary(turns):
    """Compact strategy: retain the latest state-bearing turns as a small summary."""
    lines=[]
    for t in turns[-3:]:
        lines.append(f'{t["role"]}: {t["text"]}')
    return " | ".join(lines)
