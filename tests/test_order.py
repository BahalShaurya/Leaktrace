"""Rewritten questions and per-centre question order, from preparing copies to tracing a leak."""
import csv
import io
import json
from pathlib import Path
import time
import zipfile

import cv2
from fastapi.testclient import TestClient
import numpy as np
import pymupdf
import pytest

from api import auth, layers, main
from common import order, rewrite
from common.keys import derive_key
from common.rewrite import Exam

MOCK = json.loads(Path("data/mock_papers/english.json").read_text(encoding="utf8"))
REWRITES = json.loads(Path("data/mock_papers/rewrites.json").read_text(encoding="utf8"))
KEY, IDS = "order-test-key-123", ["East", "West", "North", "South"]
SHORT = dict(MOCK, questions=MOCK["questions"][:10])


def client(name, role):
    auth.add_user(name, "test-only-user", [role])
    c = TestClient(main.app)
    assert c.post("/api/login", data=dict(user=name, password="test-only-user")).is_success
    return c


def drawn(case):
    meta = main.load_json(f"{main.DATA}/{case}/meta.json")
    k = derive_key(KEY, bytes.fromhex(meta["salt"]))
    return meta, {c: order.permutation(k, c, meta["order"], 10) for c in IDS}


@pytest.fixture(scope="module")
def case(tmp_path_factory):
    old, main.DATA = main.DATA, str(tmp_path_factory.mktemp("order"))
    main.build_case("0123456789", "tester", SHORT, IDS, KEY, .3, .3, shuffle=True)
    yield "0123456789"
    main.DATA = old


def test_rewrites_are_found_and_other_topics_are_not():
    exam = Exam(MOCK)
    hit = [[r["question"] for r in exam.find(t)[0]] == [i] for i, t in enumerate(REWRITES["rewrites"])]
    false = [bool(exam.find(t)[0]) for t in REWRITES["decoys"]]
    assert sum(hit) >= 36 and sum(false) <= 6, (sum(hit), sum(false))
    for printed in ("\n".join(f"{i}. {q}" for i, q in enumerate(MOCK["questions"], 1)), " ".join(MOCK["questions"])):
        rows = exam.find(printed)[0]
        assert [r["question"] for r in rows] == list(range(40)) and not any(r["changed"] for r in rows)
    text = " ".join(REWRITES["rewrites"][i] for i in (14, 3, 27, 9))
    assert [r["question"] for r in exam.find(text)[0]] == [14, 3, 27, 9]
    assert all([r["question"] for r in exam.find(t)[0]] == [int(q) - 1] for q, t in REWRITES["notes"].items())
    changed = exam.find("A train departs at 9:15 with an average speed of 90 km/h. How far has the train travelled by 11:45?")[0][0]
    assert changed["question"] == 1 and "numbers" in changed["changed"]


def test_copies_are_shuffled_and_the_answer_order_matches(case):
    c = client("order-prep", "preparer")
    rows = list(csv.reader(io.StringIO(c.get(f"/api/prepare/{case}/order").text.lstrip("\ufeff"))))
    _, perms = drawn(case)
    assert len({tuple(p) for p in perms.values()}) == 4 and all(sorted(p) == list(range(10)) for p in perms.values())
    assert {r[0]: [int(x) - 1 for x in r[1:]] for r in rows[1:]} == perms
    assert client("order-inv0", "investigator").get(f"/api/prepare/{case}/order").status_code == 403


def test_a_rewritten_copy_names_the_centre_and_tampering_does_not(case):
    c = client("order-inv", "investigator")
    _, perms = drawn(case)
    def trace(qs, key=KEY):
        r = c.post("/api/decode", data=dict(case_id=case, key=key, text=" ".join(REWRITES["rewrites"][q] for q in qs)))
        assert r.is_success, r.text
        return r.json()
    for centre, p in perms.items():
        got = trace(p)
        assert got["result"]["best_centre"] == centre and got["result"]["channel"] == "order", got["result"]
        assert len(got["content"]["rows"]) == 10 and got["content"]["total"] == 10
    p = perms["West"]
    clear = [q for q in p if q not in (0, 7)]                    # those two rewrites are only guessed
    swapped = [{clear[0]: clear[1], clear[1]: clear[0]}.get(q, q) for q in p]
    for qs in (p[:5], swapped, sorted(p), sorted(p, reverse=True), clear[3::-1] + clear[4:]):
        r = trace(qs)
        assert not r["result"]["accept"] and not any(i in json.dumps(r["result"]) for i in IDS), qs
    moved = [q for q in p if q != 7]
    moved.insert(0 if p.index(7) > 4 else 9, 7)                 # only a guessed question is out of place: named, with a note
    note = trace(moved)["result"]
    assert note["best_centre"] == "West" and 8 in note["evidence"]["order"]["review"], note
    wrong = trace(p, "some-other-key-456")
    assert wrong["result"]["issued_mismatch"] and "content" not in wrong
    saved = c.get("/api/results/" + trace(p)["id"]).json()     # no question text is stored
    assert set(saved["content"]["rows"][0]) == {"question", "score", "changed"}
    assert c.get(f"/api/results/{saved['id']}/report").content.startswith(b"%PDF")


