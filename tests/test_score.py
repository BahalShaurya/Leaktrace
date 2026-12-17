import itertools, json, numpy as np, pytest
from common.keys import SignBank
from decode import score

@pytest.mark.parametrize("n", [1, 5, 12])
def test_tail_prob_matches_brute_force(n):
    a = np.random.default_rng(n).random(n) + 0.05
    sums = np.array([np.dot(s, a) for s in itertools.product((-1, 1), repeat=n)])
    ts = np.linspace(-a.sum(), a.sum() * 0.98, 40)
    exact = np.array([(sums >= t - 1e-12).mean() for t in ts]); got = score.tail_prob(a, ts)
    assert (got >= exact - 1e-12).all()                                # never understates the chance of a false match
    near = np.array([(sums >= t - a.sum() * 1e-3).mean() for t in ts])
    assert (got <= near + 1e-12).all()                                 # and is tight

def test_tail_prob_extremes():
    a = np.ones(60)
    assert score.tail_prob(a, 60)[0] == pytest.approx(2.0 ** -60)      # far beyond what any number of sampled wrong keys could show
    assert score.tail_prob(a, 61)[0] == 0 and score.tail_prob(a, -60)[0] == 1
    assert score.tail_prob(np.zeros(0), 0.0)[0] == 1

def _toy_layout():
    rng = np.random.default_rng(0); pages = []
    for p in range(2):
        pages.append(dict(index=p, lines=[dict(id=i, words=list(range(int(rng.integers(1, 14))))) for i in range(21)]))
    return dict(pages=pages)

def test_p_value_agrees_with_real_wrong_keys():
    """The calculation assumes fair independent bits; check it against scores of 20,000 actual keyed patterns."""
    bank = SignBank("k", _toy_layout(), [f"N{i}" for i in range(20000)]); rng = np.random.default_rng(1)
    G, L = bank.S_gap.shape[1], bank.S_line.shape[1]
    rg, qg, rl, ql = rng.normal(0, 1, G), rng.random(G) * (bank.gap_pair >= 0), rng.normal(0, 1, L), rng.random(L) * (bank.line_pair >= 0)
    T, den = score.scores(bank, rg, qg, rl, ql); a = score.bit_amplitudes(bank, rg, qg, rl, ql)
    assert np.abs(T * den).max() <= a.sum() + 1e-3
    for q in (0.5, 0.1, 0.01, 0.001):
        t = np.quantile(T, 1 - q); p = score.tail_prob(a, t * den)[0]
        assert abs(p - q) < 4 * np.sqrt(q * (1 - q) / len(T)) + 0.002 * q

def test_pairs_match_the_embedded_signs():
    bank = SignBank("k", _toy_layout(), ["A", "B", "C"])
    for S, pair, sgn in ((bank.S_gap, bank.gap_pair, bank.gap_sgn), (bank.S_line, bank.line_pair, bank.line_sgn)):
        assert ((pair >= 0) == (S[0] != 0)).all()
        for row in S:
            for b in range(pair.max() + 1): assert len(set(row[pair == b] * sgn[pair == b])) == 1

def test_odds_wording():
    assert score.odds_text(0.5) == "more than 1 in 10" and score.odds_text(0.0009) == "less than 1 in 1,111"
    assert score.odds_text(1e-40) == score.odds_text(0.0) == "less than 1 in 1,000,000"
