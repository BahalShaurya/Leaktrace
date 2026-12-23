"""Wording inspection, OCR-guided reference selection and conservative fusion."""
import hashlib
import hmac
import json

from common import order
from common.assessment import assess
from common.keys import derive_key
from common.rewrite import Exam
from common.wording import code, compile_plan, min_choices, score_text
from decode import locate, score
from decode.pipeline import Decoder, read_photo
from embed.layered import advanced_paper, check_layout, question_rows
from embed.typeset import rasterise, render


def case_key(case_id, meta, secret):
    if "salt" in meta:
        return derive_key(secret, bytes.fromhex(meta["salt"]))
    if len(case_id) == 32 and "verifier" in meta:
        # Read the earlier local grammar cases. New cases store no verifier.
        key = hashlib.scrypt(secret.encode(), salt=bytes.fromhex(case_id), n=2**14, r=8, p=1)
        check = hmac.digest(key, b"LeakTrace case check v2", "sha256").hex()
        return key if hmac.compare_digest(check, meta["verifier"]) else None
    return secret.encode()


CANDIDATES = 12      # layouts tried per photo when the visible order still fits several centres


def share(wording, shuffled, alpha):
    """The case's error budget is split equally over its layers; spacing is always one of them."""
    return alpha / (1 + bool(wording) + bool(shuffled))


def draft(source, automatic, n, alpha, selection=None, preview=False):
    """Recompute the same draft for review and generation, validating exact opt-ins."""
    _, layout = render(source)
    if automatic:
        paper, skipped = advanced_paper(source, layout)
    else:
        paper, skipped = source, {}
        compile_plan(paper, n, alpha)
    rows = question_rows(paper, layout)
    pairs = []
    for i, alt in enumerate(paper["alternatives"]):
        if alt is None:
            continue
        q = paper["questions"][i]
        extra = paper["extra_readings"][i] if automatic else None
        pairs.append(dict(question=i+1, original=q, alternative=alt, page=min(rows[i])[0]+1,
                          extra=extra, slots=2 if extra else 1,
                          assessments=[assess(q, text) for text in [alt, *(extra or [])]]))
    if preview:
        if not automatic:
            check_layout(paper, layout, compile_plan(paper, n, alpha))
        return dict(pages=len(layout["pages"]), choices=len(pairs), centres=n,
                    slots=sum(p["slots"] for p in pairs),
                    minimum=min_choices(n, alpha), pairs=pairs,
                    skipped=[dict(question=i+1, reason=s) for i, s in sorted(skipped.items())])
    if selection is not None:
        chosen = json.loads(selection)
        if not isinstance(chosen, list) or not all(isinstance(p, dict) for p in chosen):
            raise ValueError("Invalid selection.")
        ids = {p.get("question") for p in chosen if type(p.get("question")) is int}
        if chosen != [p for p in pairs if p["question"] in ids]:
            raise ValueError("The reviewed text changed. Review the paper again.")
        paper["alternatives"] = [a if i+1 in ids else None for i, a in enumerate(paper["alternatives"])]
        if automatic:
            paper["extra_readings"] = [v if i+1 in ids else None for i, v in enumerate(paper["extra_readings"])]
    compile_plan(paper, n, alpha)
    return paper


def wording_evidence(plan, texts, key, ids, alpha):
    observed, conflicts = plan.observe_many(texts)
    verdict = score_text(plan, observed, key, ids, alpha)
    verdict.update(contradictions=conflicts, minimum=min_choices(len(ids), alpha))
    # One duplicated question with both readings warrants review, even
    # if the remaining choices agree perfectly with one centre.
    if conflicts:
        verdict.update(accept=False, ambiguous=True, reason="Both versions of a wording choice appear. Check for a duplicated or substituted question.")
        verdict.pop("best_centre", None)
        verdict["ranking"] = []
    if len(texts) > 1 and not verdict.get("ambiguous"):
        # A smaller fragment may independently point to another copy even
        # when the pooled votes are dominated by a longer fragment.
        winners = {verdict["best_centre"]} if verdict["accept"] else set()
        for text in set(texts):
            part = score_text(plan, plan.observe(text), key, ids, alpha)
            if part["accept"]:
                winners.add(part["best_centre"])
            if len(winners) > 1 or part.get("mixture"):
                verdict.update(accept=False, ambiguous=True, ranking=[],
                               reason="Fragments suggest different copies.")
                verdict.pop("best_centre", None)
                break
    return observed, verdict


