"""E21: find rewritten questions by content, and same-topic questions that must not be found.

    python -m eval.e21_rewrite          The single-question constants were fixed before the first run. The leftover-sentence step was designed on
                                      the 40 rewrites, then checked once on the terse notes, written afterwards. One author wrote all of it.
"""
import json
import random
import re
from collections import Counter

from common.classroom import questions
from common.rewrite import Exam

MOCK = "data/mock_papers/"


def outcome(exam, text, want):
    rows, _ = exam.find(text)
    if not rows:
        return "missed" if want is not None else "ignored"
    return ("right" if len(rows) == 1 and rows[0]["question"] == want else
            "right + extra" if any(r["question"] == want for r in rows) else "wrong") if want is not None else "false"


def run():
    paper = json.load(open(MOCK + "english.json", encoding="utf8"))
    test = json.load(open(MOCK + "rewrites.json", encoding="utf8"))
    exam = Exam(paper)
    for name, pick in (("odd questions", 0), ("even questions", 1)):
        print(name, "| one rewrite at a time", dict(Counter(outcome(exam, test["rewrites"][i], i) for i in range(pick, 40, 2))),
              "| same-topic others", dict(Counter(outcome(exam, d, None) for d in test["decoys"][pick::2])))
    # Whole leaked texts: rewritten questions in random order, joined without line breaks or numbers.
    rng, tally = random.Random(21), Counter()
    for _ in range(50):
        order = rng.sample(range(40), 12)
        rows, repeated = exam.find(" ".join(test["rewrites"][i] for i in order))
        got = [r["question"] for r in rows]
        tally["found"] += len(set(got) & set(order)); tally["wrong"] += len(set(got) - set(order)); tally["repeated"] += len(repeated)
        kept = [q for q in got if q in order]
        tally["texts with every found question in the true order"] += kept == sorted(kept, key=order.index)
    print("50 joined texts of 12 rewrites:", dict(tally), "of 600")
    terse = {int(q) - 1: t for q, t in test["notes"].items()}
    print("terse notes:", dict(Counter(outcome(exam, t, i) for i, t in terse.items())))
    notes = open("docs/HANDWRITING_ROADMAP.md", encoding="utf8").read()
    quiz = re.findall(r"^\d+\. (.+)$", notes.split("<summary>Exact synthetic paraphrases")[1].split("</details>")[0], re.M)
    q = Exam(dict(questions=questions("Centre 01")))
    print("roadmap quiz rewrites:", dict(Counter(outcome(q, t, i) for i, t in enumerate(quiz))), "joined:", [r["question"] + 1 for r in q.find(" ".join(quiz))[0]])
    # The printed wording itself, and an unrelated paper of same-topic questions
    print("printed text, joined:", len(exam.find(" ".join(paper["questions"]))[0]), "of 40 | whole other paper:",
          [(r["question"] + 1, r["score"], r["text"][:50]) for r in exam.find("\n".join(test["decoys"]))[0]])
    return exam, test


if __name__ == "__main__":
    exam, test = run()
    for i, t in enumerate(test["rewrites"]):
        if outcome(exam, t, i) != "right":
            print(" ", i + 1, outcome(exam, t, i), [(r["question"] + 1, r["score"]) for r in exam.find(t)[0]], "|", t[:90])
