"""Compare uncached and cached identical read-only lookups; report measured local timings."""
import json, statistics, time
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from servicemate import connect, search_books, cached_search_books
from read_cache import invalidate

c=connect(); query='The Alchemist'; repeats=30
uncached=[]
for _ in range(repeats):
    t=time.perf_counter(); search_books(c,query); uncached.append((time.perf_counter()-t)*1000)
invalidate()
cached=[]
# first call warms cache; subsequent calls measure cache hits
cached_search_books(c,query)
for _ in range(repeats):
    t=time.perf_counter(); cached_search_books(c,query); cached.append((time.perf_counter()-t)*1000)
c.close()
result={
 'lookup':'search_books: The Alchemist', 'repeats':repeats,
 'uncached_mean_ms':round(statistics.mean(uncached),4),
 'cached_mean_ms':round(statistics.mean(cached),4),
 'uncached_median_ms':round(statistics.median(uncached),4),
 'cached_median_ms':round(statistics.median(cached),4),
 'mean_latency_reduction_percent':round((1-statistics.mean(cached)/statistics.mean(uncached))*100,2) if statistics.mean(uncached)>0 else None,
 'note':'Local SQLite microbenchmark; does not measure network LLM latency.'
}
out=Path(__file__).with_name('task6_cache_results.json'); out.write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2)); print('Saved:',out)
