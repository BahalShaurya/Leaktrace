"""Fetch an optional handwriting reader into models/handwriting. Run from the project root, inside the app's environment.

    python scripts/get_handwriting_model.py          TrOCR, the thorough reader (2.2 GB, MIT)
    python scripts/get_handwriting_model.py best     Qwen3.5 4B, the best-quality reader (3.4 GB, Apache 2.0) and llama.cpp (MIT);
                                                     needs 8 GB of free memory and about a minute a page
Without either LeakTrace uses the bundled PP-OCRv5 mobile reader, which is much weaker on real handwriting (E16, E17, E24).
"""
import hashlib
import os
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decode import vision  # noqa: E402
from decode.handwriting import TROCR, TROCR_HASHES, sha256  # noqa: E402

BASE = "https://huggingface.co/Xenova/trocr-base-handwritten/resolve/e301d1c4c4d4ece88f164518eb7aee07062eaca2/"
PATHS = {"encoder_model.onnx": "onnx/encoder_model.onnx", "decoder_model.onnx": "onnx/decoder_model.onnx",
         "decoder_with_past_model.onnx": "onnx/decoder_with_past_model.onnx",
         "vocab.json": "vocab.json"}
QWEN = "https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/"
LLAMA = "https://github.com/ggml-org/llama.cpp/releases/download/b13638/"
RUNNERS = {"nt": ("llama-b13638-bin-win-cpu-x64.zip", "a95433848762a7c73f20f34df741c4b537e4b4b64b7807c09fd927f0ff731079"),
           "posix": ("llama-b13638-bin-ubuntu-x64.tar.gz", "62c807f09f4450e346cbd288115e13950ff49f4ff8ad6bf86650ed4eb7aa09e4")}      # processor-only builds


def fetch(url, target, expected):
    if target.exists() and sha256(target) == expected:
        return print("ok", target.name)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    print("downloading", target.name, flush=True)
    digest = hashlib.sha256()
    with urllib.request.urlopen(url) as response, open(part, "wb") as out:
        for block in iter(lambda: response.read(1 << 20), b""):
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != expected:
        part.unlink()
        sys.exit(f"Checksum mismatch for {target.name}; nothing kept.")
    part.replace(target)
    print("ok", target.name)


if sys.argv[1:] == ["best"]:
    for name, expected in vision.FILES.items():
        fetch(QWEN + name, vision.FOLDER / name, expected)
    name, expected = RUNNERS[os.name]
    fetch(LLAMA + name, vision.FOLDER / name, expected)
    place = vision.FOLDER / "runner" / ("win" if os.name == "nt" else "linux")
    if name.endswith(".zip"):
        with zipfile.ZipFile(vision.FOLDER / name) as z: z.extractall(place)
    else:
        with tarfile.open(vision.FOLDER / name) as z: z.extractall(place, filter="data")
    print("Best-quality reader installed in", vision.FOLDER)
elif sys.argv[1:]:
    sys.exit(__doc__)
else:
    for name, expected in TROCR_HASHES.items():
        fetch(BASE + PATHS[name], TROCR / name, expected)
    print("TrOCR reader installed in", TROCR)
