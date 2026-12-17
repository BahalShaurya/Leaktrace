"""Small, seeded photo check of the complete layered decoder. No physical prints."""
import json
from pathlib import Path

from api.layers import investigate
from common.config import SEED, DEFAULT_ALPHA
from common.keys import SignBank, word_offsets
from common.wording import code, compile_plan, preflight
from degrade.simulate import Degrade, photograph
from embed.layered import check_layout
from embed.typeset import rasterise, render, to_image_pdf


def trials():
    paper = json.loads(Path("data/mock_papers/layered.json").read_text(encoding="utf8"))
    ids = [f"C{i:02}" for i in range(1, 9)]
    meta = dict(centres=ids, delta=.3, eps=.3, wording=40)
    key = b"public image simulation"
    plan = compile_plan(paper, len(ids))
    preflight(plan, key, ids)
    original, layout = render(paper)
    check_layout(paper, layout, plan)
    for i, centre in enumerate(ids[:2]):
        copy = plan.apply(paper, code(key, centre, plan.indices))
        unshifted, ref = render(copy)
        offsets = word_offsets(ref, SignBank(key, ref, [centre]), 0, .3, .3)
        marked, _ = render(copy, offsets)
        for name, pdf, target in [("layered", marked, centre), ("spacing_removed", unshifted, centre),
                                  ("unmarked", original, None)]:
            page = rasterise(to_image_pdf(pdf), page=1)[0]
            params = Degrade(out_width=1800, persp=.2, rot_deg=5*i, blur=.8,
                             noise=2, jpeg=85, seed=SEED+i)
            img, _ = photograph(page, params, layout["page_size_pt"])
            r, _, _ = investigate(paper, meta, key, DEFAULT_ALPHA, [img], [], layout)
            e = r["evidence"]
            yield dict(scenario=name, seed=params.seed, expected=target, lead=r.get("best_centre"),
                       spacing=e["spacing"]["accept"], wording=e["wording"]["accept"],
                       observed=e["wording"]["observed"], reason=r.get("reason"))


if __name__ == "__main__":
    dest = Path("outputs/e10")
    dest.mkdir(exist_ok=True, parents=True)
    with (dest / "trials.jsonl").open("w", encoding="utf8") as f:
        for row in trials():
            print(row, flush=True)
            f.write(json.dumps(row) + "\n")
