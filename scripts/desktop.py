"""Lifetime-bound, loopback-only server for the Electron window."""
import hmac
import os
import secrets
import socket
import sys
import tempfile
import threading
from contextlib import nullcontext

import uvicorn
from fastapi import FastAPI, Form, HTTPException, Request, Response


def desktop(token):
    from api import auth, main
    auth.ensure_default_admin()
    shell = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    lock = threading.Lock()

    @shell.middleware("http")
    async def private(request: Request, call_next):
        if not hmac.compare_digest(request.headers.get("x-leaktrace-desktop", "").encode(), token.encode()):
            return Response(status_code=403)
        return await call_next(request)

    @shell.get("/api/health")
    def ready():
        return dict(ok=True, setup=not bool(auth.load_users()))

    @shell.post("/api/desktop/setup")
    def setup(response: Response, user: str = Form(..., max_length=40),
              password: str = Form(..., min_length=10, max_length=200)):
        with lock:
            if auth.load_users():
                raise HTTPException(409, "An account already exists. Please sign in.")
            try:
                auth.add_user(user, password, list(auth.ROLES))
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        return main.login(response, user, password)

    shell.mount("/", main.app)
    return shell


def start():
    token = secrets.token_hex(32)
    app = desktop(token)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))

        def watch_window():
            sys.stdin.buffer.readline()
            server.should_exit = True

        threading.Thread(target=watch_window, daemon=True).start()
        print("LEAKTRACE_READY", sock.getsockname()[1], token, flush=True)
        server.run(sockets=[sock])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() if "--self-test" in sys.argv else nullcontext() as tmp:
        if tmp:
            os.environ["LEAKTRACE_DATA"] = os.path.join(tmp, "cases")
            os.environ["LEAKTRACE_USERS"] = os.path.join(tmp, "accounts.json")
        start()
