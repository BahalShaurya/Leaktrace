"""Which questions of an exam does a leaked text contain, even if it was rewritten?

Content only: this compares meaning-bearing words with the exam and never sees a key or a centre.
A resemblance is a reason to look at the two texts side by side. It is not proof of a leak, and it
never counts as a watermark vote. ponytail: shared words, no language model, so a rewrite that
replaces every content word is missed; a local sentence-embedding model is the upgrade path.
"""
import math
import re
from collections import Counter

from common.wording import tokens

STOP = set("""a an the of and or to in on at for with by from as is are was were be been being that this these those it its if then than
there their them they he she his her you your we our us i which what who whom whose how why when where do does did can could would should will
may might must not no any all some each every both either one two three four five six seven eight nine ten first second following given below above
name list state give write explain describe define mention identify discuss outline distinguish differentiate compare contrast evaluate analyse
analyze calculate compute find draw show answer question questions briefly brief detail words word about into between within during using use used
help suitable example examples also such other another more most very only make made has have had
और या का की के को में से पर है हैं था थे थी एक दो तीन चार पाँच यह वह ये वे इस उस इन उन जो तथा एवं भी ही तो कि किसी कोई कुछ प्रत्येक अपने
लिए द्वारा साथ क्या क्यों कैसे कब कहाँ कौन लिखिए बताइए समझाइए कीजिए दीजिए वर्णन करें लिखें बताएं उत्तर प्रश्न निम्नलिखित उदाहरण सहित""".split())
NEGATIVE = {"not", "cannot", "can't", "no", "never", "except", "without", "नहीं", "न", "बिना"}
NUMBER = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                     "seventeen eighteen nineteen twenty".split())}
NUMBER.update({w: 10 * i for i, w in enumerate("thirty forty fifty sixty seventy eighty ninety".split(), 3)})
ENOUGH = .30     # weighted share of common content words for "looks like this question"
LIKELY = .10     # enough for a leftover sentence, once several questions of this exam were found
SWITCH = 1.2     # cost of moving to another question, in units of a word that occurs in one question only


def stem(word):
    if len(word) > 4 and word.isascii():
        word = re.sub(r"(isation|ization|ational|ations|ation|ingly|ments|ment|ness|ings|ing|edly|ies|ied|ers|er|ed|es|ly|al|s)$", "", word) or word
        word = re.sub(r"([b-df-hj-np-tv-z])\1$", r"\1", word)
        return word[:-1] if len(word) > 4 and word[-1] in "aeiy" else word
    return word


def content(text):
    """Meaning-bearing word stems in reading order. Marks such as [5] and question numbers carry no meaning."""
    return [stem(w) for w in tokens(re.sub(r"\[[^\[\]]*\]", " ", text)) if w not in STOP and len(w) > 1]


def numbers(text):
    text = re.sub(r"\[[^\[\]]*\](?:\s*(?:Q\s*)?\d{1,3}\s*[.)])?|(?m:^[^\S\n]*(?:Q\s*)?\d{1,3}\s*[.):])", " ", text)
    return {str(NUMBER.get(w, w)) for w in re.findall(r"\d+(?:[.,/]\d+)*|[a-z]+", text.lower()) if w[0].isdigit() or w in NUMBER}


def different_numbers(asked, leaked):
    """A number the exam does not have, or a missing value above ten. "Give one example" often drops out of a rewrite."""
    if re.search(r"\b(hundred|thousand|lakh|crore)\b", asked + " " + leaked, re.I):
        return False              # "twelve hundred" and "1200": leave that comparison to the reader
    a, b = numbers(asked), numbers(leaked)
    return bool(b - a - {"1"}) or any(not x.isdecimal() or int(x) > 10 for x in a - b)


