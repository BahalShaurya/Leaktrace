"""Every test run uses its own data folder and account file, never the real ones."""
import os, tempfile
_tmp = tempfile.mkdtemp(prefix="leaktrace-test-")
os.environ["LEAKTRACE_DATA"] = os.path.join(_tmp, "cases")
os.environ["LEAKTRACE_USERS"] = os.path.join(_tmp, "users.json")
os.environ.pop("LEAKTRACE_ALPHA", None); os.environ.pop("LEAKTRACE_HTTPS", None)
