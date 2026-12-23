"""Optional best-quality handwriting reader: Qwen3.5 4B (Apache 2.0), 4-bit, run by llama.cpp (MIT) on the processor only.

On 19 real handwriting photos it read 93% of words, against 69% for TrOCR (E24, docs/WORKLOG.md). It is a language model:
a wrong word can look right ("buildings" became "bridges"), so a person still compares the text with the photo.
It never sees the exam, the key or the centres. scripts/get_handwriting_model.py best fetches it; not in git.
"""
import base64
import ctypes
from functools import lru_cache
import json
import math
import os
import secrets
import signal
import socket
import subprocess
import tempfile
import time
import urllib.request

import cv2

from decode.handwriting import place, sha256

FOLDER = place("best")
FILES = {
    "Qwen3.5-4B-Q4_K_M.gguf": "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4",
    "mmproj-F16.gguf": "cd88edcf8d031894960bb0c9c5b9b7e1fea6ebee02b9f7ce925a00d12891f864",
}
RUNNER = "llama-server.exe" if os.name == "nt" else "llama-server"
THREADS = int(os.environ.get("LEAKTRACE_READER_THREADS") or min(6, max(1, (os.cpu_count() or 2) // 2)))
SIDE = 1280             # long side of the photo in pixels; 1800 took 2.6 times as long for about 1% more words
MEMORY = 8 * 2 ** 20    # kB that must be free; the model peaks at 7.1 GB
UNSURE = .80            # a line is flagged when any piece of a word was read with less probability; on 30 quiz lines this marked 5 of 6 wrong ones and 7 of 24 right ones
PROMPT = ("Transcribe all the handwritten text in this image exactly as written, line by line. Keep the writer's spelling mistakes. "
          "Do not correct, explain or add anything. Output only the text.")


@lru_cache(maxsize=1)
def installed():
    """(runner, model, image part), checked once per process. Raises FileNotFoundError when the files were not fetched."""
    runner = next(iter(sorted(FOLDER.glob("runner/**/" + RUNNER))), None)
    if runner is None or not all((FOLDER / name).exists() for name in FILES):
        raise FileNotFoundError("best-quality reader")
    for name, expected in FILES.items():
        if sha256(FOLDER / name) != expected:
            raise ValueError("Unexpected handwriting model checksum.")
    return runner, *(FOLDER / name for name in FILES)


def _child():
    """Linux only: low priority, and the model dies with LeakTrace instead of holding 7 GB."""
    os.nice(10)
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)      # PR_SET_PDEATHSIG


def _free_memory():
    try: return int(next(l for l in open("/proc/meminfo") if l.startswith("MemAvailable")).split()[1])
    except (OSError, StopIteration): return None


def split(tokens):
    """[(text, probability)] pieces to lines. A line is as sure as its least sure letter or digit."""
    rows, text, low = [], "", 1.
    for piece, p in [*tokens, ("\n", 1.)]:
        for i, part in enumerate(piece.split("\n")):
            if i:
                if text.strip(): rows.append(dict(text=text.strip(), uncertain=low < UNSURE))
                text, low = "", 1.
            text += part
            if any(c.isalnum() for c in part): low = min(low, p)
    return rows


def read(image):
    """Lines of an upright page. The model runs only for this call.
    ponytail: every page pays the start-up; keep it running between pages if long scripts become common."""
    runner, model, eyes = installed()
    free = _free_memory()
    if free is not None and free < MEMORY:
        raise ValueError(f"The best-quality read needs 8 GB of free memory and {free / 2 ** 20:.1f} GB is free. Close other programs or use the thorough read.")
    scale = min(1, SIDE / max(image.shape[:2]))
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else image
    photo = base64.b64encode(cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]).decode()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    secret, url = secrets.token_hex(16), f"http://127.0.0.1:{port}"
    # leaktrace.sh limits OpenMP to one thread for Tesseract; inherited here it made a page take 322 s instead of about 50.
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("OMP_")}, "LD_LIBRARY_PATH": str(runner.parent), "LLAMA_API_KEY": secret, "CUDA_VISIBLE_DEVICES": "-1"}
    extra = dict(creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == "nt" else dict(preexec_fn=_child)
    with tempfile.TemporaryFile() as log:
        server = subprocess.Popen([str(runner), "-m", str(model), "--mmproj", str(eyes), "-c", "6144", "-np", "1", "-ngl", "0", "-t", str(THREADS), "-tb", str(THREADS),
                                   "--host", "127.0.0.1", "--port", str(port)], stdout=log, stderr=subprocess.STDOUT, env=env, **extra)
        try:
            for _ in range(600):
                if server.poll() is not None:
                    log.seek(0)
                    print(log.read()[-2000:].decode("utf8", "replace"), flush=True)
                    raise ValueError("The best-quality reader could not start. Use the thorough read.")
                try:
                    urllib.request.urlopen(url + "/health", timeout=2).close()
                    break
                except OSError: time.sleep(.5)
            else: raise ValueError("The best-quality reader took too long to start. Use the thorough read.")
            body = dict(messages=[dict(role="user", content=[dict(type="image_url", image_url=dict(url="data:image/jpeg;base64," + photo)), dict(type="text", text=PROMPT)])],
                        temperature=0, max_tokens=1600, logprobs=True, chat_template_kwargs=dict(enable_thinking=False))
            ask = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + secret})
            try:
                with urllib.request.urlopen(ask, timeout=900) as answer: choice = json.load(answer)["choices"][0]
            except OSError as exc: raise ValueError("The best-quality reader stopped. Use the thorough read.") from exc
        finally:
            server.kill()
            server.wait()
    pieces = [(bytes(t["bytes"]) if t.get("bytes") else t["token"].encode(), math.exp(t["logprob"])) for t in (choice.get("logprobs") or {}).get("content") or []]
    # A letter can be spread over two tokens, so undecodable bytes are dropped here and the text itself comes from the answer.
    rows = split([(b.decode("utf8", "ignore"), p) for b, p in pieces])
    lines = [l.strip() for l in choice["message"]["content"].splitlines() if l.strip()]
    if len(rows) != len(lines): rows = [dict(uncertain=True)] * len(lines)
    result = [dict(text=l, uncertain=r["uncertain"]) for l, r in zip(lines, rows)]
    if result and choice["finish_reason"] == "length": result[-1]["uncertain"] = True
    return result
