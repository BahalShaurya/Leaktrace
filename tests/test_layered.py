import io
import json
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient

from api import main, auth, layers, audit
from fastapi import HTTPException
from common.keys import derive_key
from common.wording import (binomial_tail, code, compile_plan, min_choices,
                            preflight, score_text)
from degrade.simulate import Degrade, photograph
from embed.layered import inspect_paper
from embed.typeset import rasterise

PAPER = json.loads(Path("data/mock_papers/layered.json").read_text(encoding="utf8"))
IDS = [f"C{i:03}" for i in range(200)]
KEY = b"public simulation only"


def test_codes_reflow_and_section_veto():
    plan = compile_plan(PAPER, len(IDS))
    preflight(plan, KEY, IDS)
    assert min_choices(200) == 19
    assert binomial_tail(18, 19) == 20 / 2**19

    def questions(cid):
        return plan.apply(PAPER, code(KEY, cid, plan.indices))["questions"]

    def check(qs):
        observed = plan.observe("\n".join(qs).upper().replace("?", ""))
        return score_text(plan, observed, KEY, IDS)

    a, b = questions("C043"), questions("C044")
    assert check(a)["best_centre"] == "C043"
    assert check(a[::-1])["best_centre"] == "C043"
    assert check(a[:20] + b[20:])["ambiguous"]
    for qs in (a[:10], a[:5] * 15, PAPER["questions"], PAPER["alternatives"], []):
        assert not check(qs)["accept"]
    assert plan.observe(a[0] + " " + PAPER["alternatives"][0] + " " + PAPER["questions"][0])[0] is None
    assert derive_key("example key", b"1"*16) != derive_key("example key", b"2"*16)


def test_preflight():
    with pytest.raises(ValueError, match="at least"):
        compile_plan({**PAPER, "alternatives": [None]*40}, 8)
    with pytest.raises(ValueError, match="distinctive"):
        compile_plan({**PAPER, "alternatives": PAPER["questions"]}, 8)
    with pytest.raises(ValueError, match="line or page"):
        inspect_paper({**PAPER, "alternatives": ["How many states of matter exist? [3]"] + PAPER["alternatives"][1:]}, 8)
    with pytest.raises(ValueError, match="marks"):
        compile_plan({**PAPER, "alternatives": ["How many states of matter exist? [4]"] + PAPER["alternatives"][1:]}, 8)
    for raw in (b"../other", b"A\na", b"COM1", b"A\\folder", b"\x00bad"):
        with pytest.raises(HTTPException):
            main.parse_centres(raw)


def login():
    auth.add_user("layer-test", "test-only-pass", ["preparer", "investigator"])
    c = TestClient(main.app)
    assert c.post("/api/login", data=dict(user="layer-test", password="test-only-pass")).is_success
    return c


def test_conflicting_channels_withhold_names():
    s = dict(accept=True, best_centre="s", p_best=.0001)
    w = dict(accept=True, best_centre="w", p_best=.0001)
    assert "best_centre" not in layers.decide(s, w, IDS, .001)
    both = layers.decide(s, dict(w, best_centre="s"), IDS, .001)
    assert both["channel"] == "both" and both["p_best"] == .0002
    assert not layers.decide(s, dict(accept=False, ambiguous=True), IDS, .001)["accept"]
    conflict = dict(accept=False, conflict=["East", "West"], reason="East and West")
    rejected = layers.decide(conflict, w, IDS, .001)
    assert not rejected["accept"] and "East" not in json.dumps(rejected)


def test_overlapping_fragments_do_not_multiply_votes():
    plan = compile_plan(PAPER, len(IDS))
    def copy(cid):
        return plan.apply(PAPER, code(KEY, cid, plan.indices))["questions"]
    a, b = copy("A"), copy("B")
    parts = [" ".join(a[:14]), " ".join(a[10:26])]
    seen, conflicts = plan.observe_many(parts * 4)
    assert 40 - seen.count(None) == 26 and conflicts == 0
    _, result = layers.wording_evidence(plan, [" ".join(a), " ".join(b)], KEY, IDS, .0005)
    assert result["ambiguous"] and not result["accept"] and "best_centre" not in result


