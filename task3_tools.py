"""Task 3 tool layer: validated, customer-scoped library operations."""
from __future__ import annotations
import re, hashlib
from servicemate import connect, search_books as _search, availability as _availability, reserve as _reserve, customer_fines as _fines

BOOK_ID_RE = re.compile(r"^B\d{3}$")
CUSTOMER_ID_RE = re.compile(r"^C\d{3}$")

def _customer_exists(conn, customer_id):
    if not isinstance(customer_id, str) or not CUSTOMER_ID_RE.fullmatch(customer_id):
        raise ValueError("Invalid authenticated customer ID.")
    if not conn.execute("SELECT 1 FROM customers WHERE id=?", (customer_id,)).fetchone():
        raise PermissionError("Authenticated customer does not exist.")

def tool_search_books(query: str):
    if not isinstance(query, str) or not query.strip() or len(query) > 100:
        return {"status":"error","error":"query must be 1–100 characters"}
    c=connect()
    try:
        rows=_search(c, query.strip())
        return {"status":"ok","books":[{"id":x["id"],"title":x["title"],"author":x["author"],"available":bool(x["available"])} for x in rows]}
    finally: c.close()

def tool_check_availability(customer_id: str, book_id: str):
    c=connect()
    try:
        _customer_exists(c, customer_id)
        if not isinstance(book_id,str) or not BOOK_ID_RE.fullmatch(book_id):
            return {"status":"error","error":"book_id must match B followed by three digits"}
        row=_availability(c,book_id)
        if not row: return {"status":"not_found","error":"Book not found"}
        return {"status":"ok","book_id":row["id"],"title":row["title"],"available":bool(row["available"])}
    finally: c.close()

def tool_check_fines(customer_id: str):
    c=connect()
    try:
        _customer_exists(c,customer_id)
        rows=_fines(c,customer_id)
        return {"status":"ok","customer_id":customer_id,"fines":rows,
                "unpaid_total":round(sum(x["amount"] for x in rows if x["status"]=="unpaid"),2)}
    finally: c.close()

def tool_reserve_book(customer_id: str, book_id: str, confirmed: bool, request_key: str):
    """Data-changing tool. Caller must obtain confirmation; key makes retries idempotent."""
    c=connect()
    try:
        _customer_exists(c,customer_id)
        if not isinstance(book_id,str) or not BOOK_ID_RE.fullmatch(book_id):
            return {"status":"error","error":"Invalid book ID"}
        if not isinstance(request_key,str) or not (8 <= len(request_key) <= 128):
            return {"status":"error","error":"request_key must be 8–128 characters"}
        if confirmed is not True:
            return {"status":"confirmation_required","message":"Ask the customer to confirm this reservation."}
        result=_reserve(c,customer_id,book_id,True,request_key)
        return result
    finally: c.close()

def stable_request_key(customer_id: str, book_id: str, user_task_id: str):
    raw=f"{customer_id}|{book_id}|{user_task_id}".encode()
    return "SM-"+hashlib.sha256(raw).hexdigest()[:32]
