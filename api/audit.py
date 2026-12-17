"""Append-only activity log.  Every entry includes the hash of the previous one, so editing, inserting or removing an earlier
entry breaks the chain.

    python -m api.audit verify [path]

Limit: someone who can write the file can rebuild the whole chain or cut entries off the end.  `verify` prints the entry count
and last hash; keep a copy of those somewhere else to detect that too."""
from __future__ import annotations
import os, sys, json, time, hashlib, threading

_LOCK = threading.Lock()
GENESIS = "0" * 64

def _digest(e: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in e.items() if k != "hash"}, sort_keys=True, ensure_ascii=True).encode()).hexdigest()

def _last(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0: return 0, GENESIS
    with open(path, "rb") as f:
        size = f.seek(0, 2); f.seek(max(0, size - 65536)); e = json.loads(f.read().splitlines()[-1])
    return e["n"], e["hash"]

def record(path: str, user: str, action: str, **details):
    """Never pass secret keys or passwords in `details`."""
    with _LOCK:
        n, prev = _last(path)
        e = dict(n=n + 1, time=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), user=user, action=action, details=details, prev=prev)
        e["hash"] = _digest(e)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(e, sort_keys=True) + "\n"); f.flush(); os.fsync(f.fileno())

def verify(path: str) -> tuple[bool, int, str]:
    """-> (chain intact, number of good entries, last good hash)"""
    prev, n = GENESIS, 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                e = json.loads(line)
                if e["prev"] != prev or e["n"] != n + 1 or e["hash"] != _digest(e): return False, n, prev
            except (ValueError, KeyError, TypeError): return False, n, prev
            prev, n = e["hash"], n + 1
    return True, n, prev

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "verify": raise SystemExit(__doc__)
    p = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.environ.get("LEAKTRACE_DATA", "outputs/cases"), "audit.jsonl")
    ok, n, h = verify(p); print(("OK" if ok else f"BROKEN after entry {n}") + f": {n} good entries, last hash {h}"); sys.exit(0 if ok else 1)
