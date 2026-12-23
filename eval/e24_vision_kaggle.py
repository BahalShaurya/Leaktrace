"""E24: compare open vision models on public GNHK handwriting photos (CC BY 4.0).

Runs on Kaggle (two T4 GPUs), NOT on the owner's laptop: a GPU run there shut the machine down.
It downloads the photos itself; no project files are uploaded. Results: docs/WORKLOG.md, 23 December 2026.
"""
import collections, glob, json, os, re, subprocess, sys, time
OUT, DATA = "/kaggle/working", "/tmp/gnhk"
REPO, REV = "aryaman27/goodnotes-handwritten-dataset", "904297760a9fec813fdc1ecb5f8055cb1ca03550"
MODELS = ["Qwen/Qwen3-VL-8B-Instruct", "datalab-to/chandra-ocr-2", "Qwen/Qwen3.5-4B", "Qwen/Qwen3-VL-4B-Instruct", "PaddlePaddle/PaddleOCR-VL-1.6"]
PROMPT = ("Transcribe all the handwritten text in this image exactly as written, line by line. Keep the writer's spelling mistakes. "
          "Do not correct, explain or add anything. Output only the text.")
MINUTES = 30      # per model

def norm(t): return " ".join(re.sub(r"[^a-z0-9 ]+", " ", t.lower()).split())
def truth(jpg):
    words = json.load(open(jpg[:-4] + ".json", encoding="utf8"))
    return collections.Counter(norm(" ".join(w["text"] for w in words if w.get("type") == "H" and not w["text"].startswith("%"))).split())
def score(text, want):
    got = collections.Counter(norm(re.sub(r"<[^>]+>", " ", text)).split()); right = sum((got & want).values())
    return right, sum(got.values()) - right
def pages(folder):
    p = sorted(glob.glob(folder + "/*.jpg"))
    return p[3::9] + p[0::9] + p[6::9]      # the first 19 are the pages the current reader was scored on

def work(name):
    import torch
    from PIL import Image, ImageOps
    from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
    prompt, limit = PROMPT, 900
    if "chandra" in name:
        from chandra.prompts import PROMPT_MAPPING
        prompt, limit = PROMPT_MAPPING["ocr"], 2400
    if "Paddle" in name: prompt = "OCR:"
    proc = AutoProcessor.from_pretrained(name)
    def load(dtype):
        kw = dict(quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype)) if "8B" in name else {}
        return AutoModelForImageTextToText.from_pretrained(name, dtype=dtype, device_map={"": 0}, **kw).eval()
    def read(model, jpg):
        im = ImageOps.exif_transpose(Image.open(jpg)).convert("RGB"); im.thumbnail((1800, 1800))
        msg = [dict(role="user", content=[dict(type="image", image=im), dict(type="text", text=prompt)])]
        extra = dict(enable_thinking=False) if "Qwen3.5" in name or "chandra" in name else {}
        x = proc.apply_chat_template(msg, add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt", **extra).to(model.device)
        if "pixel_values" in x: x["pixel_values"] = x["pixel_values"].to(model.dtype)
        with torch.inference_mode(): y = model.generate(**x, max_new_tokens=limit, do_sample=False)
        y = y[0, x["input_ids"].shape[1]:]
        return proc.decode(y, skip_special_tokens=True), len(y)
    todo, rows, path = pages(DATA + "/test_data/test"), {}, f"{OUT}/{name.split('/')[1]}.json"
    model, start = load(torch.float16), time.time()
    text, _ = read(model, todo[0])
    if score(text, truth(todo[0]))[0] < 3:      # half precision can overflow
        print(name, "retry in bfloat16, got", repr(text[:80]), flush=True); del model; torch.cuda.empty_cache(); model = load(torch.bfloat16)
    for jpg in todo:
        if time.time() - start > 60 * MINUTES: break
        t = time.time(); want = truth(jpg)
        try: text, n = read(model, jpg)
        except torch.cuda.OutOfMemoryError: torch.cuda.empty_cache(); text, n = "", -1
        r, x = score(text, want)
        rows[os.path.basename(jpg)] = dict(text=text, right=r, extra=x, n=sum(want.values()), tokens=n, cut=n >= limit, s=round(time.time() - t, 1))
        json.dump(rows, open(path, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    report(name, rows)

def report(name, rows):
    for label, part in (("first 19", list(rows.values())[:19]), ("all", list(rows.values()))):
        n = sum(r["n"] for r in part) or 1
        print(f"RESULT {name} | {label}: {len(part)} pages, words right {100 * sum(r['right'] for r in part) / n:.1f}%, extra {100 * sum(r['extra'] for r in part) / n:.1f}%, "
              f"pages at 90%+ {sum(r['right'] >= .9 * r['n'] for r in part)}, cut off {sum(r['cut'] for r in part)}, {sum(r['s'] for r in part) / max(1, len(part)):.0f} s/page", flush=True)

if __name__ == "__main__":
    if os.environ.get("ONE"): work(os.environ["ONE"]); sys.exit()
    pip = [sys.executable, "-m", "pip", "install", "-q"]
    subprocess.run(pip + ["-U", "transformers>=5.2", "accelerate", "bitsandbytes", "huggingface_hub"], check=True)
    subprocess.run(pip + ["--no-deps", "chandra-ocr"], check=False)
    subprocess.run(pip + ["pydantic-settings", "markdownify<2", "filetype", "python-dotenv"], check=False)
    from huggingface_hub import snapshot_download
    snapshot_download(REPO, repo_type="dataset", revision=REV, local_dir=DATA, allow_patterns=["test_data/test/*"])
    assert len(glob.glob(DATA + "/test_data/test/*.jpg")) == 172
    import torch; gpus = torch.cuda.device_count(); print("GPUs", gpus, torch.cuda.get_device_name(0), flush=True)
    queue, running = list(MODELS), {}
    while queue or running:
        for g in range(gpus):
            if g not in running and queue:
                m = queue.pop(0); print("start", m, "on", g, flush=True)
                running[g] = (m, subprocess.Popen([sys.executable, __file__] if "__file__" in globals() else [sys.executable, "run.py"], env={**os.environ, "ONE": m, "CUDA_VISIBLE_DEVICES": str(g)}))
        time.sleep(5)
        for g, (m, p) in list(running.items()):
            if p.poll() is not None: print("done", m, "exit", p.returncode, flush=True); del running[g]
