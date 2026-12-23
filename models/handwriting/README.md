# Local handwriting recognition

The original [PaddleOCR PP-OCRv5 models](https://www.paddleocr.ai/v3.6.0/en/version3.x/module_usage/text_recognition.html)
are by the PaddlePaddle Authors. The [ONNX conversion and character dictionary](https://huggingface.co/nakamura196/ppocrv5-mobile-web-onnx/tree/dc7e2271c00d961a4c0a38dcebe23beb735ba33e)
are by Satoru Nakamura. Apache License 2.0 is included. The three artifacts
are unmodified. SHA-256 checks are in decode/handwriting.py. The app runs
inference locally. This release targets clear English handwriting.

## Optional stronger reader: TrOCR

[Microsoft TrOCR base handwritten](https://huggingface.co/microsoft/trocr-base-handwritten)
(MIT licence), using the fp32 ONNX export by
[Xenova](https://huggingface.co/Xenova/trocr-base-handwritten) at revision
e301d1c4. Fetch it once with `python scripts/get_handwriting_model.py`; it
lands in `trocr/` here (2.2 GB, not in git) and is checksum-verified. When
present it reads every detected line; the PP-OCRv5 detector still finds the
lines. The int8 export of the same model invents text on real photos and is
not supported. On all 172 real GNHK handwriting photos (E16) TrOCR recovered
59% of words against 41% for the bundled mobile reader, but invented extra
text on 17 pages (7 for the mobile reader).

## Optional best-quality reader: Qwen3.5 4B

[Qwen3.5 4B](https://huggingface.co/Qwen/Qwen3.5-4B) (Apache 2.0) in the 4-bit
[GGUF files by Unsloth](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) at revision e87f1764, run by the
processor-only build of [llama.cpp](https://github.com/ggml-org/llama.cpp) b13638 (MIT). Fetch it from the
project root, inside Linux:

    bash scripts/env.sh python scripts/get_handwriting_model.py best

3.4 GB, checksum-verified, not in git. It lands in `best/` here. When the project sits on a Windows drive under WSL
it goes to `~/.leaktrace-models/best` instead, because Linux reads Windows drives at about 12 MB/s. The code is
decode/vision.py. It starts for one page, uses at most 6 threads (`LEAKTRACE_READER_THREADS` changes that), never
uses the graphics card, listens only on this computer and closes after the page. Results and limits: E24 in
docs/WORKLOG.md.
