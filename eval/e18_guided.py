"""E18 prototype: paper-guided reading of handwritten copies (offline experiment, not app code).

TrOCR free reading invents plausible English on real handwriting (E16). Here each detected
line is instead scored against spans of the known question versions: TrOCR gives
log P(span | line image) for every version of the best-matching spans, and the line is
replaced by the most likely span only when it is close to the free reading's own score.
The result goes through the unchanged classroom tracer.

Positives: E16 Part B collage pages (real GNHK word crops). Negatives: real GNHK test
pages that are not the quiz, which must never trace to a centre.

    python eval/e18_guided.py <gnhk folder> <merges.txt> [font]
"""
import difflib
import glob
import json
import random
import re
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.classroom import CENTRES, exercise, questions, trace  # noqa: E402
from decode import handwriting as hw  # noqa: E402
from eval.e16_real_handwriting import compose, word_bank  # noqa: E402

PRE = re.compile(r" ?[A-Za-z]+| ?[0-9]+| ?[^\sA-Za-z0-9]+|\s+")


class BPE:
    """Byte-level GPT-2 BPE, enough for English question text."""

    def __init__(self, merges, vocab):
        lines = Path(merges).read_text("utf8").splitlines()[1:]
        self.rank = {tuple(m.split()): i for i, m in enumerate(lines) if m}
        self.ids = {t: i for i, t in vocab.items()}
        self.byte = {b: c for c, b in hw.byte_decoder().items()}

    def word(self, w):
        parts = [self.byte[b] for b in w.encode("utf8")]
        while len(parts) > 1:
            pairs = [(self.rank.get(p, 1 << 30), i) for i, p in enumerate(zip(parts, parts[1:]))]
            r, i = min(pairs)
            if r == 1 << 30:
                break
            parts[i:i + 2] = [parts[i] + parts[i + 1]]
        return [self.ids[p] for p in parts]

    def __call__(self, text):
        return [t for w in PRE.findall(text) for t in self.word(w)]


