"""Private typesetting check only. New image-only distribution copies have no selectable text."""
import json
from pathlib import Path

import pymupdf

from common.keys import SignBank, word_offsets
from common.wording import code, preflight, score_text
from embed.layered import automatic_paper, inspect_paper
from embed.typeset import render


def evaluate(name):
    source = json.loads(Path(f"data/mock_papers/{name}.json").read_text(encoding="utf8"))
    paper, pages, skipped = automatic_paper(source)
    ids = [f"C{i:02}" for i in range(1, 9)]
    plan, _ = inspect_paper(paper, len(ids))
    key = b"public grammar simulation"
    preflight(plan, key, ids)
    print(f"{name}: {len(plan.indices)} pairs, {len(skipped)} unchanged, {pages} pages")
    for cid in [*ids, None]:
        if cid:
            variant = plan.apply(paper, code(key, cid, plan.indices))
            _, layout = render(variant)
            offsets = word_offsets(layout, SignBank(key, layout, [cid]), 0, .3, .3)
            pdf, _ = render(variant, offsets)
        else:
            pdf, _ = render(paper)
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            transcript = " ".join(page.get_text() for page in doc)
        result = score_text(plan, plan.observe(transcript), key, ids)
        yield dict(language=name, expected=cid, lead=result.get("best_centre"),
                   available=len(plan.indices), observed=result["observed"],
                   reason=result.get("reason"))


if __name__ == "__main__":
    path = Path("outputs/e11/trials.jsonl")
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", encoding="utf8") as f:
        for name in ("english", "hindi"):
            for row in evaluate(name):
                print(row, flush=True)
                f.write(json.dumps(row) + "\n")
