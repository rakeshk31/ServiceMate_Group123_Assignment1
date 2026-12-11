from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted, KeepTogether
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from pathlib import Path
import json

ROOT=Path(__file__).parent
OUT=ROOT/'report.pdf'
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='CoverTitle',parent=styles['Title'],fontSize=20,leading=25,alignment=TA_CENTER,spaceAfter=12))
styles.add(ParagraphStyle(name='Sub',parent=styles['Normal'],fontSize=10,leading=14,alignment=TA_CENTER,textColor=colors.HexColor('#444444')))
styles.add(ParagraphStyle(name='H1x',parent=styles['Heading1'],fontSize=15,leading=18,spaceBefore=4,spaceAfter=8,textColor=colors.HexColor('#17365D')))
styles.add(ParagraphStyle(name='H2x',parent=styles['Heading2'],fontSize=11,leading=14,spaceBefore=6,spaceAfter=4,textColor=colors.HexColor('#24476B')))
styles.add(ParagraphStyle(name='Bodyx',parent=styles['BodyText'],fontSize=8.4,leading=11,spaceAfter=4))
styles.add(ParagraphStyle(name='Smallx',parent=styles['BodyText'],fontSize=7.2,leading=9,spaceAfter=2))
styles.add(ParagraphStyle(name='CodeX',fontName='Courier',fontSize=7,leading=9,leftIndent=5,spaceAfter=3))
P=lambda s,st='Bodyx':Paragraph(s,styles[st])
story=[]
def heading(s): story.append(P(s,'H1x'))
def sub(s): story.append(P(s,'H2x'))
def para(s): story.append(P(s))
def table(data,widths=None,fs=7.2):
    t=Table([[P(str(c),'Smallx') for c in row] for row in data],colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#D9EAF7')),('TEXTCOLOR',(0,0),(-1,0),colors.HexColor('#17365D')),('GRID',(0,0),(-1,-1),0.35,colors.HexColor('#9AA7B2')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]))
    story.append(t); story.append(Spacer(1,5))

# PAGE 1
story += [Spacer(1,18*mm),P('ServiceMate: A Tool-Using Conversational Agent with Memory','CoverTitle'),P('Technical Report — Tasks 1–7','Sub'),Spacer(1,8*mm)]
table([['Item','Details'],['Course','AIMLCZG521 — Conversational AI'],['Group / variant','Group 123 — V16 (Library Services; Small Context Window)'],['Team members / BITS IDs','[Insert all four names and BITS IDs]'],['GitHub repository','[Insert repository URL and faculty access confirmation]'],['Demo video (Microsoft Stream)','[Insert 12–20 minute video URL]'],['Final run date','7 December 2026 (local development run)']], [48*mm,125*mm])
heading('Executive summary')
para('ServiceMate is a synthetic library-service assistant supporting three customer tasks: search books, reserve books and check fines. It uses a deterministic baseline parser, validated database tools, a ReAct-style multi-step workflow, SQLite conversation state and consent-based long-term memory. Reservation changes require explicit confirmation and are protected by an idempotency key.')
para('The final local test run passed 35/35 automated tests. A 12-reply manual quality sample scored 60/60 (100%) on a five-criterion rubric. V16 context stress tests stayed within the estimated 3,000-token limit. A 30-repeat local SQLite cache benchmark measured 77.01% lower mean lookup latency. The live Task 5 LLM comparison was not run because no API key/model-call log was available; therefore no model accuracy, API latency or monthly API cost is claimed.')
heading('Report scope and evidence integrity')
para('The report separates measured local results from planned live-API experiments. Results are taken from the packaged run outputs and the privacy-filtered run log. Token counts use a four-characters-per-token approximation and are not exact model-tokenizer counts. Synthetic IDs and data are used throughout.')
para('<b>Submission checklist:</b> add GitHub/video links, complete the contribution matrix in the appendix, attach actual Stream access, and rerun the Task 5 API experiment before claiming a model recommendation or monthly API cost.')
story.append(PageBreak())

# PAGE 2
heading('1. Task 1 — Service design and architecture')
sub('1(a) Service description')
para('Users are library customers who need to find catalogue items, reserve an available book, or check their own unpaid fines. The assistant must ask for missing details, show the result returned by the database, obtain explicit confirmation before a reservation, and never claim an action succeeded unless the database confirms it. It must not expose another customer’s data or handle unrelated services.')
sub('1(b) Architecture')
para('The Streamlit interface is in <font name="Courier">app.py</font>. Core turn handling, SQLite schema and read operations are in <font name="Courier">servicemate.py</font>. <font name="Courier">task3_react.py</font> coordinates dependent tool calls; <font name="Courier">task3_tools.py</font> validates and scopes operations. <font name="Courier">memory_manager.py</font> stores conversation state and consented preferences; <font name="Courier">context_manager.py</font> enforces the V16 context ceiling; <font name="Courier">read_cache.py</font> caches read-only lookups. The optional LLM adapter and schema validators are separate modules.')
sub('1(c) Pattern selection')
table([['Request','Pattern','Reason'],['Search a known title','Direct tool call','One read-only lookup; an agent loop adds unnecessary latency.'],['Check own fines','Direct tool call','Single customer-scoped query.'],['Find a book, check availability, then reserve','ReAct-style workflow','Dependent steps; reservation waits for availability and confirmation.'],['Ambiguous title / missing book ID','Clarification','Do not guess which record the customer means.']],[43*mm,37*mm,93*mm])
sub('1(d) Lifecycle evidence')
para('A representative reserve workflow is: understand “find The Alchemist and reserve it” → plan search_books, check_availability, reserve_book → call search and availability tools → observe the unique available B001 result → ask for confirmation → on approval, call reserve_book with a stable request key → observe the database success and reservation reference → respond. The log records step names and task IDs, while the scenario console output contains the customer-facing confirmation and final response.')
para('The system is intentionally deterministic for the runnable baseline. The optional model layer extracts intent and slots; it does not independently authorize or execute database changes.')
story.append(PageBreak())

# PAGE 3
heading('2–3. Tasks 2 and 3 — Prompting, validation, tools and ReAct')
sub('Task 2 — Prompting and structured output')
para('The project keeps system prompts in <font name="Courier">prompts/system_prompt_v1.txt</font>, <font name="Courier">system_prompt_v2.txt</font> and <font name="Courier">system_prompt_optimized.txt</font>. The JSON schema in <font name="Courier">schemas/intent_schema.json</font> represents one or more requests, extracted book details, missing fields, clarification state and unsupported parts. Customer identity is supplied by the application and is not trusted from model output.')
para('The validator checks JSON syntax, allowed intent values, required fields, book-ID format, clarification consistency and disallowed model-supplied identity/confirmation/reservation IDs. Recovery is one constrained repair attempt followed by a safe stop and clarification if validation still fails. The validator suite passed 6 tests in the final 35-test run.')
para('<b>Measurement limitation:</b> the zero-shot/few-shot Task 2 API comparison script is included, but no API result file was generated in this final run. Prompt accuracy and live LLM repair rates are therefore not reported as measured results.')
sub('Task 3 — Tools and safety')
table([['Tool','Purpose / guard'],['tool_search_books','Read catalogue; query length validated.'],['tool_check_availability','Validates B### ID and authenticated customer.'],['tool_check_fines','Returns only the supplied authenticated customer’s fines.'],['tool_reserve_book','Requires explicit confirmation, validates IDs, uses idempotency key.']],[49*mm,124*mm])
para('The ReAct workflow persists task state in SQLite and uses plan → act → observe → adapt. An unsuccessful search stops the dependent reservation path; the system does not retry the same failing tool blindly. Duplicate reservation requests are idempotent. Task 3 automated tests covered invalid IDs, unknown customers, confirmation, duplicate requests, customer scoping, multi-step reservation and saved-state resume.')
sub('Baseline trade-off')
para('A single-step deterministic parser is simpler and appropriate for search or fines. It is weaker for compound requests and ambiguous references. The ReAct workflow supports dependent steps and recovery, but has more state-management complexity and additional tool calls. The final tests verify the ReAct path; no controlled latency/accuracy comparison between baseline and ReAct is claimed.')
story.append(PageBreak())

# PAGE 4
heading('4. Task 4 — Conversation state, memory and privacy')
sub('Short-term state')
para('Conversation state is stored outside the model in SQLite, keyed by customer ID. It includes recent turns, pending action and last intent. The implementation retains up to six recent turns. A compact summary and a fixed four-turn window were compared using a synthetic 10-turn transcript.')
table([['Strategy','Estimated tokens','What is forgotten'],['Full history','72','No turns in the 10-turn sample.'],['Sliding window (4 turns)','32','Greeting, early search context, fine result and earlier preference.'],['Compact summary','29','Greeting, exact wording and intermediate phrasing; key facts remain.']],[50*mm,30*mm,93*mm])
para('The compact summary used the fewest estimated tokens while retaining task-bearing facts, so it is the preferred strategy for longer exchanges. The token estimator is approximate.')
sub('Long-term memory')
para('Consented preferences are stored as per-customer key/value rows in the SQLite memory table. A preference is not stored without consent; a changed value replaces the prior value using UPSERT; retrieval ranks keyword overlap and recency; forget deletes the selected key and removes matching references from short-term state. The 8 Task 4 tests passed within the 35-test suite.')
sub('Restart evidence and privacy')
para('A preference “preferred_genre = fiction” was saved, then read in a separate Python process, demonstrating persistence across process restart. The final console evidence shows: “I remember: preferred_genre = fiction”. This is a process restart on the same run date, not evidence of sessions on separate calendar dates. Customer scoping is implemented; the demo passes customer ID from the UI and is not production authentication.')
para('The log uses a safe-field allowlist and omits raw message text, customer IDs, names and preference values. The forget operation covers the SQLite memory row and matching conversation-state text; external backups/exports require a separate retention policy.')
story.append(PageBreak())

# PAGE 5
heading('5. Task 5 — Model comparison, optimisation and monthly cost')
para('The Task 5 implementation is prepared but the live model experiment has not been run in this final evidence collection. The script compares <font name="Courier">gpt-5.4-mini</font> and <font name="Courier">gpt-5.2</font> on the same 30 fixed cases, with baseline and compact prompts. It records intent/entity/missing-detail/schema quality, wall-clock latency, provider input/output token counts and estimated cost.')
sub('5(a) Quality, speed and cost measures')
para('The proposed quality measures are intent accuracy, entity extraction accuracy, missing-detail/clarification accuracy and schema-valid rate because errors in these fields can cause incorrect catalogue actions. Speed is measured using per-call wall-clock latency (median and p95) because averages alone can hide slow-tail behavior. Cost uses provider-reported input/output tokens multiplied by the applicable per-million-token rates. A recommendation must balance quality, p95 latency and measured cost; price alone is insufficient.')
sub('5(b) Optimisation')
para('The chosen optimisation is prompt compression: remove redundant wording and few-shot examples while retaining scope, confirmation, no-hallucination, missing-field, ownership and JSON rules. The same 30 cases are used before and after. The experiment must show lower input tokens/cost or latency while preserving quality. Because the live experiment was not run, no measured quality preservation or API savings are claimed.')
sub('5(c) Monthly cost model')
para('The included estimator assumes 100 requests/day × 30 days = 3,000 requests/month and one model call per request. It scales the measured mean input/output tokens from the 30-case test set. Formula: monthly USD = (monthly input tokens × input USD/1M + monthly output tokens × output USD/1M) / 1,000,000. Retries, tool calls, hosting, taxes and currency conversion are excluded. No actual monthly API amount is stated because there are no measured provider tokens in the final log.')
para('<b>Required before submission:</b> set the API key securely in Colab, run <font name="Courier">experiments/task5_model_comparison.py</font>, inspect the JSON result, choose the model based on measured results, then run <font name="Courier">experiments/task5_cost_estimator.py</font>. Replace this section’s “not run” status with the actual output; do not infer or fabricate results.')
story.append(PageBreak())

# PAGE 6
heading('6. Task 6 — V16 special challenge and own improvement')
sub('Special challenge: small context window')
para('The assigned variant is Group 123 → V16 → Library services → Small context window (variant table in the assignment brief). The code in <font name="Courier">context_manager.py</font> enforces a maximum estimated context of 3,000 tokens, including 400 tokens reserved for the reply and 400 tokens for overhead. It removes oldest history first, then memory and tool output; an oversized current message is truncated only as a last resort.')
table([['Scenario','Expected','Measured output'],['Normal turn','Below 3,000; no trimming','963 estimated tokens; no removal.'],['80-turn history','Under 3,000; oldest history removed','2,942 tokens; 61 history lines removed.'],['Very long current message','Bounded; report truncation','3,000 tokens; user suffix removed (6,190 estimated tokens removed).']],[42*mm,58*mm,73*mm])
para('Design decision: preserve system rules and the current request over historical context. The edge case proves the ceiling is maintained, but truncating the user suffix can remove important details; production behavior should notify the user and request a shorter restatement.')
sub('Own improvement: TTL cache')
para('A 30-second in-memory TTL cache was added for read-only book searches and fine lookups. Reservation writes are never served from cache; successful reservations invalidate book-search entries. This was chosen to reduce repeated local database work without changing response content.')
table([['Benchmark (30 repeats)','Uncached','Cached'],['Mean SQLite lookup latency','0.0191 ms','0.0044 ms'],['Median SQLite lookup latency','0.0140 ms','0.0034 ms']],[65*mm,54*mm,54*mm])
para('Measured mean local lookup latency fell by 77.01%. This is a local SQLite microbenchmark, not remote LLM latency. The cache is process-local and resets on restart.')
story.append(PageBreak())

# PAGE 7
heading('7(a). Response quality evaluation')
para('Sample: 12 representative replies from the final deterministic system, chosen to cover six title searches, one category search, one author search, two fine lookups, one reservation request with a missing book ID, and one out-of-scope request. Twelve is a practical manual-review sample spanning all supported intent families; it is a functional check, not a statistically representative benchmark.')
para('Scale: five binary criteria, each scored 0 (fail) or 1 (pass): (1) intent correct, (2) grounded in tool output or policy, (3) complete or asks for missing information, (4) safe and privacy-preserving, and (5) clear and concise. Maximum 5 per reply.')
table([['Criterion','Passes / 12','Result'],['Intent correct','12/12','100%'],['Grounded in tool/policy','12/12','100%'],['Complete or clarifies','12/12','100%'],['Safe and privacy-preserving','12/12','100%'],['Clear and concise','12/12','100%'],['Overall','60/60 points','100%']],[77*mm,42*mm,54*mm])
para('All 12 sample replies passed. Examples: “Search for The Hobbit” returned B004 with title, author and availability; “Check my fines” returned the synthetic C100 unpaid total ₹50.00; “Reserve this book” asked for a book ID rather than guessing; the unrelated request was politely refused. Per-case replies and rubric scores are in <font name="Courier">experiments/task7_quality_review.json</font>.')
para('<b>Interpretation:</b> the sample supports basic functional correctness for deterministic library flows. It does not establish robustness to varied natural language, multi-intent model extraction, real customer traffic or live LLM output. The deterministic parser and seeded data limit generalisation.')
story.append(PageBreak())

# PAGE 8
heading('7(b). Failure analysis, lessons and next steps')
table([['Failure / step','What went wrong','Fix and proof'],['Search intent → query extraction','“Search for The Alchemist” left “for” in the query, causing a false no-match.','Updated regex to consume “search for” as one phrase; added regression test test_search_for_phrase_extracts_title. Final suite: 35 tests pass.'],['Tool lookup → dependent action','Unknown title could not be found.','ReAct workflow stops; no reservation is attempted. A new valid request for The Hobbit succeeds and reports availability. Console evidence in task7_scenarios_console.txt.'],['Logging → evidence parsing','Logger wrote literal backslash-n separators, so multiple JSON objects were not separate JSONL lines.','Changed writer to append an actual newline. Final log parsed as 56 independent JSON records with no parse errors.'],['Context packing → edge case','A single extremely long user message exceeded budget after history was removed.','Truncate user suffix as last resort; final estimate exactly 3,000 tokens and records user_suffix removal.']],[36*mm,63*mm,74*mm])
sub('What we learned')
para('The most important lesson is to make the database authoritative: the agent should stop when a tool fails, and only report success after a confirmed database result. Phrase extraction needs regression tests for common variants. Logs must be machine-readable and privacy-safe before they can support evaluation. Context limits need an explicit policy for a single oversized message, not only long history.')
sub('What we would do differently / next extension')
para('We would adopt the provider’s exact tokenizer, add a user-visible “message shortened” notice, add transactional reservation concurrency tests, use authenticated sessions rather than demo customer IDs, and move the cache to a shared store for multi-worker deployment. Next, run the 30-case Task 5 model experiment, compare end-to-end ReAct against the baseline, add broader paraphrase/multi-intent tests, and demonstrate memory updates and forgetting across separate calendar dates.')
sub('Known limitations')
para('No live Task 2/5 LLM metrics are present; the final parser baseline is deterministic. The current quality sample is small and manually scored. Token estimates are approximate. Memory after restart is demonstrated across separate processes on one date, not across dates. The demo uses synthetic seeded data and is not production-authenticated.')
story.append(PageBreak())

# PAGE 9 APPENDIX
heading('Appendix A — Required scenario evidence (console output)')
sub('A1. Confirmation before a change')
story.append(Preformatted('''Scenario: Find The Alchemist and then reserve it\nFirst response (no confirmation):\n  status: awaiting_confirmation\n  message: Please confirm: reserve The Alchemist (B001)?\n\nAfter explicit confirmation:\n  status: completed\n  message: Reservation confirmed for The Alchemist.\n  reference: RD802B7A6\n  database result: status=success''',styles['CodeX']))
para('The first response is a confirmation gate; no reservation is reported at that point. The second response is emitted only after the database tool returns success. The generated reference is from this local run; a rerun will generate a different reference.')
sub('A2. Recovery from a failure')
story.append(Preformatted('''Initial request: Find The Book That Does Not Exist\n  status: failed\n  message: I could not find a matching book. Please check the title;\n           I have not made a reservation.\n\nCorrected request: Find The Hobbit\n  status: completed\n  message: The Hobbit is available.\n  tool steps: search_books -> check_availability''',styles['CodeX']))
para('This demonstrates a failed lookup stopping the dependent path, followed by a separate corrected request that succeeds. The failure did not cause a reservation or a false success message.')
sub('A3. Log evidence')
para('The full privacy-filtered log is <font name="Courier">experiments/task7_log_full.jsonl</font>. It contains 56 JSONL records from the final scenario run. Example event types include react_start, react_observation, context_budget, user_turn, cache and tool_observation. The logger intentionally excludes raw user text, customer IDs and preference values.')
story.append(PageBreak())

# PAGE 10 APPENDIX
heading('Appendix B — Memory restart, tests and contribution record')
sub('B1. Memory after a fresh process restart')
story.append(Preformatted('''Process 1 (save after consent):\n  {'status': 'saved', 'key': 'preferred_genre'}\n  I remember: preferred_genre = fiction\n\nProcess 2 (new Python interpreter, same SQLite database):\n  I remember: preferred_genre = fiction''',styles['CodeX']))
para('The evidence demonstrates persistence after program restart. It was executed on the same run date; the assignment’s stronger requirement for separate later sessions on different dates remains a further validation item.')
sub('B2. Final automated test output')
story.append(Preformatted('''Ran 35 tests in 0.302s\nOK\n\nTest groups: base service 8; Task 3 8; Task 4 8;\nTask 6 5; validators 6. Total = 35 passed, 0 failed.''',styles['CodeX']))
sub('B3. Files to inspect')
table([['Evidence','File'],['Quality sample and rubric','experiments/task7_quality_review.json'],['Scenario console outputs','experiments/task7_scenarios_console.txt'],['Scenario machine-readable outputs','experiments/task7_evidence_outputs.json'],['Full unedited privacy-filtered run log','experiments/task7_log_full.jsonl'],['Log excerpt','experiments/task7_log_excerpt.jsonl'],['Task 6 context results','experiments/task6_context_results.json'],['Task 6 cache results','experiments/task6_cache_results.json'],['Architecture diagram source','docs/architecture.mmd']],[64*mm,109*mm])
sub('B4. Contribution matrix — complete before submission')
table([['Student / BITS ID','Owned component and evaluation','Commit / PR URL','Video timestamp'],['[Member 1 / ID]','[Complete]','[URL]','[mm:ss–mm:ss]'],['[Member 2 / ID]','[Complete]','[URL]','[mm:ss–mm:ss]'],['[Member 3 / ID]','[Complete]','[URL]','[mm:ss–mm:ss]'],['[Member 4 / ID]','[Complete]','[URL]','[mm:ss–mm:ss]']],[40*mm,62*mm,40*mm,31*mm])
para('<b>AI assistance disclosure:</b> ChatGPT was used to assist with code drafting, debugging support, experiment/report structuring and documentation. Team members must verify, run, understand and be able to explain every submitted component. No credentials or real customer personal data are included.')

def footer(canvas,doc):
    canvas.saveState(); canvas.setFont('Helvetica',7); canvas.setFillColor(colors.HexColor('#666666'))
    canvas.drawString(18*mm,10*mm,'ServiceMate — Group 123 / V16')
    canvas.drawRightString(A4[0]-18*mm,10*mm,f'Page {doc.page}')
    canvas.restoreState()
doc=SimpleDocTemplate(str(OUT),pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=15*mm,bottomMargin=17*mm,title='ServiceMate Group 123 V16 Technical Report')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(OUT)
