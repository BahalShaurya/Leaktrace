"""Check a proposed lead against an existing private copy without storing a key check."""
import json
import zipfile

import pymupdf

from common import order
from common.keys import SignBank, word_offsets
from common.wording import code, compile_plan
from embed.typeset import render, to_image_pdf


def image_signature(page):
    """Use the decoded image fingerprint so PDF timestamps and object IDs don't matter."""
    images = page.get_image_info(hashes=True)
    if len(images) != 1:
        raise ValueError("Expected one image per page")
    image = images[0]
    return image["width"], image["height"], image["digest"]


def matches(directory, meta, key, centre):
    """Rebuild the most populated page using the submitted key and saved readings."""
    try:
        with open(f"{directory}/paper.json", encoding="utf8") as f:
            paper = json.load(f)
        if meta.get("wording"):
            plan = compile_plan(paper, len(meta["centres"]), meta["wording_alpha"])
            paper = plan.apply(paper, code(key, centre, plan.indices))
        if meta.get("order"):
            paper = order.apply(paper, order.permutation(key, centre, meta["order"], len(paper["questions"])))
        _, layout = render(paper)
        bank = SignBank(key, layout, [centre])
        offsets = word_offsets(layout, bank, 0, meta["delta"], meta["eps"])
        pdf, _ = render(paper, offsets)
        index = max(range(len(layout["pages"])), key=lambda i: sum(
            len(line["words"]) for line in layout["pages"][i]["lines"]))
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            doc.select([index])
            expected = to_image_pdf(doc.tobytes())
        with zipfile.ZipFile(f"{directory}/copies.zip") as archive:
            issued = archive.read(f"copies/{centre}.pdf")
        with (pymupdf.open(stream=expected, filetype="pdf") as a,
              pymupdf.open(stream=issued, filetype="pdf") as b):
            return image_signature(a[0]) == image_signature(b[index])
    except (OSError, RuntimeError, ValueError, KeyError, IndexError, zipfile.BadZipFile):
        return False