class Exam:
    def __init__(self, paper):
        n = len(paper["questions"])
        alts, extra = paper.get("alternatives") or [None] * n, paper.get("extra_readings") or [None] * n
        self.versions = [[q, *([a] if a else []), *(x or [])] for q, a, x in zip(paper["questions"], alts, extra)]
        self.bags = [[set(content(v)) for v in vs] for vs in self.versions]
        self.any = [set().union(*b) for b in self.bags]
        seen = Counter(w for bag in self.any for w in bag)
        self.weight = {w: math.log(1 + n / c) / math.log(1 + n) for w, c in seen.items()}      # 1 = in a single question

    def _score(self, q, words):
        """Dice overlap with the closest approved version, weighted by how specific each word is to one question."""
        words = set(words)
        total = sum(self.weight.get(w, .6) for w in words)
        best = 0.
        for bag in self.bags[q]:
            size = total + sum(self.weight[w] for w in bag)
            best = max(best, 2 * sum(self.weight[w] for w in words & bag) / size if size else 0.)
        return best

    def segments(self, text):
        """Split running text into stretches that each belong to one question (or to none). Works without punctuation,
        because OCR and copied text often lose it. -> [(question or None, first word, last word + 1)] over raw words."""
        raw = re.findall(r"\S+", text)
        marks = [(i, w) for i, r in enumerate(raw) for w in content(r)]
        if not marks:
            return raw, []
        n = len(self.any)
        cost, back = [0.] * (n + 1), []                       # state n = no question
        for _, w in marks:
            top = max(range(n + 1), key=cost.__getitem__)
            step, new = [], []
            for s in range(n + 1):
                gain = 0. if s == n else (self.weight[w] if w in self.any[s] else -.25)
                stay = cost[s] >= cost[top] - SWITCH
                step.append(s if stay else top)
                new.append((cost[s] if stay else cost[top] - SWITCH) + gain)
            back.append(step)
            cost = new
        s = max(range(n + 1), key=cost.__getitem__)
        path = []
        for step in reversed(back):
            path.append(s)
            s = step[s]
        path.reverse()
        out = []
        for (i, _), s in zip(marks, path):
            if out and out[-1][0] == s:
                out[-1][2] = i + 1
            else:
                out.append([s, i, i + 1])
        return raw, [(None if s == n else s, a, b) for s, a, b in out]

    def find(self, text):
        """-> (matched rows in the order the text presents them, questions seen in two separate places)"""
        raw, parts = self.segments(text)
        # Where a sentence or a mark such as [5] ends. "7." at the start of a line is a number, not an end.
        ends = [i + 1 for i, w in enumerate(raw) if w[:1] == "[" or (re.search(r"[.?!।\]]\W*$", w[-40:]) and not re.fullmatch(r"\W*(?:Q\W*)?\d{1,3}\W+", w, re.I))]
        # Show whole sentences around the words a stretch shares with its question, without reaching into the next one.
        core = []
        for q, a, b in parts:
            hit = [i for i in range(a, b) if q is not None and self.any[q].intersection(content(raw[i]))]
            core.append((hit[0], hit[-1] + 1) if hit else None)
        def around(k):
            first, last = core[k]
            before = max((c[1] for c in core[:k] if c), default=0)
            after = min((c[0] for c in core[k + 1:] if c), default=len(raw))
            start = max(max((e for e in ends if e <= first), default=0), before)
            stop = min(min((e for e in ends if e >= last), default=len(raw)), after)
            return start, stop + (stop < after and raw[stop][:1] == "[")       # keep the marks
        rows = []
        for k, (q, a, b) in enumerate(parts):
            if q is None:
                continue
            words = content(" ".join(raw[a:b]))
            score = self._score(q, words)
            if len(set(words) & self.any[q]) >= 2 and score >= ENOUGH:
                rows.append(self._row(q, score, raw, *around(k), a))
        best, repeated = {}, set()
        for r in rows:
            old = best.get(r["question"])
            if old:
                if min(old["score"], r["score"]) > .6 * max(old["score"], r["score"]):
                    repeated.add(r["question"])
                if old["score"] >= r["score"]:
                    continue
            best[r["question"]] = r
        rows = [r for r in rows if best[r["question"]] is r]
        if len(rows) >= 4:
            rows += self._leftovers(raw, ends, rows)
        rows.sort(key=lambda r: r["at"])
        return [{k: v for k, v in r.items() if k not in ("at", "span")} for r in rows], repeated

    def _row(self, q, score, raw, a, b, at):
        excerpt, asked, changed = " ".join(raw[a:b]), self.versions[q][0], []
        if different_numbers(asked, excerpt):
            changed.append("numbers")
        if bool(NEGATIVE & set(tokens(asked))) != bool(NEGATIVE & set(tokens(excerpt))):
            changed.append("negation")
        return dict(question=q, score=round(score, 2), text=excerpt[:600], changed=changed, at=at, span=(a, b))

    def _leftovers(self, raw, ends, rows):
        """Several questions already match, so a sentence nobody claimed is probably a heavier rewrite of a missing one.
        It needs a word found in no other question, and must fit that question better than its neighbours."""
        found, out = {r["question"] for r in rows}, {}
        for a, b in zip([0, *ends], [*ends, len(raw)]):
            words = set(content(" ".join(raw[a:b])))
            if len(words) < 2 or any(r["span"][0] < b and a < r["span"][1] and r["span"][0] <= a and b <= r["span"][1] and self._covers(r, words) for r in rows):
                continue
            ranked = sorted(((self._score(q, words), q) for q in range(len(self.any))), reverse=True)
            score, q = ranked[0]
            alone = [w for w in words & self.any[q] if self.weight[w] > .9]
            if q in found or score < LIKELY or not alone or (len(ranked) > 1 and score - ranked[1][0] < .05):
                continue
            if q not in out or score > out[q]["score"]:
                out[q] = dict(self._row(q, score, raw, a, b, a), guess=True)
        return list(out.values())

    def _covers(self, row, words):
        """The sentence shares words with the question whose stretch it lies in."""
        return bool(words & self.any[row["question"]])
