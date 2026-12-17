"""Advice after an unsuccessful analysis names the problem that the measurements show."""
import pytest
from decode.advice import advise, photo_problem, TEXT

def ph(lines=30, evidence=150, sharp=.08, w=1600, h=1200): return dict(diag=dict(width=w, height=h, sharpness=sharp, lines_visible=lines), gap_evidence=evidence)
NO = dict(accept=False, gap_evidence=5)

@pytest.mark.parametrize("photo,code", [(ph(), None), (ph(lines=2, evidence=9), "few_lines"), (ph(evidence=10), "unclear"), (ph(evidence=10, sharp=.02), "blurry"),
    (ph(lines=None, sharp=.02), "blurry"), (ph(lines=None, w=450, h=600), "small"), (ph(lines=None), "unmatched"), ({}, "unmatched")])
def test_problem_of_one_photo(photo, code): assert photo_problem(photo) == code

def test_advice_is_only_given_when_nothing_was_named(): assert advise(dict(accept=True), [ph()], 200, 1e-3) == []
def test_clear_photo_without_a_pattern_does_not_ask_for_a_better_photo(): assert [a["code"] for a in advise(dict(accept=False, gap_evidence=150), [ph()], 200, 1e-3)] == ["no_pattern"]
def test_conflict_comes_first(): assert [a["code"] for a in advise(dict(accept=False, gap_evidence=150, conflict=["A", "B"]), [ph(), ph()], 200, 1e-3)] == ["conflict"]
def test_each_problem_names_its_photos():
    out = advise(NO, [ph(lines=2, evidence=9), ph(lines=None, sharp=.02), ph(lines=3, evidence=9)], 200, 1e-3); assert {a["code"]: a["photos"] for a in out} == {"few_lines": [1, 3], "blurry": [2]}
def test_a_shared_problem_and_a_fine_photo():
    assert advise(NO, [ph(lines=2, evidence=9)] * 2, 200, 1e-3)[0]["photos"] == [] and advise(NO, [ph(lines=8, evidence=20)], 200, 1e-3)[0]["code"] == "more"
def test_every_advice_has_text(): assert all(t and x for t, x in TEXT.values())
