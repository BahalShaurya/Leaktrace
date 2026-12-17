"""Wording inspection, OCR-guided reference selection and conservative fusion."""
import hashlib
import hmac
import json

from common.assessment import assess
from common.keys import derive_key
from common.wording import compile_plan, min_choices, score_text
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


def decide(spacing, wording, ids, alpha):
    """Either channel may identify a copy. Charge both tests and veto conflicts."""
    evidence = {}
    for name, item in (("spacing", spacing), ("wording", wording)):
        if item is not None:
            evidence[name] = {k: item[k] for k in (
                "accept", "p_best", "observed", "available", "matches", "contradictions",
                "minimum", "reason", "mixture", "review", "n_gaps", "n_lines") if k in item}
            evidence[name]["threshold"] = alpha / 2
            if item.get("conflict"):
                evidence[name]["reason"] = "The photographs point to different copies."
    positive = [c for c in (spacing, wording) if c and c["accept"]]
    conflict = (wording.get("ambiguous") or (spacing and spacing.get("conflict"))
                or len({r["best_centre"] for r in positive}) > 1)
    if conflict or not positive:
        reason = ("Conflicting readings. Check the material separately." if conflict else
                  wording.get("reason") if spacing is None else "Neither spacing nor wording was conclusive.")
        return dict(accept=False, reason=reason, ranking=[], n_centres=len(ids), evidence=evidence,
                    ambiguous=bool(conflict))
    channel = "both" if len(positive) == 2 else "spacing" if positive[0] is spacing else "wording"
    result = dict(positive[0])
    p = min(1., 2 * min(r["p_best"] for r in positive))
    result.update(channel=channel, n_centres=len(ids), p_best=p, chance_match=score.odds_text(p),
                  evidence=evidence)
    result.setdefault("candidate_centres", [result["best_centre"]])
    return result


def investigate(paper, meta, key, alpha, imgs, texts, layout=None):
    """Select a common layout from OCR alone, before comparing any centre signs."""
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
