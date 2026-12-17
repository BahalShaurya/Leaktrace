"""Keyed wording choices for reviewed exam questions."""
from __future__ import annotations

import hmac
import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass

from common.config import DEFAULT_ALPHA
from common.mixture import screen


def join_devanagari_marks(text):
    """PDF extractors may put a line break between a base and its vowel sign."""
    return re.sub(r"(?<=[\u0900-\u097f])\s+(?=[\u093e-\u094f\u0962\u0963])", "", text)


def tokens(text):
    # Preserve combining marks (including Hindi vowel signs). Ignore punctuation,
    # whitespace, case and standalone question numbers in transcripts.
    t = unicodedata.normalize("NFKC", join_devanagari_marks(text)).casefold()
    words = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in t)
    return [w for w in words.split() if not w.isdecimal()]


def shingles(text, size=4):
    words = tokens(text)
    return set(zip(*(words[i:] for i in range(size))))


def quantities(text):
    """Catch common editing mistakes. Semantic equivalence still requires a human."""
    return Counter(re.findall(r"\[[^\]]+\]|\d+(?:[.:,/]\d+)*%?", text))


def min_choices(n_centres, alpha=DEFAULT_ALPHA / 2):
    # Half the case error budget per channel. Strict inequality at threshold.
    return math.floor(math.log2(n_centres / alpha)) + 1


SECOND = 1 << 31  # Separate keyed input for the second edit, preserving v1 indices.


@dataclass
class Plan:
    questions: list
    alternatives: list
    indices: list
    lookup: dict
    extended: bool = False

    def observe(self, text):
        """Each choice votes at most once. Contradictory fragments are erasures."""
        return self.observe_many([text])[0]

    def observe_many(self, texts):
        """Pool distinct phrases without manufacturing phrases across crop boundaries."""
        hits = [[0, 0] for _ in self.indices]
        grams = set()
        for text in texts:
            grams.update(shingles(text))
            if self.extended:
                grams.update(shingles(text, 5))
        for gram in grams:
            if gram in self.lookup:
                pos, bit = self.lookup[gram]
                hits[pos][bit] += 1
        observed = [int(b > a) if max(a, b) >= 2 and min(a, b) < 2 else None
                    for a, b in hits]
        return observed, sum(min(a, b) >= 2 for a, b in hits)

    def apply(self, paper, bits):
        questions = self.questions.copy()
        masks = defaultdict(int)
        for index, bit in zip(self.indices, bits, strict=True):
            if bit == 1:
                masks[index % SECOND] |= 2 if index >= SECOND else 1
        for i, mask in masks.items():
            questions[i] = (self.alternatives[i] if mask == 1
                            else paper["extra_readings"][i][mask - 2])
        return {**paper, "questions": questions}


def compile_plan(paper, n_centres, alpha=DEFAULT_ALPHA / 2):
    questions = paper["questions"]
    alts = paper.get("alternatives")
    if not isinstance(alts, list) or len(alts) != len(questions):
        raise ValueError("Provide one reviewed alternative or null per question in the JSON alternatives array.")
    indices = [i for i, alt in enumerate(alts) if alt is not None]
    if "extra_readings" in paper:
        indices, lookup, weak = multi_index(paper)
    else:
        lookup, weak = phrase_index(paper, indices)
    minimum = min_choices(n_centres, alpha)
    if len(indices) < minimum:
        raise ValueError(f"Need at least {minimum} reviewed choices for {n_centres} centres. Found {len(indices)}.")
    if weak:
        raise ValueError(f"Question {weak[0]+1} needs two distinctive four-word phrases per version.")
    return Plan(questions, alts, indices, lookup, paper.get("grammar_version") == 1)


def phrase_index(paper, indices):
    """When just the first or last word changes, require a longer exact context."""
    questions = paper["questions"]
    alts = paper["alternatives"]
    owners = defaultdict(set)
    # Discard every phrase shared across questions or across the two readings.
    fixed = [paper["title"], paper["subtitle"], *paper["instructions"]]
    fixed.extend(q for q, alt in zip(questions, alts) if alt is None)
    for text in fixed:
        for gram in shingles(text):
            owners[gram].add(None)
    for pos, i in enumerate(indices):
        alt = alts[i]
        if not isinstance(alt, str) or not alt.strip():
            raise ValueError(f"Question {i+1} needs a nonempty alternative or null.")
        if quantities(questions[i]) != quantities(alt):
            raise ValueError(f"Question {i+1} changes numbers or bracketed marks.")
        for bit, text in enumerate((questions[i], alt)):
            for gram in shingles(text):
                owners[gram].add((pos, bit))
    lookup = {g: next(iter(v)) for g, v in owners.items() if len(v) == 1 and None not in v}
    counts = defaultdict(int)
    for pair in lookup.values():
        counts[pair] += 1
    if paper.get("grammar_version") == 1:
        # An edge edit has only one distinctive four-word window. Its
        # five-word extension must contain that same unique window. This
        # remains a single vote, never two independent observations.
        for pos, i in enumerate(indices):
            for bit, text in enumerate((questions[i], alts[i])):
                owner = (pos, bit)
                if counts[owner] != 1:
                    continue
                for gram in shingles(text, 5):
                    if owner in (lookup.get(gram[:4]), lookup.get(gram[1:])):
                        lookup[gram] = owner
                        counts[owner] += 1
    weak = [i for pos, i in enumerate(indices) if min(counts[pos, 0], counts[pos, 1]) < 2]
    return lookup, weak


def code(key, centre, indices):
    seed = hmac.digest(key, b"wording-v1/" + centre.encode(), "sha256")
    return [hmac.digest(seed, i.to_bytes(4, "big"), "sha256")[0] & 1 for i in indices]


