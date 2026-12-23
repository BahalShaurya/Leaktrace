"""Local mock-only server for scripts/smoke_web.py. Never uses the real accounts or cases."""
import os
import tempfile
from pathlib import Path

import uvicorn


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="leaktrace-browser-") as tmp:
        os.environ["LEAKTRACE_DATA"] = str(Path(tmp) / "cases")
        os.environ["LEAKTRACE_USERS"] = str(Path(tmp) / "users.json")
        os.environ.pop("LEAKTRACE_HTTPS", None)
        from api import auth
        auth.add_user("demo", "browser-demo-only", ["investigator", "preparer"])
        uvicorn.run("api.main:app", host="127.0.0.1", port=int(os.environ.get("SMOKE_PORT", 8127)))