def test_legacy_cases(tmp_path, monkeypatch):
    import hashlib, hmac
    monkeypatch.setattr(main, "DATA", str(tmp_path))
    client = login()
    folder = tmp_path / "12345abcde"
    folder.mkdir()
    meta = dict(centres=["East"], title="Legacy", lang="en", delta=.3, eps=.3, created=1)
    (folder / "meta.json").write_text(json.dumps(meta))
    (folder / "copies.zip").write_bytes(b"old")
    assert client.get(f"/api/prepare/{folder.name}/zip").status_code == 404
    data = dict(case_id=folder.name, key="legacy-secret")
    assert client.post("/api/decode", data=dict(data, text="example")).status_code == 400
    cid = "ab" * 16
    folder = tmp_path / cid
    folder.mkdir()
    k = hashlib.scrypt(data["key"].encode(), salt=bytes.fromhex(cid), n=2**14, r=8, p=1)
    meta.update(version=2, wording=40, verifier=hmac.digest(k, b"LeakTrace case check v2", "sha256").hex())
    (folder / "meta.json").write_text(json.dumps(meta))
    (folder / "paper.json").write_text(json.dumps(PAPER))
    plan = compile_plan(PAPER, 1)
    text = " ".join(plan.apply(PAPER, code(k, "East", plan.indices))["questions"])
    r = client.post("/api/decode", data=dict(data, text=text, case_id=cid))
    assert r.json()["result"]["best_centre"] == "East"


def test_layered_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", str(tmp_path))
    client = login()
    files = {"paper": ("paper.json", json.dumps(PAPER)), "centres": ("c.csv", "East\nWest\nNorth")}
    result = client.post("/api/inspect", files=files).json()
    assert result["choices"] == 40 and len(result["pairs"]) == 40
    key = "example-key-for-testing"
    job = client.post("/api/prepare", files=files, data=dict(key=key, wording=True)).json()["case_id"]
    url = "/api/prepare/" + job
    for _ in range(240):
        status = client.get(url).json()
        if status["state"] != "running":
            break
        time.sleep(.5)
    assert status["state"] == "done", status
    assert "verifier" not in client.get("/api/cases").text
    archive = zipfile.ZipFile(io.BytesIO(client.get(url + "/zip").content))
    assert sorted(archive.namelist()) == ["README.txt", "copies/East.pdf", "copies/North.pdf", "copies/West.pdf"]
    copy = archive.read("copies/West.pdf")
    with pymupdf.open(stream=copy, filetype="pdf") as doc:
        assert all(not page.get_text() and not page.get_fonts() for page in doc)
    meta = main.load_json(tmp_path / job / "meta.json")
    assert meta["version"] == 3 and "verifier" not in meta
    plan = compile_plan(PAPER, 3)
    k = derive_key(key, bytes.fromhex(meta["salt"]))
    def transcript(cid):
        return plan.apply(PAPER, code(k, cid, plan.indices))["questions"]
    qs = transcript("West")
    data = dict(case_id=job, key=key)
    parts = [" ".join(qs[:10]), " ".join(qs[10:20])]
    for part in parts:
        assert not client.post("/api/decode", data=dict(data, text=part)).json()["result"]["accept"]
    out = client.post("/api/decode", data=dict(data, text=parts, alpha="0.9")).json()
    assert out["result"]["best_centre"] == "West" and out["result"]["channel"] == "wording"
    assert out["alpha"] == .001 and len(out["transcript_sha256"]) == 2
    assert out["result"]["evidence"]["wording"]["observed"] == 20
    saved = client.get("/api/results/" + out["id"]).json()
    shown, kept = out.pop("content"), saved.pop("content")
    assert saved == out and len(shown["rows"]) == len(kept["rows"]) and "leaked" not in kept["rows"][0]      # question text is never stored
    report = client.get("/api/results/" + out["id"] + "/report")
    with pymupdf.open(stream=report.content, filetype="pdf") as doc:
        assert "Transcript" in doc[0].get_text() and "West" in doc[0].get_text()
    for path in [tmp_path / "audit.jsonl", tmp_path / "results" / (out["id"] + ".json")]:
        assert parts[0] not in path.read_text() and key not in path.read_text()
    assert audit.verify(str(tmp_path / "audit.jsonl"))[0]
    for changes in (dict(key="other-key"), dict(text="short"), dict(text=" ".join(PAPER["questions"]))):
        result = client.post("/api/decode", data={**data, "text": parts, **changes}).json()["result"]
        assert not result["accept"] and not result["best_centre"] and not result["ranking"]
    files = []
    for i, page in enumerate(rasterise(copy)[:2]):
        img, _ = photograph(page, Degrade(out_width=1600, persp=.2, blur=.8, noise=2,
                                         jpeg=85, seed=5+i), [595.28, 841.89])
        files.append(("photo", (f"page{i}.jpg", cv2.imencode(".jpg", img)[1].tobytes())))
    out = client.post("/api/decode", data=data, files=files).json()
    assert out["result"]["best_centre"] == "West" and out["result"]["channel"] == "both"
    assert len(out["photos"]) == 2 and all(p["overlay"] for p in out["photos"])
    bad = client.post("/api/decode", data=dict(data, text=" ".join(transcript("East"))), files=files[:1]).json()
    assert not bad["result"]["accept"] and bad["result"]["ambiguous"]
    assert bad["result"]["best_centre"] is None and bad["photos"][0]["overlay"] is None
