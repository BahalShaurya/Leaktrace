"""Several photos of one leak, and copies mixed line by line."""
import json, numpy as np, pytest
from common.keys import SignBank, word_offsets
from embed.typeset import render, rasterise
from degrade.simulate import Degrade, photograph, crop_for_lines
from decode import score
from decode.pipeline import Decoder, build_master

KEY, IDS = "combine-test-key", [f"U{i:03d}" for i in range(200)]

@pytest.fixture(scope="module")
def en():
    paper = json.load(open("data/mock_papers/english.json", encoding="utf-8")); _, lay, mp = build_master(paper, 14); dec = Decoder(lay, mp, KEY, IDS, .3, .3)
    page = lambda ci: rasterise(render(paper, word_offsets(lay, dec.bank, ci, .3, .3), 14)[0])[0]
    return lay, dec, page

def shot(page, lay, first, n, seed): return photograph(page, Degrade(out_width=1600, blur=1.0, noise=3, jpeg=85, seed=seed, crop=crop_for_lines(lay, 0, first, n)), lay["page_size_pt"])[0]

def test_small_crops_add_up(en):
    lay, dec, page = en; p = page(7); im = [shot(p, lay, f, 2, f) for f in (5, 9, 13, 17)]
    res, singles = dec.decode_many(im)
    assert not any(s["accept"] for s in singles)                                   # two lines are never enough over 200 centres
    assert res["accept"] and res["best_centre"] == "U007" and res["n_photos_used"] >= 2      # a 2-line crop can be unreadable

def test_repeating_a_photo_adds_nothing(en):
    lay, dec, page = en; im = shot(page(7), lay, 5, 3, 1)
    one, _ = dec.decode_many([im]); five, _ = dec.decode_many([im] * 5)
    assert five["p_best"] == pytest.approx(one["p_best"], rel=1e-6) and five["n_gaps"] == one["n_gaps"]

def test_photos_of_different_copies_are_not_merged(en):
    lay, dec, page = en; res, singles = dec.decode_many([shot(page(3), lay, 4, 10, 1), shot(page(9), lay, 12, 10, 2)])
    assert all(s["accept"] for s in singles) and not res["accept"] and res["conflict"] == ["U003", "U009"]

def test_unreadable_photo_does_not_spoil_the_rest(en):
    lay, dec, page = en; junk = (np.random.default_rng(0).random((500, 400)) * 255).astype(np.uint8)
    res, _ = dec.decode_many([junk, shot(page(5), lay, 4, 12, 3)]); assert res["accept"] and res["best_centre"] == "U005" and res["n_photos_used"] == 1
    res, _ = dec.decode_many([junk, junk]); assert not res["accept"] and res["reason"]

def _bank(): return SignBank(KEY, dict(pages=[dict(index=0, lines=[dict(id=i, words=list(range(12))) for i in range(34)])]), IDS)

def test_line_sources_finds_all_three_and_no_innocents():
    b = _bank(); rng = np.random.default_rng(0); q = (b.gap_pair >= 0).astype(float); line = np.array([g[1] for g in b.gap_ids]); full = extra = 0
    for t in range(40):
        src = rng.choice(200, 3, replace=False); who = src[rng.integers(3, size=34)]
        r = b.S_gap[who[line], np.arange(len(line))] + rng.normal(0, .35, len(line))
        T, den = score.scores(b, r, q, np.zeros(34), np.zeros(34)); d = score.decide(T, den, score.bit_amplitudes(b, r, q, np.zeros(34), np.zeros(34)), 1e-3)
        if not d["accept"]: continue
        got, lines = score.line_sources(b, r, q, d["candidates"], 1e-3); full += set(src) <= set(got); extra += len(set(got) - set(src)); assert sum(lines.values()) <= 34
    assert full >= 30 and extra == 0

def test_line_sources_adds_nobody_to_a_single_source():
    b = _bank(); rng = np.random.default_rng(1); q = (b.gap_pair >= 0).astype(float)
    for t in range(60):
        c = int(rng.integers(200)); r = b.S_gap[c] + rng.normal(0, .6, len(q)); assert score.line_sources(b, r, q, [c], 1e-3)[0] == [c]