def decide(spacing, wording, ids, alpha, sequence=None):
    """Any layer may identify a copy. Charge every layer the case has and veto conflicts."""
    evidence, n = {}, 1 + (wording is not None) + (sequence is not None)
    layers = {"spacing": spacing, "wording": wording, "order": sequence}
    for name, item in layers.items():
        if item is not None:
            evidence[name] = {k: item[k] for k in (
                "accept", "p_best", "observed", "available", "matches", "contradictions",
                "minimum", "reason", "mixture", "review", "n_gaps", "n_lines") if k in item}
            evidence[name]["threshold"] = alpha / n
            if item.get("conflict"):
                evidence[name]["reason"] = "The photographs point to different copies."
    positive = {name: c for name, c in layers.items() if c and c["accept"]}
    conflict = ((wording and wording.get("ambiguous")) or (spacing and spacing.get("conflict"))
                or len({r["best_centre"] for r in positive.values()}) > 1)
    if conflict or not positive:
        reason = ("Conflicting readings. Check the material separately." if conflict else
                  " ".join(c.get("reason") or "" for c in (wording, sequence) if c).strip() if spacing is None else
                  "Neither spacing nor wording was conclusive." if sequence is None else
                  "No layer was conclusive." + (f" {sequence['reason']}" if sequence.get("reason") else ""))
        return dict(accept=False, reason=reason, ranking=[], n_centres=len(ids), evidence=evidence,
                    ambiguous=bool(conflict))
    channel = "both" if set(positive) == {"spacing", "wording"} else "+".join(positive)
    result = {k: v for k, v in next(iter(positive.values())).items() if k != "fits"}
    p = min(1., n * min(r["p_best"] for r in positive.values()))
    result.update(channel=channel, n_centres=len(ids), p_best=p, chance_match=score.odds_text(p),
                  evidence=evidence)
    result.setdefault("candidate_centres", [result["best_centre"]])
    return result


