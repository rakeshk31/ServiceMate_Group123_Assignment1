"""Stress-test the V16 3,000-token context challenge and save auditable evidence."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pathlib import Path
from context_manager import build_context

cases = [
    ('normal_turn', 'Find books about AI', '\n'.join('turn '+str(i) for i in range(8)), 'genre: technology', '2 matching book records'),
    ('long_history_edge', 'Check my fines', '\n'.join('historical turn '+str(i)+' details '*50 for i in range(80)), 'genre: fiction\nformat: paperback', 'fine records: 1'),
    ('very_long_current_message_edge', 'Please search ' + ('very detailed request '*1500), '', '', ''),
]
results=[]
for name,user,history,memory,tools in cases:
    _,total,report=build_context(user,history,memory,tools)
    results.append({'case':name,**report})
out=Path(__file__).with_name('task6_context_results.json')
out.write_text(json.dumps(results,indent=2),encoding='utf-8')
print(json.dumps(results,indent=2))
print('Saved:',out)