def preflight(plan, key, centres):
    """Reject codes that would give a tied or fragile clean transcript."""
    seen = []
    for centre in centres:
        bits = code(key, centre, plan.indices)
        packed = int("".join(map(str, bits)), 2)
        if min(bits.count(0), bits.count(1)) < 2 or any(
                (packed ^ other).bit_count() < 3 for other in seen):
            raise ValueError("Wording patterns are too similar for this case. Add more reviewed pairs.")
        seen.append(packed)


def binomial_tail(matches, n):
    return sum(math.comb(n, k) for k in range(matches, n + 1)) / (1 << n)


def score_text(plan, observed, key, centres, alpha=DEFAULT_ALPHA / 2):
    visible = [(i, bit) for i, bit in enumerate(observed) if bit is not None]
    n = len(visible)
    result = dict(accept=False, channel="wording", observed=n, available=len(plan.indices),
                  threshold=alpha, ranking=[])
    if n < min_choices(len(centres), alpha) or min(observed.count(0), observed.count(1)) < 2:
        return dict(result, reason="Too few distinctive readings from both versions.")
    indices = [plan.indices[i] for i, _ in visible]
    ranked, patterns = [], []
    # A second long, exact run can indicate a splice even if its overall
    # score is low. This is a veto only, never a way to create a lead.
    run = "1" * min_choices(len(centres), alpha)
    sections = set()
    for centre in centres:
        expected = code(key, centre, indices)
        agreement = "".join("1" if bit == expected[i] else "0"
                            for i, (_, bit) in enumerate(visible))
        matches = agreement.count("1")
        if run in agreement:
            sections.add(centre)
        ranked.append((matches, centre))
        patterns.append(int(agreement, 2))
    ranked.sort(reverse=True)
    best, centre = ranked[0]
    p = min(1., len(centres) * binomial_tail(best, n))
    result.update(matches=best, p_best=p)
    mixture = screen(patterns, n, [i % SECOND for i in indices]) if best < n - 1 else None
    if mixture:
        return dict(result, reason="Interleaved wording is consistent with multiple copies.",
                    ambiguous=True, mixture=mixture)
    if best < n and sections - {centre} and (centre in sections or p < alpha):
        return dict(result, reason="Different sections suggest conflicting copies.", ambiguous=True)
    if p >= alpha:
        return dict(result, reason="Wording evidence is below the decision threshold.")
    # A statistically unusual partial match can still hide other contributors.
    # Require 90% agreement for a wording lead, even on long transcripts.
    if best * 10 < n * 9:
        return dict(result, reason="Over 10% of readable choices disagree with the leading pattern.",
                    ambiguous=True)
    if len(ranked) > 1 and best < n:
        # Even a single contradictory reading could be a sparse substitution.
        # It could also be a transcription error. Don't label it as collusion.
        expected = code(key, centre, indices)
        review = sorted({indices[j] % SECOND + 1 for j, (_, bit) in enumerate(visible)
                         if bit != expected[j]})
        return dict(result, ambiguous=True, review=review,
                    reason="Some choices disagree. Check the original wording for a transcription error or a substituted question.")
    if len(ranked) > 1:
        second = ranked[1][0]
        if best - second < 3 or len(centres) * binomial_tail(second, n) < alpha:
            return dict(result, reason="Wording evidence is ambiguous across centres.", ambiguous=True)
    return dict(result, accept=True, best_centre=centre, ranking=[(centre, best / n)])


def multi_index(paper):
    """Only evidence invariant to the other edit may support this choice."""
    indices, owners = [], defaultdict(set)
    fixed = [paper["title"], paper["subtitle"], *paper["instructions"]]
    for i, (q, alt, extra) in enumerate(zip(paper["questions"], paper["alternatives"],
                                              paper["extra_readings"], strict=True)):
        if not alt:
            fixed.append(q)
            continue
        indices.append(i)
        if extra:
            indices.append(SECOND + i)
        for mask, text in enumerate([q, alt, *(extra or [])]):
            if quantities(text) != quantities(q):
                raise ValueError(f"Question {i+1} changes numbers or marks.")
            for gram in shingles(text) | shingles(text, 5):
                owners[gram].add((i, mask))
    for text in fixed:
        for gram in shingles(text) | shingles(text, 5):
            owners.pop(gram, None)
    positions = {index: pos for pos, index in enumerate(indices)}
    # A phrase appearing in versions 0 and 2, for example, means edit A is
    # absent regardless of edit B. Discard phrases specific to one combination.
    dual = {(0, 2): (0, 0), (1, 3): (0, 1), (0, 1): (SECOND, 0), (2, 3): (SECOND, 1)}
    single = {(0,): (0, 0), (1,): (0, 1)}
    lookup = {}
    for gram, hits in owners.items():
        i = next(iter(hits))[0]
        if any(q != i for q, _ in hits):
            continue
        mapping = dual if paper["extra_readings"][i] else single
        match = mapping.get(tuple(sorted(mask for _, mask in hits)))
        if match:
            offset, bit = match
            lookup[gram] = (positions[i + offset], bit)
    # Only allow a longer context as an extension of its own unique 4-gram.
    counts = Counter(owner for gram, owner in lookup.items() if len(gram) == 4)
    lookup = {g: v for g, v in lookup.items() if len(g) == 4 or
              (counts[v] == 1 and v in (lookup.get(g[:4]), lookup.get(g[1:])))}
    counts = Counter(lookup.values())
    weak = [index % SECOND for pos, index in enumerate(indices)
            if min(counts[pos, 0], counts[pos, 1]) < 2]
    return indices, lookup, weak
