"""Run all offline-safe project validation and deterministic evidence scripts."""
from __future__ import annotations
import subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
commands=[
 [sys.executable,'-m','unittest','discover','-s','tests','-v'],
 [sys.executable,'experiments/short_term_memory_compare.py'],
 [sys.executable,'experiments/token_budget_compare.py'],
 [sys.executable,'experiments/task6_context_stress.py'],
 [sys.executable,'experiments/task6_cache_benchmark.py'],
]
for i,cmd in enumerate(commands,1):
 print(f'\n===== OFFLINE CHECK {i}/{len(commands)}: {" ".join(cmd[1:])} =====',flush=True)
 result=subprocess.run(cmd,cwd=ROOT)
 if result.returncode:
  raise SystemExit(f'FAILED: {cmd}; exit={result.returncode}')
print('\nALL OFFLINE-SAFE CHECKS COMPLETED. Inspect generated evidence files before using results in the report.')
