"""Regression checks for independent edits, restoration and multi-source vetoes."""
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from api.layers import decide, draft
from common.assessment import assess
from common.wording import SECOND, Plan, code, compile_plan, score_text
from decode import restore
from embed.layered import inspect_paper


@pytest.mark.parametrize("lang", ["english", "hindi"])
def test_dual_choices_roundtrip_and_opt_out(lang):
    source = json.loads(Path(f"data/mock_papers/{lang}.json").read_text(encoding="utf8"))
    before = json.dumps(source)
    preview = draft(source, True, 8, .0005, preview=True)
    pairs = preview["pairs"]
    assert preview["slots"] > preview["choices"] >= 25
    dual = next(p for p in pairs if p["extra"])
    assert len(dual["assessments"]) == 3
    assert all(a["status"] == "similar" for p in pairs for a in p["assessments"])
    paper = draft(source, True, 8, .0005, json.dumps(pairs))
    plan, _ = inspect_paper(json.loads(json.dumps(paper)), 8)
    assert len(plan.indices) == preview["slots"]
    for mask in range(4):
        bits = [(mask >> int(j >= SECOND)) & 1 for j in plan.indices]
        qs = plan.apply(paper, bits)["questions"]
        assert plan.observe(" ".join(qs)) == bits
    i = dual["question"] - 1
    seen, conflicts = plan.observe_many([dual["original"], dual["extra"][0]])
    assert conflicts == 1
    assert seen[plan.indices.index(i)] == 0 and seen[plan.indices.index(i + SECOND)] is None
    pairs = [p for p in pairs if p is not dual]
    excluded = draft(source, True, 8, .0005, json.dumps(pairs))
    assert excluded["extra_readings"][i] is None and excluded["alternatives"][i] is None
    assert len(compile_plan(excluded, 8).indices) == preview["slots"] - 2
    dual["extra"][0] += " tampered"
    with pytest.raises(ValueError, match="reviewed text"):
        draft(source, True, 8, .0005, json.dumps(preview["pairs"]))
    assert json.dumps(source) == before


@pytest.mark.parametrize("change", [
    "List three examples of natural resources. [4]",
    "Evaluate two examples of natural resources. [4]",
    "List two examples of natural resources. [5]",
    "List only two examples of natural resources. [4]",
    "List two examples of renewable resources. [4]",
    "List two examples of natural resources and justify both answers in detail. [4]",
])
def test_assess_demand(change):
    assert assess("List two examples of natural resources. [4]", change)["reasons"]


def test_hindi_changes_and_instruction_forms():
    assert not assess("किन तरीकों से", "किस-किस तरह से")["reasons"]
    assert assess("दो नाम लिखिए।", "तीन नाम लिखिए।")["reasons"]
    assert assess("दो नाम लिखिए।", "दो नाम मत लिखिए।")["reasons"]
    assert assess("Describe the water cycle.", "Give a description of the water cycle.")["reasons"]
    assert assess("Divide 30 by 5.", "Divide 5 by 30.")["reasons"]
    assert assess("Calculate 10 - 4.", "Calculate 10 + 4.")["reasons"]
    assert not assess("Describe the process by which water returns to the atmosphere.",
                      "Give a description of the process by which water returns to the atmosphere.")["reasons"]


@pytest.mark.parametrize("n,pattern", [(40, [0, 1]), (60, [0, 0, 0, 1]), (160, [0, 1, 2])])
def test_interleaved_veto(n, pattern):
    plan = Plan([], [], list(range(n)), {})
    key, ids = b"simulated", [f"centre-{i}" for i in range(8)]
    rows = [code(key, c, plan.indices) for c in ids]
    bits = [rows[pattern[i % len(pattern)]][i] for i in range(n)]
    r = score_text(plan, bits, key, ids)
    assert r["mixture"]["size"] == len(set(pattern))
    assert r["ambiguous"] and not r["accept"]
    combined = decide(dict(accept=True, best_centre=ids[0], p_best=1e-8), r, ids, .001)
    assert not combined["accept"] and "centre-" not in json.dumps(combined)
    assert score_text(plan, rows[0], key, ids)["best_centre"] == ids[0]