def ordered(paper, meta, key, alpha, imgs, texts, layout):
    """Cases whose copies differ in question order: read the order first, then measure spacing on the layouts that fit it.

    Leaving out layouts cannot create a false match: every centre still pays for the whole list (p times N)."""
    ids, sections, n = meta["centres"], meta["order"], len(paper["questions"])
    part = share(meta.get("wording"), True, alpha)
    plan = compile_plan(paper, len(ids), meta["wording_alpha"]) if meta.get("wording") else None
    readings = [read_photo(img, layout, ocr_scales=(1.5, 3., 4.5), deskew=True) for img in imgs]
    every = texts + [" ".join(w["text"] for w in ocr) for _, ocr, _, _ in readings]
    exam = Exam(paper)
    read = [(rows, repeated) for rows, repeated in map(exam.find, every)]
    # One wrong guess spoils an order, so guessed questions count only when the clear ones are too few. That choice
    # looks at how many questions were read, never at a centre, so the false-match bound stays valid.
    for guesses in (False, True):
        sequences = [[r["question"] for r in rows if r["question"] not in repeated and (guesses or not r.get("guess"))] for rows, repeated in read]
        sequence = order.evidence(sequences, key, ids, sections, n, part)
        if sequence["p_best"] < part:
            break
    doubtful = sorted({r["question"] for rows, _ in read for r in rows if r.get("guess")})
    if sequence["accept"] and not guesses and doubtful:
        full = [[r["question"] for r in rows if r["question"] not in repeated] for rows, repeated in read]
        if not order.evidence(full, key, ids, sections, n, part)["accept"]:
            sequence["review"] = [q + 1 for q in doubtful]      # named without them, but they do not fit: a wrong guess or a swap
    observed, wording = wording_evidence(plan, every, key, ids, part) if plan else (None, None)
    if not readings:
        return decide(None, wording, ids, alpha, sequence), [], None
    # Which copies' layouts to try. A photo shows neighbours, and few centres print the same two questions one after the
    # other. This only ranks: a question misread at the edge of a photo must not rule out the right copy.
    pairs = [(x["question"], y["question"]) for rows, _ in read[len(texts):] for x, y in zip(rows, rows[1:])]
    def rank(centre):
        place = {q: i for i, q in enumerate(order.permutation(key, centre, sections, n))}
        steps = [place[b] - place[a] for a, b in pairs]
        return sum(s == 1 for s in steps) - sum(s < 0 for s in steps)
    points = {c: rank(c) for c in ids}
    if plan:      # the likeliest wording breaks ties
        agree = {c: sum(a == b for a, b in zip(code(key, c, plan.indices), observed) if b is not None) for c in ids}
    likely = sorted(ids, key=lambda c: (points[c], c in sequence["fits"], agree[c] if plan else 0), reverse=True)
    tied = sum(points[c] == points[likely[0]] for c in ids)
    tried, limit = [], CANDIDATES // min(len(imgs), 3)      # several photos rank better and take longer
    for centre in likely[:limit]:
        if any(t[2]["accept"] and points[t[1]] > points[centre] for t in tried):
            break      # found, and nobody left fits the visible neighbours as well
        copy = order.apply(plan.apply(paper, observed) if plan else paper, order.permutation(key, centre, sections, n))
        pdf, ref = render(copy)
        rematched = [(norm, ocr, locate.match_to_master(ocr, ref), dict(info, diag=dict(info["diag"]), timing=dict(info["timing"])))
                     for norm, ocr, _, info in readings]
        decoder = Decoder(ref, rasterise(pdf), key, [centre], meta["delta"], meta["eps"], alpha=part / len(ids))
        spacing, singles = decoder.decode_many(imgs, readings=rematched)
        for r in (spacing, *singles):
            if r.get("p_best") is not None:
                r.update(p_best=min(1., r["p_best"] * len(ids)), n_centres=len(ids), alpha=part)
                r["chance_match"] = score.odds_text(r["p_best"])
        tried.append((spacing.get("p_best") if spacing.get("p_best") is not None else 2., centre, spacing, singles, decoder))
    tried.sort(key=lambda t: t[0])
    _, _, spacing, singles, decoder = tried[0]
    named = sorted(t[1] for t in tried if t[2]["accept"])
    if len(named) > 1:
        spacing = dict(spacing, accept=False, conflict=named)
    elif not named and tied > limit:
        spacing = dict(spacing, reason="Too few questions are visible to tell which copy's page layout this is. Add photos that show more of the same copy.")
    return decide(spacing, wording, ids, alpha, sequence), singles, decoder


def compare(paper, texts):
    """Which questions of this exam the texts contain, rewritten or not. Content only: it says nothing about a centre."""
    exam, best = Exam(paper), {}
    for text in texts:
        for r in exam.find(text)[0]:
            if r["question"] not in best or r["score"] > best[r["question"]]["score"]:
                best[r["question"]] = r
    return dict(total=len(paper["questions"]), rows=[
        dict(question=q + 1, score=r["score"], changed=r["changed"], leaked=r["text"], original=paper["questions"][q])
        for q, r in sorted(best.items())])


def investigate(paper, meta, key, alpha, imgs, texts, layout=None):
    """Select a common layout from OCR alone, before comparing any centre signs."""
    if meta.get("order"):
        return ordered(paper, meta, key, alpha, imgs, texts, layout)
    ids = meta["centres"]
    # An operator may tighten the threshold after the case was prepared.
    # Load the saved code even then, and apply today's threshold at scoring.
    plan = compile_plan(paper, len(ids), meta.get("wording_alpha", .0005))
    readings = [read_photo(img, layout, ocr_scales=(1.5, 3., 4.5), deskew=True) for img in imgs]
    fragments = [" ".join(w["text"] for w in ocr) for _, ocr, _, _ in readings]
    observed, wording = wording_evidence(plan, texts + fragments, key, ids, alpha / 2)
    if not readings:
        return decide(None, wording, ids, alpha), [], None
    pdf, ref = render(plan.apply(paper, observed))
    rematched = [(norm, ocr, locate.match_to_master(ocr, ref), info)
                 for norm, ocr, _, info in readings]
    decoder = Decoder(ref, rasterise(pdf), key, ids, meta["delta"], meta["eps"], alpha=alpha / 2)
    spacing, singles = decoder.decode_many(imgs, readings=rematched)
    result = decide(spacing, wording, ids, alpha)
    return result, singles, decoder
