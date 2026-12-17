"""Compare the same simulated images with and without restoration."""
import json
from pathlib import Path

from common.keys import SignBank, word_offsets
from decode.pipeline import Decoder, read_photo
from degrade.simulate import Degrade, photograph
from embed.typeset import render, rasterise, to_image_pdf


def trials():
    paper = json.loads(Path("data/mock_papers/english.json").read_text())
    key, ids = b"public demo only", [f"C{i}" for i in range(8)]
    pdf, layout = render(paper)
    decoder = Decoder(layout, rasterise(pdf), key, ids, .3, .3)
    marked, _ = render(paper, word_offsets(layout, SignBank(key, layout, ids), 0, .3, .3))
    pages = [rasterise(to_image_pdf(doc), page=0)[0] for doc in (marked, pdf)]
    for i, length in enumerate([15, 15, 15, 15, 15, 11, 19, 7, 0, 0, 15, 0]):
        target = ids[0] if i < 10 else None
        params = Degrade(out_width=1600, seed=i, motion=length, blur=2.2 if i == 8 else .65,
                         persp=.15, noise=2, jpeg=82)
        img, _ = photograph(pages[int(target is None)], params, layout["page_size_pt"])
        row = dict(seed=i, motion=length, blur=params.blur, target=target)
        for enhanced in (False, True):
            reading = read_photo(img, layout, enhance=enhanced, deskew=True)
            r = decoder.decode(img, reading=reading)
            row["after" if enhanced else "before"] = dict(
                anchors=len(reading[2]), lead=r["best_centre"] if r["accept"] else None,
                recovery=r["recovery"], motion_px=r.get("motion_px"))
        yield row


if __name__ == "__main__":
    directory = Path("outputs/e12")
    directory.mkdir(exist_ok=True, parents=True)
    with (directory / "trials.jsonl").open("w") as stream:
        for row in trials():
            print(row, flush=True)
            print(json.dumps(row), file=stream, flush=True)
