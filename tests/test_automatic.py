"""Regressions for automatic wording, including protected exercise types."""
import json
import time
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient

from api import main, auth
from common.grammar import suggest
from common.wording import code, compile_plan, join_devanagari_marks, quantities, score_text
from embed.layered import automatic_paper, inspect_paper
from embed.typeset import rasterise, render
from common.keys import SignBank, word_offsets


def sample(name):
    return json.loads(Path(f"data/mock_papers/{name}.json").read_text(encoding="utf8"))


@pytest.mark.parametrize("question", [
    "Describe the process and explain why it does not occur at night. [2]",
    'Explain the phrase "a fish out of water" and give an example.',
    "Explain the rule and give one example: x = 5.",
    "List the correct answers (a) France (b) Japan and explain each.",
    "Write the following sentence and identify the subject.",
    "Describe what happens when the water freezes and draw a diagram.",
    "Explain how many numbers between four and eight are even.",
    "Compute the sum of the two fractions.",
])
def test_sensitive_or_unknown_prompts_unchanged(question):
    assert suggest(question, "en")[0] is None


def test_grammar_preserves_counts_and_conditions():
    question = "Name three insects and give two examples of their habitats. [4]"
    assert suggest(question, "en")[0] == "Name three insects. Give two examples of their habitats. [4]"
    question = "Write a short paragraph of about 120 words on the life of bees. [5]"
    assert suggest(question, "en")[0] == "In about 120 words, write a short paragraph on the life of bees. [5]"
    assert suggest("पहला प्रश्न लिखिए और दूसरा प्रश्न मत लिखिए। [3]", "hi")[0] is None


@pytest.mark.parametrize("name", ["english", "hindi"])
def test_plain_paper_automatic_recovery(name):
    source = sample(name)
    draft, pages, skipped = automatic_paper(source)
    assert source == sample(name) and "alternatives" not in source
    plan, count = inspect_paper(draft, 8)
    assert pages == count and len(plan.indices) >= 20
    assert len(skipped) + len(plan.indices) == len(source["questions"])
    for i in plan.indices:
        alt = plan.alternatives[i]
        assert alt != plan.questions[i]
        assert quantities(alt) == quantities(plan.questions[i])
        assert suggest(plan.questions[i], source["lang"])[0] == alt
    ids = [f"C{i:02}" for i in range(1, 9)]
    key = b"public grammar simulation"
    for cid in ids:
        bits = code(key, cid, plan.indices)
        variant = plan.apply(draft, bits)
        observed = plan.observe("\n".join(variant["questions"]))
        assert observed == bits
        assert score_text(plan, observed, key, ids)["best_centre"] == cid
    assert not score_text(plan, plan.observe(" ".join(source["questions"])), key, ids)["accept"]


def test_insufficient_text_and_duplicate_context():
    source = sample("english")
    source["questions"] = [source["questions"][0]] * 3
    draft, _, skipped = automatic_paper(source)
    assert not any(draft["alternatives"]) and len(skipped) == 3
    with pytest.raises(ValueError, match="at least"):
        compile_plan(draft, 8)


def test_hindi_text_layer_is_exact_and_invisible():
    source = sample("hindi")
    source["questions"] = source["questions"][:8]
    _, layout = render(source)
    offsets = word_offsets(layout, SignBank(b"demo", layout, ["centre"]), 0, .3, .3)
    original, _ = render(source, offsets)
    tagged, _ = render(dict(source, grammar_version=1), offsets)
    assert np.array_equal(rasterise(original)[0], rasterise(tagged)[0])
    with pymupdf.open(stream=tagged, filetype="pdf") as doc:
        extracted = doc[0].get_text()
        assert "".join(extracted.split()) == "".join(w["text"] for w in layout["words"])
        words = join_devanagari_marks(extracted).split()
        assert words == [w["text"] for w in layout["words"]]


def test_auto_review_and_issue_plain_text(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", tmp_path)
    client = TestClient(main.app)
    auth.add_user("auto-prep", "test-only-account", ["preparer"])
    assert client.post("/api/login", data=dict(user="auto-prep", password="test-only-account")).is_success
    source = sample("english")
    raw = "\n\n".join([source["title"], *source["questions"]])
    files = {"paper": ("paper.txt", raw), "centres": ("centres.txt", "Test")}
    preview = client.post("/api/inspect", files=files, data={"automatic": True}).json()
    assert preview["choices"] > preview["minimum"]
    assert preview["choices"] + len(preview["skipped"]) == len(source["questions"])
    data = dict(automatic=True, key="demo-only-secret")
    url = "/api/prepare"
    bad = [{**preview["pairs"][0], "alternative": "unseen change"}]
    for pairs in (bad, []):
        r = client.post(url, files=files, data=dict(data, approved_pairs=json.dumps(pairs)))
        assert r.status_code == 400
    selected = preview["pairs"][1:]
    r = client.post(url, files=files, data=dict(data, approved_pairs=json.dumps(selected)))
    assert r.status_code == 200, r.text
    cid = r.json()["case_id"]
    for _ in range(240):
        status = client.get(f"{url}/{cid}").json()
        if status["state"] != "running":
            break
        time.sleep(.25)
    assert status["state"] == "done", status
    saved = json.loads((tmp_path / cid / "paper.json").read_text(encoding="utf8"))
    assert saved["grammar_version"] == 1
    assert saved["questions"] == source["questions"]
    assert {i+1: a for i, a in enumerate(saved["alternatives"]) if a} == {
        pair["question"]: pair["alternative"] for pair in selected}
