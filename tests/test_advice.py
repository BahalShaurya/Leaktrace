"""Advice after an unsuccessful analysis names the problem that the measurements show."""
import pytest
from decode.advice import advise, photo_problem, TEXT

def ph(lines=30, strength=150, sharp=.08, w=1600, h=1200): return dict(diag=dict(width=w, height=h, sharpness=sharp, lines_visible=lines), strength=strength)
NO = dict(accept=False, strength=5)

@pytest.mark.parametrize("photo,code", [(ph(), None), (ph(lines=2, strength=9), "few_lines"), (ph(strength=10), "unclear"), (ph(strength=10, sharp=.02), "blurry"),
    (ph(lines=None, sharp=.02), "blurry"), (ph(lines=None, w=450, h=600), "small"), (ph(lines=None), "unmatched"), ({}, "unmatched")])
def test_problem_of_one_photo(photo, code): assert photo_problem(photo) == code

def test_advice_is_only_given_when_nothing_was_named(): assert advise(dict(accept=True), [ph()], 200, 1e-3) == []
def test_clear_photo_without_a_pattern_does_not_ask_for_a_better_photo(): assert [a["code"] for a in advise(dict(accept=False, strength=150), [ph()], 200, 1e-3)] == ["no_pattern"]
def test_conflict_comes_first(): assert [a["code"] for a in advise(dict(accept=False, strength=150, conflict=["A", "B"]), [ph(), ph()], 200, 1e-3)] == ["conflict"]
def test_each_problem_names_its_photos():
    out = advise(NO, [ph(lines=2, strength=9), ph(lines=None, sharp=.02), ph(lines=3, strength=9)], 200, 1e-3); assert {a["code"]: a["photos"] for a in out} == {"few_lines": [1, 3], "blurry": [2]}
def test_a_shared_problem_and_a_fine_photo():
    assert advise(NO, [ph(lines=2, strength=9)] * 2, 200, 1e-3)[0]["photos"] == [] and advise(NO, [ph(lines=8, strength=20)], 200, 1e-3)[0]["code"] == "more"
def test_every_advice_has_text(): assert all(t and x for t, x in TEXT.values())

def test_wording_cases():
    codes = lambda r, s: [a["code"] for a in advise(dict(accept=False, **r), s, 200, 1e-3)]
    assert codes(dict(ambiguous=True), [ph()]) == ["mixed"] and codes({}, []) == ["more_text"] and codes(dict(issued_mismatch=True), [ph()]) == []
    assert codes(dict(evidence=dict(spacing={}, wording={})), [ph()]) == ["more"]      # "evidence" holds both layers there, not a number