def hidden(model, crop):
    enc = model[0]
    pix = ((cv2.cvtColor(cv2.resize(crop, (384, 384), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB)
            .astype(np.float32) / 255 - .5) / .5).transpose(2, 0, 1)[None]
    return enc.run(None, {"pixel_values": pix})[0]


def logp(model, h, seqs):
    """Sum log P(<s> tokens </s> | image) per token sequence, teacher forced."""
    dec = model[1]
    out = []
    for i in range(0, len(seqs), 24):
        chunk = [[0, *s, 2] for s in seqs[i:i + 24]]
        width = max(map(len, chunk))
        inp = np.ones((len(chunk), width), np.int64)
        for j, s in enumerate(chunk):
            inp[j, :len(s)] = [2, *s[:-1]]
        logits = dec.run(["logits"], {"input_ids": inp, "encoder_hidden_states": np.repeat(h, len(chunk), 0)})[0]
        lp = logits - logits.max(-1, keepdims=True)
        lp -= np.log(np.exp(lp).sum(-1, keepdims=True))
        out += [float(sum(lp[j, k, t] for k, t in enumerate(s))) for j, s in enumerate(chunk)]
    return out


def versions():
    paper, _ = exercise()
    return [[q, a, *x] for q, a, x in zip(paper["questions"], paper["alternatives"], paper["extra_readings"])]


def spans(text):
    w = text.split()
    return {(i, j): " ".join(w[i:j]) for i in range(len(w)) for j in range(i + 2, len(w) + 1)}


def guided(image, model, bpe, shortlist=4):
    """Per line: free reading and its score, plus every scored candidate span.

    Candidates are the shortlisted (question, span) positions, widened by a word on
    either side and back to the start of the question, in every version."""
    crops = [c for c in (hw.row_crop(image, row) for row in hw.lines(image, hw.models()[0])) if c is not None]
    free = hw.read_lines(crops, model) if crops else []
    vs = versions()
    lines = []
    for crop, (text, _) in zip(crops, free):
        if not text:
            continue
        near = sorted(((difflib.SequenceMatcher(None, text.lower(), t.lower()).ratio(), q, i, j)
                       for q, v in enumerate(vs) for (i, j), t in spans(v[0]).items()), reverse=True)
        keys = set()
        for _, q, i, j in near[:shortlist]:
            n = len(vs[q][0].split())
            for a, b in ((i, j), (i - 1, j), (i, j + 1), (i - 1, j + 1), (0, j)):
                if 0 <= a and b <= n and b - a >= 2:
                    keys.add((q, a, b))
        cands = [(q, a, b, k, " ".join(vs[q][k].split()[a:b])) for q, a, b in sorted(keys) for k in range(len(vs[q]))]
        # Handwriting case carries no wording information (the tracer casefolds), but
        # TrOCR scores "Name" and "name" differently: score both, keep the better.
        forms = list(dict.fromkeys(f for c in cands for f in (c[-1], c[-1][:1].lower() + c[-1][1:])))
        lp = dict(zip(forms, logp(model, hidden(model, crop), [bpe(f) for f in forms])))
        best = [max(lp[c[-1]], lp[c[-1][:1].lower() + c[-1][1:]]) for c in cands]
        lines.append(dict(free=text, cands=[[*c, round(x, 3)] for c, x in zip(cands, best)]))
    return lines


def reading(lines, margin, slack=0, widen=False):
    """Per line, every span of the best question scoring within `slack` nats of the best
    span (summed scores favour shorter text, which drops a question's first word). Each
    span gives its most likely version only if that beats every other version of the
    same span by `margin` nats, so a close call reads as nothing rather than a guess."""
    out = []
    for line in lines:
        top = max(line["cands"], key=lambda c: c[-1])
        groups = {}
        for c in line["cands"]:
            if c[0] == top[0]:
                groups.setdefault(tuple(c[:3]), []).append(c)
        for group in groups.values():
            group.sort(key=lambda c: c[-1], reverse=True)
            best = group[0]
            rivals = [c[-1] for c in group if c[4] != best[4]]
            # widen: the best span grown by a word either side competes only between
            # versions of itself (same length), since a summed score prefers short text.
            near = widen and top[1] - 1 <= best[1] <= top[1] and top[2] <= best[2] <= top[2] + 1
            if (near or best[-1] >= top[-1] - slack) and (not rivals or best[-1] - rivals[0] >= margin):
                out.append(best[4])
    return " ".join(out)


def summary(rows):
    out = {}
    for margin, widen in ((1, False), (2, False), (4, False), (1, True), (2, True), (4, True)):
        res = [(r, trace(reading(r["lines"], margin, 0, widen))) for r in rows]
        out[f"margin {margin}" + (" widened" if widen else "")] = dict(
            quiz_correct=sum(t["centre"] == r["expected"] for r, t in res if r["kind"] == "quiz"),
            quiz_wrong=sum(bool(t["centre"]) and t["centre"] != r["expected"] for r, t in res if r["kind"] == "quiz"),
            gnhk_traced=sum(bool(t["centre"]) for r, t in res if r["kind"] == "gnhk"),
            quiz_observed=round(float(np.mean([t["observed"] for r, t in res if r["kind"] == "quiz"] or [0])), 1),
            gnhk_observed=round(float(np.mean([t["observed"] for r, t in res if r["kind"] == "gnhk"] or [0])), 1))
    return out


if __name__ == "__main__":
    # python eval/e18_guided.py <gnhk> <merges.txt> quiz|gnhk|summary [pages] [font]
    folder, merges, part = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    count = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    font = sys.argv[5] if len(sys.argv) > 5 else "C:/Windows/Fonts/Inkfree.ttf"
    dest = Path("outputs/e18")
    dest.mkdir(parents=True, exist_ok=True)
    if part == "summary":
        rows = [json.loads(line) for name in ("quiz", "gnhk") if (dest / f"{name}.jsonl").exists()
                for line in open(dest / f"{name}.jsonl", encoding="utf8")]
        result = summary(rows)
        print(json.dumps(result, indent=2))
        (dest / "summary.json").write_text(json.dumps(result, indent=2))
        sys.exit()
    model = hw.trocr()
    bpe = BPE(merges, model[3])
    if part == "quiz":  # one page per centre per seed, real GNHK word crops
        bank, cache = word_bank(folder), {}
        pages = ((centre, lambda c=centre, n=i: compose(questions(c), bank, font,
                                                        random.Random(f"{n // 10}-{c}"), cache)[0])
                 for i, centre in enumerate(CENTRES * 3) if i < count)
    else:  # real GNHK pages that are not the quiz: must never trace
        pages = ((None, lambda j=jpg: cv2.imread(j)) for jpg in sorted(glob.glob(str(folder / "test" / "*.jpg")))[:count])
    with open(dest / f"{part}.jsonl", "w", encoding="utf8") as out:
        for centre, load in pages:
            row = dict(kind=part, expected=centre, lines=guided(load(), model, bpe))
            print(json.dumps(row), file=out, flush=True)
            print(part, centre, trace(reading(row["lines"], 1)), flush=True)
