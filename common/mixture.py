"""Unnamed veto for an interleaving of multiple issued wording patterns."""
from itertools import combinations
from math import comb


def screen(agreements, n):
    """Require full coverage and at least two exclusive votes per contributor.

    Under independent unrelated codes the probability of complete coverage
    by a fixed k-tuple is (1 - 2**-k)**n. Charge all possible tuples and
    both sizes. This is a screening threshold only. It cannot name a source.
    """
    full = (1 << n) - 1
    for size in (2, 3):
        count = comb(len(agreements), size)
        bound = 2 * count * (1 - 2 ** -size) ** n
        if not count or bound > .05:
            continue
        # Bound work on large rosters. Still charge for the full roster.
        limit = 200 if size == 2 else 50
        pool = sorted(agreements, key=int.bit_count, reverse=True)[:limit]
        for group in combinations(pool, size):
            a, b = group[:2]
            c = group[2] if size == 3 else 0
            if a | b | c != full:
                continue
            if min((a & ~(b | c)).bit_count(), (b & ~(a | c)).bit_count()) < 2:
                continue
            if size == 3 and (c & ~(a | b)).bit_count() < 2:
                continue
            return dict(size=size, bound=bound, limited=len(agreements) > limit)
    return None
