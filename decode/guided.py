"""Conservative English OCR post-processing. Never receives a key or a centre.

Use the shared parts of the approved readings to locate a line. Variant
words are evidence from OCR, never completions from the question bank.
"""
from collections import Counter
from difflib import SequenceMatcher
import re

from common.wording import SECOND, shingles, tokens

WORD = re.compile(r"[^\W_]+")
KEEP = set("not no none nor only except never all least most more less true false must".split())


def _template(versions):
    """Keep words occurring identically and in order across every version."""
    base = tokens(versions[0])
    stable = set(range(len(base)))
    protected = set()
    for version in versions[1:]:
        other = tokens(version)
        for op, a, b, c, d in SequenceMatcher(None, base, other, autojunk=False).get_opcodes():
            if op != "equal":
                stable.difference_update(range(a, b))
                protected.update(base[a:b])
                protected.update(other[c:d])
    return [w for i, w in enumerate(base) if i in stable], protected


def _similar(a, b):
    if a == b:
        return 1.
    if (min(len(a), len(b)) < 3 or max(len(a), len(b)) > 36
            or abs(len(a) - len(b)) > 2 or not a.isascii() or not a.isalpha()
            or not b.isascii() or not b.isalpha()):
        return 0.
    ratio = SequenceMatcher(None, a, b, autojunk=False).ratio()
    return .65 if ratio >= (.70 if max(len(a), len(b)) >= 4 else .66) else 0.


def _align(words, template, cache):
    """Weighted ordered word alignment. Gaps never generate output tokens."""
    prev = [(0., ())] * (len(template) + 1)
    for i, word in enumerate(words):
        row = [(0., ())]
        for j, target in enumerate(template):
            key = word, target
            if key not in cache:
                cache[key] = _similar(word, target)
            gain = cache[key]
            best = max(prev[j + 1], row[-1], key=lambda x: x[0])
            if gain and prev[j][0] + gain > best[0]:
                best = prev[j][0] + gain, prev[j][1] + ((i, target),)
            row.append(best)
        prev = row
    return prev[-1]


def _hits(text, plan):
    grams = shingles(text)
    if plan.extended:
        grams |= shingles(text, 5)
    return grams.intersection(plan.lookup)


class PaperGuide:
    def __init__(self, paper, plan):
        self.plan = plan
        self.templates = []
        self.vocabulary = set(KEEP)
        extras = paper.get("extra_readings", [None] * len(plan.questions))
        readings = []
        for q, alt, extra in zip(plan.questions, plan.alternatives, extras, strict=True):
            versions = [q, alt, *(extra or [])] if alt else [q]
            readings.append([set(tokens(version)) for version in versions])
            for version in versions:
                self.vocabulary.update(tokens(version))
            template, protected = _template(versions)
            if 3 <= len(template) <= 100:
                self.templates.append((template, set(template), protected))
        # A word unique to that side must be present in new evidence. Never
        # infer a choice from a missing "and", or from rearrangement alone.
        self.markers = {}
        for pos, index in enumerate(plan.indices):
            bit = 2 if index >= SECOND else 1
            sides = [set(), set()]
            for mask, words in enumerate(readings[index % SECOND]):
                sides[int(bool(mask & bit))].update(words)
            for value in (0, 1):
                self.markers[pos, value] = sides[value] - sides[1-value]

    def _match(self, text):
        spans = [m for m in WORD.finditer(text) if not m.group().isdecimal()]
        words = [m.group().casefold() for m in spans]
        if not 3 <= len(words) <= 80:
            return None
        # Shortlist by shared words only. Ignore lines with no distinct context.
        seen = set(words)
        ranks = sorted(((len(seen & vocab), i) for i, (_, vocab, _) in enumerate(self.templates)),
                       reverse=True)
        if not ranks or ranks[0][0] < 2 or (len(ranks) > 10 and ranks[10][0] == ranks[0][0]):
            return None
        cache, scores = {}, []
        for overlap, i in ranks[:10]:
            if overlap < 2:
                break
            score, pairs = _align(words, self.templates[i][0], cache)
            scores.append((score, i, pairs))
        scores.sort(reverse=True)
        score, index, pairs = scores[0]
        if (score < max(2.6, .43 * len(words))
                or len(scores) > 1 and score - scores[1][0] < .85):
            return None
        protected = self.templates[index][2]
        # No changes to genuine exam words, quantities, variant tokens or negations.
        for i, target in reversed(pairs):
            if words[i] in self.vocabulary or target in KEEP or target in protected:
                continue
            span = spans[i]
            text = text[:span.start()] + target + text[span.end():]
        return score, index, text

    def _suggest(self, raw, other):
        text = raw["text"]
        main = self._match(text)
        second = self._match(other["text"]) if other else None
        if main and second and main[1] != second[1]:
            return text, True
        if not (main or second):
            return text, False
        protected = self.templates[(main or second)[1]][2]
        def markers(s):
            return Counter(w for w in tokens(s) if w in protected)
        # If readers report competing instruction words, let the reviewer decide.
        if other and (markers(text) - markers(other["text"])) and (markers(other["text"]) - markers(text)):
            return text, True
        if (second and raw["uncertain"] and second[0] >= (main[0] if main else 0) + 1.5
                and not (markers(text) - markers(other["text"]))
                and re.findall(r"\d+", text) == re.findall(r"\d+", other["text"])
                and set(tokens(text)) & KEEP == set(tokens(other["text"])) & KEEP):
            return second[2], True
        return (main[2] if main else text), False

    def review(self, rows):
        raw, result = [], []
        for primary, other in rows:
            if not primary:
                continue
            raw.append(primary)
            text, check = self._suggest(primary, other)
            if text != primary["text"] and not self._safe(primary["text"], text):
                text, check = primary["text"], True
            result.append(dict(text=text, uncertain=bool(check or primary["uncertain"] or text != primary["text"])))
        # Also protect phrases spanning two OCR lines and contradictory fragments.
        if not self._safe("\n".join(r["text"] for r in raw), "\n".join(r["text"] for r in result)):
            result = [dict(row, uncertain=True) for row in raw]
        return dict(lines=result, raw_lines=raw, guided=True)

    def _safe(self, original, proposed):
        before = _hits(original, self.plan)
        after = _hits(proposed, self.plan)
        old = Counter(self.plan.lookup[g] for g in before)
        new = Counter(self.plan.lookup[g] for g in after)
        if not before <= after:
            return False
        for (pos, value), count in new.items():
            owner = pos, value
            if count <= old[owner]:
                continue
            added = [g for g in after - before if self.plan.lookup[g] == owner]
            if (new[pos, 1-value] or not any(self.markers[owner].intersection(g) for g in added)):
                return False
        return True
