"""Render both readings in advance to keep positions independent of earlier choices."""
from common.assessment import assess
from common.grammar import secondary, suggest
from common.wording import SECOND, compile_plan, multi_index, phrase_index
from embed.typeset import render


def question_rows(paper, layout):
    sizes = [1 + len(q.split()) for q in paper["questions"]]
    names = {i: len(label.split()) for i, label in paper.get("sections") or []}
    start = len(layout["words"]) - sum(sizes) - sum(names.values())
    rows = []
    for i, size in enumerate(sizes):
        start += names.get(i, 0)
        words = layout["words"][start:start + size]
        rows.append({(w["page"], w["line"]) for w in words})
        start += size
    return rows


def check_layout(paper, layout, plan):
    original = question_rows(paper, layout)
    for mask in ([1, 2, 3] if any(i >= SECOND for i in plan.indices) else [1]):
        bits = [int(bool(mask & (2 if i >= SECOND else 1))) for i in plan.indices]
        alternative = plan.apply(paper, bits)
        _, alt_layout = render(alternative)
        for i, (a, b) in enumerate(zip(original, question_rows(alternative, alt_layout)), 1):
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


def advanced_paper(source, layout):
    """Check all combinations and keep the primary when a second edit fails."""
    paper, _, skipped = automatic_paper(source, layout)
    alts = paper["alternatives"]
    extra = paper["extra_readings"] = [None] * len(alts)
    for i, q in enumerate(paper["questions"]):
        if not alts[i]:
            continue
        check = assess(q, alts[i])
        if check["reasons"]:
            skipped[i] = ", ".join(check["reasons"])
            alts[i] = None
            continue
        pair = secondary(q, alts[i], paper["lang"])
        if pair and all(not assess(q, v)["reasons"] for v in pair):
            extra[i] = pair
    original = question_rows(source, layout)
    for bit in (0, 1):
        if not any(extra):
            break
        changed = dict(paper, questions=[v[bit] if v else q for q, v in zip(source["questions"], extra)])
        _, new_layout = render(changed)
        for i, rows in enumerate(question_rows(changed, new_layout)):
            if len(rows) != len(original[i]):
                extra[i] = None
    _, _, weak = multi_index(paper)
    for i in weak:
        extra[i] = None
    if weak:
        _, _, remaining = multi_index(paper)
        for i in remaining:
            skipped[i] = "Insufficient independent phrase context"
            alts[i] = extra[i] = None
    return paper, skipped
