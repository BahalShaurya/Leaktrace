import io
import zipfile

import cv2
from fastapi.testclient import TestClient
import numpy as np
import pymupdf

from api import auth, main
from api.layers import wording_evidence
from common.classroom import CENTRES, exercise, questions, trace, KEY
from common.mixture import screen


def test_all_questions_and_single_changes():
    _, plan = exercise()
    assert len(plan.indices) == 20
    for centre in CENTRES:
        qs = questions(centre)
        text = " ".join(qs)
        assert trace(text)["centre"] == centre
        assert trace(qs[0] * 10)["centre"] is None
        assert trace(" ".join(qs[:8]))["centre"] == centre
        for i, q in enumerate(qs):
            swapped = qs.copy()
            other = q.replace("Name ", "List ", 1) if q.startswith("Name") else q.replace("List ", "Name ", 1)
            swapped[i] = other
            r = wording_evidence(plan, [" ".join(swapped)], KEY, CENTRES, .0005)[1]
            assert not r["accept"] and r.get("ambiguous")
            assert not wording_evidence(plan, [text, other], KEY, CENTRES, .0005)[1]["accept"]
            assert wording_evidence(plan, [text, q], KEY, CENTRES, .0005)[1]["accept"]


def test_two_incomplete_readings_cannot_explain_a_whole_question():
    groups = [i // 2 for i in range(40)]
    halves = [int("01" * 20, 2), int("10" * 20, 2)]
    assert screen(halves, 40) and not screen(halves, 40, groups)
    assert screen([int("1100"*10, 2), int("0011"*10, 2)], 40, groups)["size"] == 2


def test_blind_demo_and_ocr(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", str(tmp_path))
    c = TestClient(main.app)
    assert c.post("/api/classroom/draw").status_code == 401
    auth.add_user("classroom", "test-only-user", ["investigator"])
    assert c.post("/api/login", data=dict(user="classroom", password="test-only-user")).is_success
    draw = c.post("/api/classroom/draw").json()
    assert "centre" not in draw
    reveal = c.post("/api/classroom/reveal", data=dict(nonce=draw["nonce"], proof=draw["ticket"])).json()
    assert c.post("/api/classroom/reveal", data=dict(nonce=draw["nonce"], proof="bad")).status_code == 400
    assert c.post("/api/classroom/trace", data={"text":" ".join(draw["questions"])}).json() == dict(
        centre=reveal["centre"], observed=20, available=20, conflicts=0, reason=None)
    # Give the detector a different copy. Its answer must follow the pixels.
    other = next(cid for cid in CENTRES if cid != reveal["centre"])
    pack = c.get("/api/classroom/pack")
    with zipfile.ZipFile(io.BytesIO(pack.content)) as archive:
        assert len(archive.namelist()) == 10
        for cid in CENTRES:
            with pymupdf.open(stream=archive.read(cid + ".pdf"), filetype="pdf") as doc:
                assert len(doc) == 1 and not doc[0].get_text()
                if cid == other:
                    png = doc[0].get_pixmap(dpi=160).tobytes("png")
    assert c.post("/api/handwriting", files={"photo": ("bad.jpg", b"bad")}).status_code == 400
    ocr = c.post("/api/handwriting", files={"photo": ("wrong-name.jpg", png)})
    assert ocr.is_success, ocr.text
    text = " ".join(line["text"] for line in ocr.json()["lines"])
    assert c.post("/api/classroom/trace", data={"text": text}).json()["centre"] == other
    blank = cv2.imencode(".png", np.full((256, 256), 255, np.uint8))[1].tobytes()
    assert c.post("/api/handwriting", files={"photo": ("blank.png", blank)}).json()["lines"] == []
    from decode import vision
    monkeypatch.setattr(vision, "FOLDER", tmp_path); vision.installed.cache_clear()
    missing = c.post("/api/handwriting", files={"photo": ("page.png", png)}, data=dict(mode="best"))
    assert missing.status_code == 503 and "not installed" in missing.json()["detail"]
    assert "sources of clean energy" not in (tmp_path / "audit.jsonl").read_text()
