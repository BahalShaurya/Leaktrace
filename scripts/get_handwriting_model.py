"""Fetch the optional TrOCR handwriting reader (2.2 GB, MIT) into models/handwriting/trocr.

Run once from the project root:  python scripts/get_handwriting_model.py
Without it LeakTrace uses the bundled PP-OCRv5 mobile reader, which is much weaker
on real handwriting (see eval E16/E17 in docs/CLASSROOM.md).
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decode.handwriting import TROCR, TROCR_HASHES, sha256  # noqa: E402

BASE = "https://huggingface.co/Xenova/trocr-base-handwritten/resolve/e301d1c4c4d4ece88f164518eb7aee07062eaca2/"
PATHS = {"encoder_model.onnx": "onnx/encoder_model.onnx", "decoder_model.onnx": "onnx/decoder_model.onnx",
         "decoder_with_past_model.onnx": "onnx/decoder_with_past_model.onnx",
         "vocab.json": "vocab.json"}

TROCR.mkdir(parents=True, exist_ok=True)
for name, expected in TROCR_HASHES.items():
    target = TROCR / name
    if target.exists() and sha256(target) == expected:
        print("ok", name)
        continue
    part = target.with_suffix(".part")
    print("downloading", name, flush=True)
    digest = hashlib.sha256()
    with urllib.request.urlopen(BASE + PATHS[name]) as response, open(part, "wb") as out:
        for block in iter(lambda: response.read(1 << 20), b""):
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != expected:
        part.unlink()
        sys.exit(f"Checksum mismatch for {name}; nothing kept.")
    part.replace(target)
    print("ok", name)
print("TrOCR reader installed in", TROCR)
