"""Accounts and sessions.  Accounts live in a JSON file that holds salted scrypt hashes, never passwords.

    python -m api.auth add <name> --role preparer|investigator|both      (asks for the password)
    python -m api.auth list | remove <name> | default      (default: admin / 1234 if there are no accounts)
"""
from __future__ import annotations
import os, json, time, hmac, hashlib, secrets, threading, argparse, getpass, re
from fastapi import HTTPException, Request

ROLES = ("preparer", "investigator")
COOKIE, SESSION_S = "leaktrace_session", 8 * 3600
MAX_FAILS, FAIL_WINDOW_S = 5, 300
_SESS: dict[str, dict] = {}
_FAILS: dict[str, list[float]] = {}
_LOCK = threading.Lock()

def users_path(): return os.environ.get("LEAKTRACE_USERS", "secrets/users.json")

def load_users() -> dict:
    try:
        with open(users_path(), encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError:
        return {}

def _save(users):
    p = users_path(); os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(users, f, indent=1)
    os.replace(p + ".tmp", p)

def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2 ** 15, r=8, p=1, maxmem=2 ** 26).hex()

def add_user(name: str, password: str, roles: list[str]):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", name): raise ValueError("user name: letters, digits, . _ - only (max 40)")
    if len(password) < 10: raise ValueError("password must be at least 10 characters")
    if not roles or set(roles) - set(ROLES): raise ValueError(f"roles must be from {ROLES}")
    users = load_users(); salt = secrets.token_bytes(16)
    users[name] = dict(salt=salt.hex(), hash=_hash(password, salt), roles=list(roles)); _save(users)

DEFAULT_USER, DEFAULT_PASSWORD = "admin", "1234"

def ensure_default_admin() -> bool:
    """Owner's demo choice: with no accounts at all, create admin / 1234 with both roles.
    ponytail: weak on purpose, fine on localhost only; add a password-change screen before any shared use."""
    with _LOCK:
        if load_users(): return False
        salt = secrets.token_bytes(16)
        _save({DEFAULT_USER: dict(salt=salt.hex(), hash=_hash(DEFAULT_PASSWORD, salt), roles=list(ROLES))})
    return True

def login(name: str, password: str) -> tuple[str, dict]:
    """-> (session token, session).  401 on bad credentials, 429 after repeated failures for one name."""
    now = time.time(); known = load_users().get(name); slot = name if known else ""      # unknown names share one counter
    with _LOCK:
        recent = [t for t in _FAILS.get(slot, []) if now - t < FAIL_WINDOW_S]; _FAILS[slot] = recent
        if len(recent) >= MAX_FAILS: raise HTTPException(429, "too many failed sign-ins; wait 5 minutes")
        recent.append(now)                                  # counted up front so parallel guesses cannot slip through
    u = known or dict(salt="00" * 16, hash="", roles=[])    # hash anyway: same timing for unknown names
    if not hmac.compare_digest(_hash(password, bytes.fromhex(u["salt"])), u["hash"]):
        raise HTTPException(401, "wrong user name or password")
    tok = secrets.token_urlsafe(32)
    with _LOCK:
        _FAILS.pop(slot, None)
        for k in [k for k, s in _SESS.items() if s["expires"] < now]: del _SESS[k]
        _SESS[tok] = dict(user=name, expires=now + SESSION_S)
    return tok, dict(user=name, roles=u["roles"])

def logout(tok: str | None):
    with _LOCK: _SESS.pop(tok or "", None)

def current(request: Request) -> dict:
    """Dependency: the signed-in user.  Roles are re-read each time, so removing an account takes effect at once."""
    with _LOCK: s = _SESS.get(request.cookies.get(COOKIE, ""))
    u = load_users().get(s["user"]) if s and s["expires"] >= time.time() else None
    if u is None: raise HTTPException(401, "please sign in")
    return dict(user=s["user"], roles=u["roles"])

def need(role: str):
    def dep(request: Request) -> dict:
        me = current(request)
        if role not in me["roles"]: raise HTTPException(403, f"this needs the {role} role")
        return me
    return dep

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("add"); a.add_argument("name"); a.add_argument("--role", choices=[*ROLES, "both"], required=True)
    sp.add_parser("list"); sp.add_parser("default"); r = sp.add_parser("remove"); r.add_argument("name"); x = ap.parse_args()
    if x.cmd == "add":
        pw = getpass.getpass("Password (10+ characters): ")
        if pw != getpass.getpass("Again: "): raise SystemExit("passwords do not match")
        try: add_user(x.name, pw, list(ROLES) if x.role == "both" else [x.role])
        except ValueError as e: raise SystemExit(str(e))
        print("saved", x.name)
    elif x.cmd == "default":
        if ensure_default_admin(): print(f"No account yet: created {DEFAULT_USER} / {DEFAULT_PASSWORD} (both roles).")
    elif x.cmd == "list":
        for n, u in load_users().items(): print(n, ", ".join(u["roles"]))
    else:
        users = load_users()
        if users.pop(x.name, None) is None: raise SystemExit("no such user")
        _save(users); print("removed", x.name)
