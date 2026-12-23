"""Safety and utility checks for case-guided transcription, using synthetic inputs."""
import json

import cv2
from fastapi.testclient import TestClient
import numpy as np

from api import auth, main
from common.classroom import CENTRES, exercise, questions, trace
from decode.guided import PaperGuide


def row(text):
    return dict(text=text, uncertain=True)


def test_shared_repairs_keep_all_four_readings_and_work_without_second_reader():
    paper, plan = exercise()
    guide = PaperGuide(paper, plan)
    for i, original in enumerate(paper["questions"]):
        for q in [original, paper["alternatives"][i], *paper["extra_readings"][i]]:
            assert guide.review([(row(q), None)])["lines"][0]["text"] == q
    for centre in CENTRES:
        qs = questions(centre)
        rows = [(row(q.replace("sources", "sourcs").replace("energy", "enerqy")), None) for q in qs]
        data = guide.review(rows)
        assert data["lines"][0]["uncertain"]
        assert "sourcs" in data["raw_lines"][0]["text"]
        assert data["lines"][0]["text"] == qs[0]
        assert trace(" ".join(r["text"] for r in data["lines"]))["centre"] == centre


def test_blank_unrelated_missing_and_conflicting_words():
    guide = PaperGuide(*exercise())
    assert guide.review([])["lines"] == []
    for text in ["Two questions and one unrelated example of each.",
                 "near the", "two sources of clean energy", "N??? two sources of clean energy",
                 "List 33 sources of clean energy and not one benefit of each."]:
        assert guide.review([(row(text), None)])["lines"][0]["text"] == text
    original = "List two sourcs of clean energy and give one benefit of each."
    opposing = "Name two sources of clean energy and state one benefit of each."
    result = guide.review([(row(original), row(opposing))])
    assert result["lines"] == [row(original)]
    assert guide.review([(row("unrelated 58"), row(opposing))])["lines"] == [row("unrelated 58")]


def test_page_guard_preserves_across_line_breaks_and_mixed_evidence():
    guide = PaperGuide(*exercise())
    paper, plan = exercise()
    original, alternative = paper["questions"][0], paper["alternatives"][0]
    text = original.replace("two sources", "two\nsources") + "\n" + alternative
    assert plan.observe_many([text])[1] == 1
    assert not guide._safe(text, original)
    assert not guide._safe(original, alternative)
    assert not guide._safe(original, text)
    assert guide._safe(text, text)


def test_second_reader_needs_visual_evidence_and_conservative_review():
    guide = PaperGuide(*exercise())
    raw = row("list two xx xy")
    second = row("List two sourcs of clean energy and state one benefit of each.")
    result = guide.review([(raw, second)])
    assert result["lines"] == [row("List two sources of clean energy and state one benefit of each.")]
    assert result["raw_lines"] == [raw]
    confident = dict(raw, uncertain=False)
    assert guide.review([(confident, second)])["lines"] == [confident]
    # An edit expressed only as a deletion carries no positive marker on that side.
    from common.wording import Plan
    original = "What is the usual colour of the clear sky"
    shortened = "What is the colour of the clear sky"
    lookup = {("what", "is", "the", "colour"): (0, 1), ("is", "the", "colour", "of"): (0, 1)}
    guide = PaperGuide({}, Plan([original], [shortened], [0], lookup))
    assert not guide._safe("What is the colur of the clear sky", shortened)


def test_case_route_requires_archive_check_and_keeps_text_private(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", str(tmp_path))
    client = TestClient(main.app)
    auth.add_user("guide-test", "mock-guide-account", ["investigator"])
    client.post("/api/login", data=dict(user="guide-test", password="mock-guide-account")).raise_for_status()
    case = "1234567890"
    directory = tmp_path / case
    directory.mkdir()
    paper, _ = exercise()
    (directory / "paper.json").write_text(json.dumps(paper))
    meta = dict(centres=CENTRES, lang="en", wording=20, wording_alpha=.0005, check_issued=True)
    (directory / "meta.json").write_text(json.dumps(meta))
    files = dict(photo=("sample.png", cv2.imencode(".png", np.full((90, 90), 255, np.uint8))[1].tobytes()))
    fields = dict(case_id=case, key="mock-secret")
    assert client.post("/api/handwriting", files=files, data=fields).status_code == 400
    monkeypatch.setattr(main.issued, "matches", lambda d, m, key, c: key == b"mock-secret")
    raw = row("List two sourcs of clean energy and give one benefit of each.")
    monkeypatch.setattr(main, "read_page", lambda img, paired: [(raw, None)])
    result = client.post("/api/handwriting", files=files, data=fields).json()
    assert result["guided"] and result["raw_lines"] == [raw]
    assert result["lines"][0]["text"] == paper["alternatives"][0]
    monkeypatch.setattr(main, "transcribe", lambda img: [raw])
    assert client.post("/api/handwriting", files=files).json() == {"lines": [raw]}
    audit = (tmp_path / "audit.jsonl").read_text()
    assert "mock-secret" not in audit and "clean energy" not in audit
