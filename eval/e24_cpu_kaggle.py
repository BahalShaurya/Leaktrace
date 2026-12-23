"""E24b: Qwen3.5 4B, 4-bit, on a processor only (llama.cpp). One part per notebook.
Parts c and d need a private dataset with the twelve E20 quiz pages (page_00.jpg to page_11.jpg)."""
import base64, collections, glob, hashlib, io, json, os, re, subprocess, time, urllib.request
PART = "e"      # a to e: push one private Kaggle notebook per part, no GPU
JOBS = {"a": [("photo", 0, 10, 1280)], "b": [("photo", 10, 19, 1280)], "c": [("page", 0, 6, 1600)], "d": [("page", 6, 12, 1600)], "e": [("photo", 0, 5, 1800), ("photo", 0, 5, 1024)]}[PART]
from PIL import Image, ImageOps
from huggingface_hub import hf_hub_download, snapshot_download
PROMPT = ("Transcribe all the handwritten text in this image exactly as written, line by line. Keep the writer's spelling mistakes. "
          "Do not correct, explain or add anything. Output only the text.")
def norm(t): return " ".join(re.sub(r"[^a-z0-9 ]+", " ", t.lower()).split())
def truth(jpg):
    return collections.Counter(norm(" ".join(w["text"] for w in json.load(open(jpg[:-4] + ".json", encoding="utf8")) if w.get("type") == "H" and not w["text"].startswith("%"))).split())
R, V = "unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523"
files = [hf_hub_download(R, f, revision=V, local_dir="/tmp/m") for f in ("Qwen3.5-4B-Q4_K_M.gguf", "mmproj-F16.gguf")]
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    return h.hexdigest()
assert [sha(f)[:8] for f in files] == ["00fe7986", "cd88edcf"]
os.makedirs("/tmp/l", exist_ok=True)
urllib.request.urlretrieve("https://github.com/ggml-org/llama.cpp/releases/download/b13638/llama-b13638-bin-ubuntu-x64.tar.gz", "/tmp/l.tgz")
subprocess.run(["tar", "xzf", "/tmp/l.tgz", "-C", "/tmp/l"], check=True)
exe = glob.glob("/tmp/l/**/llama-server", recursive=True)[0]
print(subprocess.run("lscpu | grep -E 'Model name|^CPU\\(s\\)|avx512_vnni' | cut -c1-90; free -g | head -2", shell=True, capture_output=True, text=True).stdout, flush=True)
log = open("/kaggle/working/server.log", "w")
srv = subprocess.Popen([exe, "-m", files[0], "--mmproj", files[1], "-c", "6144", "-np", "1", "-t", str(os.cpu_count()), "--port", "8099", "--image-max-tokens", "4096"],
                       stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "LD_LIBRARY_PATH": os.path.dirname(exe)})
for _ in range(120):
    try: urllib.request.urlopen("http://127.0.0.1:8099/health"); break
    except Exception:
        assert srv.poll() is None, open("/kaggle/working/server.log").read()[-2000:]
        time.sleep(2)
for go in range(6):
    try: snapshot_download("aryaman27/goodnotes-handwritten-dataset", repo_type="dataset", revision="904297760a9fec813fdc1ecb5f8055cb1ca03550", local_dir="/tmp/g", allow_patterns=["test_data/test/*"]); break
    except Exception as e:
        if go == 5: raise
        print('retry', repr(e)[:80], flush=True); time.sleep(15)
photos = sorted(glob.glob("/tmp/g/test_data/test/*.jpg"))[3::9]; quiz = sorted(glob.glob("/kaggle/input/**/page_*.jpg", recursive=True))
assert len(photos) == 19 and (len(quiz) == 12 or PART not in "cd")
rows = []
for kind, a, b, side in JOBS:
    for p in (photos if kind == "photo" else quiz)[a:b]:
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); im.thumbnail((side, side)); f = io.BytesIO(); im.save(f, "JPEG", quality=95)
        body = dict(messages=[dict(role="user", content=[dict(type="image_url", image_url=dict(url="data:image/jpeg;base64," + base64.b64encode(f.getvalue()).decode())), dict(type="text", text=PROMPT)])],
                    temperature=0, max_tokens=900, cache_prompt=False, chat_template_kwargs=dict(enable_thinking=False))
        t = time.time(); d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1500))
        text = d["choices"][0]["message"]["content"] or ""; row = dict(page=os.path.basename(p), side=side, text=text, s=round(time.time() - t, 1), tokens=d["usage"]["completion_tokens"], prompt=d["usage"]["prompt_tokens"], why=d["choices"][0]["finish_reason"])
        if kind == "photo":
            w, g = truth(p), collections.Counter(norm(text).split()); row |= dict(n=sum(w.values()), right=sum((w & g).values()), extra=sum(g.values()) - sum((w & g).values()))
        rows.append(row); json.dump(rows, open(f"/kaggle/working/cpu_{PART}.json", "w"), ensure_ascii=False, indent=1)
        print("ROW", {k: v for k, v in row.items() if k != "text"}, flush=True)
print("PEAK MEMORY", re.search(r"VmHWM:\s+(\d+)", open(f"/proc/{srv.pid}/status").read())[1], "kB"); srv.kill()