def test_motion_detector_and_inverse():
    rng = np.random.default_rng(45)
    page = np.full((1024, 1200), 230, np.uint8)
    for y in range(30, 1024, 34):
        cv2.putText(page, " ".join(map(str, rng.integers(100, 999, 16))), (22, y),
                    cv2.FONT_HERSHEY_SIMPLEX, .82, 10, 2, cv2.LINE_AA)
    blur = cv2.blur(page, (15, 1))
    dx, dy = restore.motion(blur)
    assert abs(abs(dx) - 15) <= 1 and abs(dy) <= 1
    out = restore.deblur(blur, dx, dy)
    assert out.shape == page.shape and cv2.PSNR(page, out) > cv2.PSNR(page, blur)
    assert restore.motion(np.full_like(page, 200)) is None
    assert restore.motion(page[:48]) is None


def test_strong_partial_match_still_requires_agreement():
    plan = Plan([], [], list(range(40)), {})
    key = b"mock"
    bits = code(key, "A", plan.indices)
    for i in range(4):
        bits[i] ^= 1
    assert score_text(plan, bits, key, ["A"])["accept"]
    bits[4] ^= 1
    veto = score_text(plan, bits, key, ["A"])
    assert veto["ambiguous"] and not veto["accept"] and "10%" in veto["reason"]


def test_issued_copy_guard(tmp_path, monkeypatch):
    from api import issued, main
    from common.keys import derive_key

    source = json.loads(Path("data/mock_papers/english.json").read_text(encoding="utf8"))
    source["questions"] = source["questions"][:5]
    source["alternatives"] = ["unused private material"]
    monkeypatch.setattr(main, "DATA", str(tmp_path))
    cid = "abcdef0123"
    main.build_case(cid, "tester", source, ["Demo"], "mock-key-1234", .3, .3)
    directory = tmp_path / cid
    meta = main.load_json(directory / "meta.json")
    assert meta["check_issued"] and "alternatives" not in main.load_json(directory / "paper.json")
    salt = bytes.fromhex(meta["salt"])
    key = derive_key("mock-key-1234", salt)
    assert issued.matches(directory, meta, key, "Demo")
    assert not issued.matches(directory, meta, derive_key("wrong-secret-123", salt), "Demo")
    (directory / "copies.zip").write_bytes(b"corrupt test fixture")
    assert not issued.matches(directory, meta, key, "Demo")


def test_wrong_key_with_chance_lead_is_redacted(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from api import auth, main

    source = json.loads(Path("data/mock_papers/english.json").read_text(encoding="utf8"))
    source["questions"] = source["questions"][:6]
    monkeypatch.setattr(main, "DATA", str(tmp_path))
    case = "0123456789"
    main.build_case(case, "tester", source, ["MockEast"], "issued-key-for-demo", .3, .3)
    auth.add_user("guard-test", "temporary-demo-account", ["investigator"])
    client = TestClient(main.app)
    assert client.post("/api/login", data=dict(user="guard-test", password="temporary-demo-account")).is_success

    # Inject an apparent match so this regression doesn't depend on winning
    # a rare random draw in the statistical spacing test.
    def chance_lead(*args, **kwargs):
        lead = dict(accept=True, best_centre="MockEast", ranking=[("MockEast", 1.)], p_best=.00001)
        return lead, [lead.copy()]

    monkeypatch.setattr(main.Decoder, "decode_many", chance_lead)
    png = cv2.imencode(".png", np.zeros((40, 40), np.uint8))[1].tobytes()
    response = client.post("/api/decode", files={"photo": ("sample.png", png)},
                           data=dict(case_id=case, key="unrelated-key-for-demo"))
    assert response.is_success
    result = response.json()
    assert result["result"]["issued_mismatch"] and not result["result"]["accept"]
    assert not result["photos"][0]["accept"] and "MockEast" not in response.text

    # Weak evidence: a wrong key is reported as such, and the right key keeps the ordinary answer.
    none = dict(accept=False, best_centre="MockEast", ranking=[], p_best=.9)
    monkeypatch.setattr(main.Decoder, "decode_many", lambda *a, **k: (none.copy(), [none.copy()]))
    for key, mismatch in (("unrelated-key-for-demo", True), ("issued-key-for-demo", False)):
        r = client.post("/api/decode", files={"photo": ("sample.png", png)}, data=dict(case_id=case, key=key))
        assert r.is_success and bool(r.json()["result"]["issued_mismatch"]) is mismatch, key
        assert not r.json()["result"]["accept"] and "MockEast" not in r.text
