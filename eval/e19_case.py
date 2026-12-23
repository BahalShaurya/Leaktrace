"""Exercise both API stages on a synthetic copy of the regular 40-question exam.

Use a fresh process so all API data and accounts are isolated. Run from WSL
with python -m eval.e19_case /mnt/c/Windows/Fonts/Inkfree.ttf.
"""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter

from PIL import Image, ImageDraw, ImageFont
from fastapi.testclient import TestClient


def pages(questions, font_path):
    font = ImageFont.truetype(font_path, 38)
    for start in range(0, len(questions), 10):
        rows = []
        for number, q in enumerate(questions[start:start+10], start+1):
            row = f"{number}."
            for token in q.split():
                if font.getlength(row + " " + token) > 1360:
                    rows.append(row)
                    row = ""
                row = (row + " " + token).strip()
            rows.append(row)
        page = Image.new("RGB", (1500, 120 + 75 * len(rows)), "white")
        draw = ImageDraw.Draw(page)
        for i, row in enumerate(rows):
            draw.text((60, 50 + i * 75), row, font=font, fill="#142754")
        buf = io.BytesIO()
        page.save(buf, format="JPEG", quality=86)
        yield buf.getvalue(), rows


def run(font_path, tmp, guided=False, speed=False):
    os.environ["LEAKTRACE_DATA"] = str(tmp / "cases")
    os.environ["LEAKTRACE_USERS"] = str(tmp / "users.json")
    os.environ.pop("LEAKTRACE_HTTPS", None)
    from api import main, layers, auth
    from common.wording import code, compile_plan
    from decode.handwriting import trocr
    from eval.e16_real_handwriting import edits, norm

    assert Path(main.DATA) == tmp / "cases" and Path(auth.users_path()) == tmp / "users.json"
    if not speed:
        assert trocr() is not None
    auth.add_user("evaluation", "temporary-evaluation", ["investigator"])
    client = TestClient(main.app)
    client.post("/api/login", data=dict(user="evaluation", password="temporary-evaluation")).raise_for_status()
    source = json.loads(Path("data/mock_papers/english.json").read_text(encoding="utf8"))
    ids = ["East", "West", "North"]
    target, cid, secret = "West", "0123456789", "public-evaluation-only"
    paper = layers.draft(source, True, len(ids), main.ALPHA / 2)
    main.build_case(cid, "fixture", paper, ids, secret, .3, .3, layered=True)
    meta = main.load_json(tmp / "cases" / cid / "meta.json")
    plan = compile_plan(paper, len(ids), main.ALPHA / 2)
    key = layers.case_key(cid, meta, secret)
    qs = plan.apply(paper, code(key, target, plan.indices))["questions"]
    print("Issued", len(qs), "questions with", len(plan.indices), "choices", flush=True)
    if speed:
        compare_speed(client, dict(case_id=cid, key=secret), qs, font_path, plan)
        return
    lines, timings, original = [], [], []
    fields = dict(case_id=cid, key=secret) if guided else {}
    for i, (page, truth) in enumerate(pages(qs, font_path), 1):
        start = perf_counter()
        response = client.post("/api/handwriting", data=fields, files={"photo": ("page.jpg", page)})
        response.raise_for_status()
        got = response.json()["lines"]
        if guided:
            assert response.json()["guided"]
            original.extend(response.json()["raw_lines"])
        timings.append(round(perf_counter() - start, 2))
        print(i, len(truth), "lines expected,", len(got), "returned,", timings[-1], "s", flush=True)
        lines.extend(got)
    text = "\n".join(row["text"] for row in lines)
    reference = " ".join(f"{i}. {q}" for i, q in enumerate(qs, 1))
    expected = norm(reference).split()
    metrics = dict(seconds=timings, expected=target, lines=len(lines),
                   uncertain=sum(row["uncertain"] for row in lines),
                   wer=round(edits(expected, norm(text).split()) / len(expected), 4))
    transcripts = [("guided" if guided else "raw", text), ("ground_truth", reference)]
    if guided:
        transcripts.insert(0, ("raw", "\n".join(row["text"] for row in original)))
        metrics["changed_lines"] = sum(a["text"] != b["text"] for a, b in zip(original, lines, strict=True))
    for label, transcript in transcripts:
        response = client.post("/api/decode", data=dict(case_id=cid, key=secret, text=transcript))
        response.raise_for_status()
        verdict = response.json()["result"]
        metrics[label] = dict(lead=verdict.get("best_centre"), **verdict["evidence"]["wording"])
        if guided:
            obs = plan.observe(transcript)
            metrics[label]["wrong"] = sum(x is not None and x != y for x, y in zip(obs, plan.observe(reference)))
            metrics[label]["wer"] = round(edits(expected, norm(transcript).split()) / len(expected), 4)
    if guided:
        before, after = [plan.observe(t) for _, t in transcripts[:2]]
        assert all(b is None or b == a for b, a in zip(before, after))
    assert metrics["ground_truth"]["lead"] == target
    print(json.dumps(metrics), flush=True)
    dest = Path("outputs/e20" if guided else "outputs/e19")
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "case.json").write_text(json.dumps(metrics, indent=2), encoding="utf8")


def compare_speed(client, fields, qs, font_path, plan):
    """Time both readers on the same disposable exam, including archive checks."""
    import cv2
    import numpy as np
    from eval.e16_real_handwriting import edits, norm
    samples = list(pages(qs, font_path))
    ref = " ".join(f"{i}. {q}" for i, q in enumerate(qs, 1))
    expected = norm(ref).split()
    for mode in ("fast", "full"):
        lines = []
        for (image, truth), turn in zip(samples, [0, 1, 3, 2], strict=True):
            pixels = cv2.imdecode(np.frombuffer(image, np.uint8), 1)
            photo = cv2.imencode(".png", np.rot90(pixels, turn))[1].tobytes()
            start = perf_counter()
            response = client.post("/api/handwriting", files={"photo": ("page.png", photo)},
                                   data=dict(fields, mode=mode))
            response.raise_for_status()
            data = response.json()
            print(mode, "rotation", data["rotation"], "lines", len(data["lines"]), "/", len(truth),
                  "seconds", round(perf_counter() - start, 2), flush=True)
            assert data["guided"] and data["rotation"] == turn * 90 and data["reader"] == mode
            lines.extend(r["text"] for r in data["lines"])
        text = "\n".join(lines)
        response = client.post("/api/decode", data=dict(fields, text=text))
        response.raise_for_status()
        verdict = response.json()["result"]
        wrong = sum(x is not None and x != y for x, y in zip(plan.observe(text), plan.observe(ref)))
        print(mode, verdict.get("best_centre"), verdict["evidence"]["wording"]["observed"],
              "wrong", wrong, "wer", round(edits(expected, norm(text).split()) / len(expected), 4), flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="leaktrace-e19-") as folder:
        run(sys.argv[1], Path(folder), "--guided" in sys.argv, "--speed" in sys.argv)
