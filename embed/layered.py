"""Render both readings in advance to keep positions independent of earlier choices."""
from common.grammar import suggest
from common.wording import compile_plan, phrase_index
from embed.typeset import render


def question_rows(paper, layout):
    sizes = [1 + len(q.split()) for q in paper["questions"]]
    start = len(layout["words"]) - sum(sizes)
    rows = []
    for size in sizes:
        words = layout["words"][start:start + size]
        rows.append({(w["page"], w["line"]) for w in words})
        start += size
    return rows


def check_layout(paper, layout, plan):
    alternative = plan.apply(paper, [1] * len(plan.indices))
    _, alt_layout = render(alternative)
    for i, (a, b) in enumerate(zip(question_rows(paper, layout),
                                   question_rows(alternative, alt_layout)), 1):
        if a != b:
            raise ValueError(f"Question {i} changes line or page count. Adjust its alternative or set it to null.")


def inspect_paper(paper, n_centres):
    plan = compile_plan(paper, n_centres)
    _, layout = render(paper)
    check_layout(paper, layout, plan)
    return plan, len(layout["pages"])


def automatic_paper(paper, layout=None):
    """Draft once for the whole paper, pruning unsuitable edits before issuance."""
    questions = paper["questions"]
    alts = []
    skipped = {}
    for i, question in enumerate(questions):
        alt, reason = suggest(question, paper["lang"])
        alts.append(alt)
        if reason:
            skipped[i] = reason
    draft = {**paper, "alternatives": alts, "grammar_version": 1}
    if layout is None:
        _, layout = render(paper)
    if any(alts):
        # Compare row counts first. One longer question can shift the page
        # numbers of every later item in the provisional all-variant render.
        original_rows = question_rows(paper, layout)
        changed = {**paper, "questions": [a or q for a, q in zip(alts, questions)]}
        _, changed_layout = render(changed)
        for i, rows in enumerate(question_rows(changed, changed_layout)):
            if alts[i] and len(rows) != len(original_rows[i]):
                skipped[i] = "Would change line count"
                alts[i] = None
    indices = [i for i, a in enumerate(alts) if a]
    _, weak = phrase_index(draft, indices)
    for i in weak:
        skipped[i] = "Insufficient distinctive context"
        alts[i] = None
    return draft, len(layout["pages"]), skipped
