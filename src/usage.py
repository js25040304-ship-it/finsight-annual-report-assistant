"""Request-local DeepSeek accounting. No prompt, key or response is recorded."""
from contextvars import ContextVar
from contextlib import contextmanager

_current = ContextVar('usage', default=None)


@contextmanager
def collect():
    stats = dict(calls=0, prompt=0, completion=0, cached=0, missing=0)
    token = _current.set(stats)
    try:
        yield stats
    finally:
        _current.reset(token)


def begin():
    stats = _current.get()
    if stats is not None:
        stats['calls'] += 1
        stats['missing'] += 1


def record(usage):
    stats = _current.get()
    if stats is None or not isinstance(usage, dict):
        return
    prompt, completion = usage.get('prompt_tokens'), usage.get('completion_tokens')
    if any(type(v) is not int or v < 0 for v in (prompt, completion)):
        return
    cached = usage.get('prompt_cache_hit_tokens')
    if type(cached) is not int or not 0 <= cached <= prompt or stats['cached'] is None:
        stats['cached'] = None
    else:
        stats['cached'] += cached
    stats['prompt'] += prompt
    stats['completion'] += completion
    stats['missing'] -= 1
