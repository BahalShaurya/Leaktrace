"""A public mock exercise behind the normal investigator sign-in."""
import hmac
import io
import secrets
import zipfile

import pymupdf
from fastapi import APIRouter, Depends, Form, HTTPException, Response

from api import auth
from common.classroom import CENTRES, questions, trace
from embed.typeset import to_image_pdf

router = APIRouter(prefix="/api/classroom", dependencies=[Depends(auth.need("investigator"))])
_DRAW_KEY = secrets.token_bytes(32)


def ticket(nonce, centre):
    return hmac.digest(_DRAW_KEY, (nonce + centre).encode(), "sha256").hex()


@router.post("/draw")
def draw():
    centre = secrets.choice(CENTRES)
    nonce = secrets.token_hex(16)
    return dict(questions=questions(centre), nonce=nonce, ticket=ticket(nonce, centre))


@router.post("/reveal")
def reveal(nonce: str = Form(..., max_length=32), proof: str = Form(..., max_length=64)):
    for centre in CENTRES:
        if hmac.compare_digest(ticket(nonce, centre).encode(), proof.encode()):
            return dict(centre=centre)
    raise HTTPException(400, "This draw expired. Start another round.")


@router.post("/trace")
def match(text: str = Form(..., max_length=16000)):
    return trace(text)


def sheet(centre):
    """One anonymous page. Only the wording distinguishes the ten copies."""
    with pymupdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        navy, blue = (.08, .16, .26), (.08, .31, .53)
        def write(x, y, text, size, font="helv", color=navy):
            page.insert_text((x, y), text, fontsize=size, fontname=font, color=color)
        write(46, 55, "LEAKTRACE     /     CLASSROOM EXERCISE", 10, "hebo", blue)
        write(46, 98, "Science and everyday life", 26, "hebo")
        write(46, 125, "Copy the ten questions exactly, including the instruction words.", 12)
        page.draw_line((46, 146), (548, 146), color=blue, width=1.5)
        for number, q in enumerate(questions(centre), 1):
            y = 186 + (number - 1) * 60
            write(46, y, f"{number:02}", 11, "hebo", blue)
            write(81, y, q, 12)
            page.draw_line((46, y + 23), (548, y + 23), color=(.82, .86, .91))
        write(46, 797, "MOCK PAPER     /     ENGLISH", 9, "hebo", blue)
        write(500, 797, "1  /  1", 9, "hebo", blue)
        return to_image_pdf(doc.tobytes(), dpi=200)


def pack():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for centre in CENTRES:
            archive.writestr(centre + ".pdf", sheet(centre))
    return output.getvalue()


@router.get("/pack")
def download():
    return Response(pack(), media_type="application/zip", headers={
        "Content-Disposition": 'attachment; filename="LeakTrace-10-papers.zip"'})
