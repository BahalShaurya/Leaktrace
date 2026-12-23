"""Question order as a keyed mark: every centre gets the same questions in its own order.

The order survives retyping and rewording. It is lost when a leaker rearranges the questions.
Questions move only inside their own section (Part A, Part B ...).

Evidence: k questions of one section, read from one text, could stand in k! orders. An unrelated
centre's order is an independent uniform shuffle, so it agrees with probability 1/k!. Different
sections and texts that share no question are independent, so their chances multiply. The bound
over N centres is N / (k1! k2! ...). One question out of place withholds the result.
"""
import hmac
import math
import re

HEADING = re.compile(r"\W*(part|section|भाग|खंड|खण्ड)\W*([a-z]|[ivx]{1,4}|\d{1,2}|[क-ङ]|[०-९]{1,2})\W*", re.I)
# "your answer to question 3", "the passage above", "Q4", "previous question", "OR"
REFERS = re.compile(r"\b(?:questions?|q)\s*\.?\s*\d|\b(?:previous|preceding|above|foregoing)\b|\bnext\s+question|\bpart\s*\(?[a-h1-9ivx]+\b|^\s*or\b"
                    r"|(?:उपर्युक्त|उपरोक्त|पिछले)|प्रश्न\s*(?:संख्या\s*)?[0-9०-९]", re.I)


def check(sections, n):
    """[[first question, label], ...] -> validated copy; the whole paper is one section by default."""
    if sections in (None, []):
        return [[0, ""]]
    ok = (isinstance(sections, list) and all(isinstance(s, list) and len(s) == 2 and type(s[0]) is int and isinstance(s[1], str)
                                             and len(s[1]) <= 60 for s in sections))
    starts = [s[0] for s in sections] if ok else []
    if not ok or starts != sorted(set(starts)) or starts[0] < 0 or starts[-1] >= n:
        raise ValueError("Each section needs a starting question and a short name, in paper order.")
    return ([[0, ""]] if starts[0] else []) + [[i, label.strip()] for i, label in sections]


def groups(sections, n):
    starts = [s[0] for s in sections] + [n]
    return [range(a, b) for a, b in zip(starts, starts[1:])]


def orders(sections, n):
    return math.prod(math.factorial(len(g)) for g in groups(sections, n))


def permutation(key, centre, sections, n):
    """Printed position -> original question index."""
    seed = hmac.digest(key, b"order-v1/" + centre.encode(), "sha256")
    return [q for g in groups(sections, n) for q in sorted(g, key=lambda q: hmac.digest(seed, q.to_bytes(4, "big"), "sha256"))]


def apply(paper, order):
    return {**paper, "questions": [paper["questions"][q] for q in order]}


def capacity(sections, n, alpha):
    """Largest number of centres that a complete, untouched order can tell apart below alpha."""
    return max(0, math.ceil(alpha * orders(sections, n)) - 1)


def needed(n_centres, alpha, sections=((0, ""),), n=99):
    """Fewest questions that have to be read in order. Sections shuffle separately, so fill the longest ones first."""
    count, ways = 0, 1
    for size in sorted((len(g) for g in groups(sections, n)), reverse=True):
        for k in range(1, size + 1):
            if n_centres / ways < alpha:
                return count
            count, ways = count + 1, ways * k
    return count


def refers(questions):
    """Questions that seem to depend on their place in the paper (1-based)."""
    return [i for i, q in enumerate(questions, 1) if REFERS.search(q)]


def preflight(key, centres, sections, n, alpha):
    most = capacity(sections, n, alpha)
    if len(centres) > most:
        raise ValueError(f"Shuffling inside these sections gives only {orders(sections, n):,} orders, enough to tell apart "
                         f"{most} centre{'' if most == 1 else 's'}. Remove the section names to shuffle the whole paper, or turn shuffling off.")
    seen = {tuple(range(n))}      # nobody gets the unmarked original's order
    for c in centres:
        order = tuple(permutation(key, c, sections, n))
        if order in seen:
            return False
        seen.add(order)
    return True


def disjoint(sequences):
    """Texts that overlap are not independent: keep each question in the longest text that shows it."""
    seen, out = set(), []
    for seq in sorted(sequences, key=len, reverse=True):
        kept = [q for q in dict.fromkeys(seq) if q not in seen]
        seen.update(kept)
        out.append(kept)
    return out


def evidence(sequences, key, centres, sections, n, alpha):
    """sequences: per text, original question numbers (0-based) in the order the text shows them."""
    where = {q: g for g, qs in enumerate(groups(sections, n)) for q in qs}
    runs = []
    for seq in disjoint(sequences):
        for g in set(where[q] for q in seq):
            run = [q for q in seq if where[q] == g]
            if len(run) > 1:
                runs.append(run)
    ways = math.prod(math.factorial(len(r)) for r in runs)
    seen = len({q for s in sequences for q in s})
    p = min(1., len(centres) / ways)
    out = dict(accept=False, channel="order", observed=seen, available=n, minimum=needed(len(centres), alpha, sections, n),
               threshold=alpha, p_best=p, ranking=[])
    fits = []
    for c in centres:
        place = {q: i for i, q in enumerate(permutation(key, c, sections, n))}
        if all(place[a] < place[b] for r in runs for a, b in zip(r, r[1:])):
            fits.append(c)
    out["fits"] = fits            # internal: never sent to the browser
    if p >= alpha:
        return dict(out, reason="Too few questions in a readable order.")
    if len(fits) != 1:
        return dict(out, reason="The questions are in an order that was not issued. They may have been rearranged, or taken from "
                                "several copies or from the unmarked original.")
    return dict(out, accept=True, best_centre=fits[0], ranking=[(fits[0], 1.)])


if __name__ == "__main__":
    import random
    ids, rng = [f"C{i}" for i in range(50)], random.Random(1)
    two = check([[0, "Part A"], [5, "Part B"]], 10)
    assert orders(two, 10) == 14400 and capacity(two, 10, .0005) == 7 and needed(10, .0005) == 8 and needed(4, .0005, two, 10) == 10
    assert preflight(b"k" * 32, ids, [[0, ""]], 10, .0005)
    mine = permutation(b"k" * 32, "C7", [[0, ""]], 10)
    assert evidence([mine], b"k" * 32, ids, [[0, ""]], 10, .0005)["best_centre"] == "C7"
    assert not evidence([mine[:6]], b"k" * 32, ids, [[0, ""]], 10, .0005)["accept"]
    swapped = [mine[1], mine[0], *mine[2:]]
    assert not evidence([swapped], b"k" * 32, ids, [[0, ""]], 10, .0005)["accept"]
    # An innocent list of centres is matched no more often than the bound allows (4 questions, 3 centres: 3/24).
    hits = sum(bool(evidence([rng.sample(range(10), 4)], bytes([t % 256, t // 256]) * 16, ids[:3], [[0, ""]], 10, .2)["fits"]) for t in range(4000))
    assert abs(hits / 4000 - (1 - (23 / 24) ** 3)) < .02, hits
    assert refers(["Use your answer to question 3.", "Name two gases.", "Explain the passage above."]) == [1, 3]
    print("order self-check passed", hits / 4000)
