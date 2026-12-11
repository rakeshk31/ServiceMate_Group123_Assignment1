"""Hard-bounded context packing for ServiceMate V16 (3,000 tokens incl. reply reserve)."""
from __future__ import annotations
from servicemate import MAX_CONTEXT, SYSTEM_PROMPT, tok, log

REPLY_RESERVE = 400
OVERHEAD_RESERVE = 400

def _drop_oldest_line(parts, key):
    value = parts.get(key, '')
    if not value:
        return 0
    lines = value.splitlines()
    if len(lines) > 1:
        removed = lines.pop(0)
        parts[key] = '\n'.join(lines)
        return tok(removed)
    parts[key] = ''
    return tok(value)

def build_context(user, history='', memory='', tool_results=''):
    """Return packed sections, estimated token total and a content-free cut report.

    Priority: retain current user request and system rules; discard oldest history,
    then memory, then tool output. If necessary, truncate the left side of the
    current request as a last resort. The reply and overhead reserves are fixed.
    """
    parts = {
        'system': SYSTEM_PROMPT,
        'user': user or '',
        'history': history or '',
        'memory': memory or '',
        'tools': tool_results or '',
        'reply_reserve': ' ' * (REPLY_RESERVE * 4),
        'overhead_reserve': ' ' * (OVERHEAD_RESERVE * 4),
    }
    removed = []
    removed_tokens = {k: 0 for k in ('history', 'memory', 'tools', 'user', 'system')}
    def total():
        return sum(tok(v) for v in parts.values())

    for key in ('history', 'memory', 'tools'):
        while total() > MAX_CONTEXT and parts[key]:
            n = _drop_oldest_line(parts, key)
            removed_tokens[key] += n
            removed.append(key)

    # Preserve the beginning of the current request (usually its intent) if an
    # extreme input still exceeds the limit after lower-priority context is removed.
    if total() > MAX_CONTEXT and parts['user']:
        old = parts['user']
        other_tokens = sum(tok(v) for k, v in parts.items() if k != 'user')
        max_user_chars = max(1, (MAX_CONTEXT - other_tokens) * 4)
        parts['user'] = old[:max_user_chars]
        removed_tokens['user'] += tok(old[len(parts['user']):])
        removed.append('user_suffix')

    while total() > MAX_CONTEXT and parts['system']:
        old = parts['system']
        cut_chars = min(len(old), max(4, (total() - MAX_CONTEXT) * 4))
        parts['system'] = old[cut_chars:]
        removed_tokens['system'] += tok(old[:cut_chars])
        removed.append('system_prefix')

    used = {k: tok(v) for k, v in parts.items()}
    report = {
        'max_tokens': MAX_CONTEXT,
        'estimated_tokens': total(),
        'reply_reserve_tokens': REPLY_RESERVE,
        'overhead_reserve_tokens': OVERHEAD_RESERVE,
        'used_by_part': used,
        'removed_sections': removed,
        'removed_tokens_by_section': removed_tokens,
        'within_budget': total() <= MAX_CONTEXT,
    }
    log({'type': 'context_budget', **report, 'removed': removed})
    return parts, total(), report