def test_long_texts_trace_despite_a_wrong_guess():
    """40 questions, 12 rewritten ones leaked: a guessed match must not spoil an order that is clear without it."""
    ids, k = ["East", "West", "North"], b"z" * 32
    meta, named, guessed = dict(centres=ids, order=[[0, ""]]), 0, 0
    exam = Exam(MOCK)
    for t in range(30):
        centre = f"{ids[t % 3]}"
        key = bytes([t]) + k[1:]
        text = " ".join(REWRITES["rewrites"][q] for q in order.permutation(key, centre, [[0, ""]], 40)[t % 20:t % 20 + 12])
        r, _, _ = layers.investigate(MOCK, meta, key, .001, [], [text])
        named += r["accept"] and r["best_centre"] == centre
        assert not r["accept"] or r["best_centre"] == centre
        guessed += any(x.get("guess") for x in exam.find(text)[0])
    assert named >= 29 and guessed, (named, guessed)


def test_photo_of_a_shuffled_copy_is_measured_on_its_own_layout(case):
    c = client("order-photo", "investigator")
    with zipfile.ZipFile(f"{main.DATA}/{case}/copies.zip") as z, pymupdf.open(stream=z.read("copies/North.pdf"), filetype="pdf") as pdf:
        page = pdf[0].get_pixmap(dpi=170)
    img = cv2.imdecode(np.frombuffer(page.tobytes("png"), np.uint8), 1)
    for name, view, layer in (("page", img, "spacing+order"), ("crop", img[int(.3 * len(img)):int(.6 * len(img))], "spacing")):
        r = c.post("/api/decode", data=dict(case_id=case, key=KEY),
                   files={"photo": (name + ".jpg", cv2.imencode(".jpg", view)[1].tobytes())}).json()
        assert r["result"]["best_centre"] == "North", (name, r["result"])
        assert layer in r["result"]["channel"] and r["photos"][0]["overlay"]


def test_sections_limits_and_review(case, tmp_path):
    two = [[0, "Part A"], [5, "Part B"]]
    p = order.permutation(b"k" * 32, "C", two, 10)
    assert set(p[:5]) == set(range(5)) and order.capacity(two, 10, .0005) == 7
    with pytest.raises(ValueError, match="only 14,400 orders"):
        order.preflight(b"k" * 32, [f"C{i}" for i in range(8)], two, 10, .0005)
    c = client("order-prep2", "preparer")
    paper = json.dumps(dict(SHORT, sections=two))
    files = {"paper": ("p.json", paper), "centres": ("c.csv", "\n".join(IDS))}
    info = c.post("/api/inspect", files=files, data=dict(layered="false", shuffle="true")).json()["order"]
    assert info["most"] == 7 and [s["size"] for s in info["sections"]] == [5, 5] and not info["refers"]
    bad = {"paper": ("p.json", paper), "centres": ("c.csv", "\n".join(f"C{i}" for i in range(8)))}
    assert c.post("/api/prepare", files=bad, data=dict(key=KEY, shuffle="true")).status_code == 400
    txt = {"paper": ("p.txt", "Title\n\nPart A\n\nName a gas.\n\nName a metal.\n\nPart B\n\nExplain rain."), "centres": files["centres"]}
    assert [s["name"] for s in c.post("/api/inspect", files=txt, data=dict(layered="false", shuffle="true")).json()["order"]["sections"]] == ["Part A", "Part B"]


def test_false_matches_stay_inside_the_budget():
    """Unrelated orders against keyed centres: the bound N / k! must hold (here 6 questions, 50 centres: 50/720)."""
    rng, ids, hits = np.random.default_rng(3), [f"C{i}" for i in range(50)], 0
    for t in range(600):
        e = order.evidence([list(map(int, rng.permutation(10)[:6]))], t.to_bytes(32, "big"), ids, [[0, ""]], 10, .08)
        hits += e["accept"]
    assert hits / 600 < 50 / 720 + .03, hits


def test_three_layers_share_the_same_budget():
    ok = dict(accept=True, best_centre="a", p_best=1e-5, ranking=[("a", 1.)])
    r = layers.decide(None, dict(ok), ["a", "b"], .001, dict(ok))
    assert r["accept"] and r["channel"] == "wording+order" and r["p_best"] == pytest.approx(3e-5)
    assert all(v["threshold"] == pytest.approx(.001 / 3) for v in r["evidence"].values())
    assert not layers.decide(None, dict(ok), ["a", "b"], .001, dict(ok, best_centre="b"))["accept"]


def test_hostile_text_is_matched_in_linear_time():
    exam = Exam(json.loads(Path("data/mock_papers/layered.json").read_text("utf8")))
    for text in ("[" * 200_000, "\n" * 200_000, "." * 200_000, "[ " * 100_000, "1 \n" * 60_000):
        started = time.perf_counter()
        rewrite.numbers(text), exam.find(text)
        assert time.perf_counter() - started < 5, text[:4]
