"""PDF, scanned PDF, Word and photo papers become the same reviewed draft."""
import difflib
import io
import json
import zipfile

import cv2
import numpy as np
import pymupdf
from fastapi.testclient import TestClient

from api import auth, main
from common.paper_import import extract

TITLE = "Mock Science Examination"
INSTRUCTIONS = ["Answer all questions.", "Marks are shown in brackets."]
QUESTIONS = [
    "Explain why the sky appears blue during the day but turns orange near sunset. [3]",
    "Name two planets that are closer to the Sun than the Earth. [2]",
    "A train travels 120 km in 2 hours. Find its average speed. [2]",
    "Describe one way in which plants lose water through their leaves. [3]",
    "List two sources of renewable energy and give one advantage of each. [4]",
]
# How each question is printed: a number, then lines wrapped at a fixed width.
PAGES = [
    [TITLE, "Time: 2 hours     Maximum marks: 14", "Instructions", "1. Answer all questions.",
     "2. Marks are shown in brackets.", "Q1. Explain why the sky appears blue during the day but turns",
     "orange near sunset. [3]", "Q2. Name two planets that are closer to the Sun than the Earth. [2]",
     "Q3. A train travels 120 km in 2 hours. Find its average speed. [2]", "Page 1 of 2"],
    ["Q4. Describe one way in which plants lose water through their leaves. [3]",
     "Q5. List two sources of renewable energy and give one advantage of", "each. [4]", "Page 2 of 2"],
]


def text_pdf():
    with pymupdf.open() as doc:
        for lines in PAGES:
            page = doc.new_page(width=595, height=842)
            for i, line in enumerate(lines):
                page.insert_text((50, 70 + i * 28), line, fontsize=12, fontname="helv")
        return doc.tobytes()


def page_images(dpi=200):
    with pymupdf.open(stream=text_pdf(), filetype="pdf") as doc:
        return [page.get_pixmap(dpi=dpi).tobytes("png") for page in doc]


def scanned_pdf():
    with pymupdf.open() as doc:
        for png in page_images():
            doc.new_page(width=595, height=842).insert_image(pymupdf.Rect(0, 0, 595, 842), stream=png)
        return doc.tobytes()


def photo():
    img = cv2.imdecode(np.frombuffer(page_images()[0], np.uint8), cv2.IMREAD_COLOR)
    m = cv2.getRotationMatrix2D((img.shape[1] / 2, img.shape[0] / 2), 0.8, 1)
    img = cv2.warpAffine(img, m, img.shape[1::-1], borderValue=(255, 255, 255))
    return cv2.imencode(".jpg", cv2.GaussianBlur(img, (3, 3), 0), [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def docx(prolog=""):
    def para(text, num=None, level=0):
        numbering = f'<w:pPr><w:numPr><w:ilvl w:val="{level}"/><w:numId w:val="{num}"/></w:numPr></w:pPr>' if num else ""
        return f"<w:p>{numbering}<w:r><w:t>{text}</w:t></w:r></w:p>"
    body = "".join([para(TITLE), para("Instructions"), *(para(t, 1) for t in INSTRUCTIONS),
                    para(QUESTIONS[0], 2), para(QUESTIONS[1].replace(" [2]", ""), 2), para("[2]", 2, level=1),
                    *(para(q, 2) for q in QUESTIONS[2:])])
    xml = (f'{prolog}<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           f"<w:body>{body}</w:body></w:document>")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return out.getvalue()


def read(raw):
    return main.read_photo(raw)


def close(a, b):
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() > .9


def test_text_pdf_and_word_are_exact():
    for name, raw in (("paper.pdf", text_pdf()), ("paper.docx", docx())):
        draft = extract(name, raw, "en", read)
        assert not draft["ocr"] and draft["numbered"], name
        assert draft["title"] == TITLE and draft["questions"] == QUESTIONS, (name, draft)
        assert draft["instructions"][-2:] == INSTRUCTIONS, (name, draft)


def test_scans_and_photos_go_through_ocr():
    draft = extract("scan.pdf", scanned_pdf(), "en", read)
    assert draft["ocr"] and len(draft["questions"]) == 5, draft
    assert all(close(a, b) for a, b in zip(draft["questions"], QUESTIONS)), draft["questions"]
    shot = extract("page.JPG", photo(), "en", read)
    assert shot["ocr"] and len(shot["questions"]) == 3, shot
    assert close(shot["title"], TITLE) and all(close(a, b) for a, b in zip(shot["questions"], QUESTIONS)), shot


def test_endpoint_checks_role_and_input(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", str(tmp_path))
    c = TestClient(main.app)
    files = {"paper": ("paper.pdf", text_pdf())}
    assert c.post("/api/paper/extract", files=files).status_code == 401
    auth.add_user("importer", "test-only-user", ["preparer"])
    assert c.post("/api/login", data=dict(user="importer", password="test-only-user")).is_success
    draft = c.post("/api/paper/extract", files=files, data={"lang": "en"}).json()
    assert draft["questions"] == QUESTIONS
    for name, raw in (("evil.docx", docx('<!DOCTYPE x [<!ENTITY a "aaaa">]>')), ("fake.pdf", b"not a pdf"),
                      ("notes.odt", b"x"), ("blank.png", cv2.imencode(".png", np.full((300, 300), 255, np.uint8))[1].tobytes())):
        assert c.post("/api/paper/extract", files={"paper": (name, raw)}).status_code == 400, name
    # The reviewed draft goes through the normal JSON path.
    paper = json.dumps(dict(lang="en", subtitle="", title=draft["title"], instructions=draft["instructions"], questions=draft["questions"]))
    r = c.post("/api/inspect", data={"automatic": "true"}, files={"paper": ("paper.json", paper), "centres": ("c.csv", b"East\nWest\nNorth")})
    assert r.is_success, r.text
    assert "renewable energy" not in (tmp_path / "audit.jsonl").read_text()


def test_crafted_files_cannot_exhaust_the_server(monkeypatch):
    import pytest
    from common import paper_import
    # A DTD hidden by another encoding is still refused.
    xml = ('<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x [<!ENTITY a "aaaa">]>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>').encode("utf-16")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("word/document.xml", xml)
    with pytest.raises(ValueError):
        extract("evil.docx", out.getvalue(), "en", read)
    # A large scanned page renders within the pixel budget; a giant one is refused.
    sizes = []
    monkeypatch.setattr(paper_import, "ocr", lambda image, lang: sizes.append(image.size) or ["Title", "1. One question here."])
    def blank_pdf(points):
        with pymupdf.open() as doc:
            doc.new_page(width=points, height=points)
            return doc.tobytes()
    assert extract("big.pdf", blank_pdf(2160), "en", read)["questions"] == ["One question here."]  # 30 x 30 inches
    assert sizes and sizes[0] <= paper_import.MAX_PAGE_PIXELS * 1.01
    with pytest.raises(ValueError):
        extract("huge.pdf", blank_pdf(14400), "en", read)  # 200 x 200 inches, the PDF maximum
    with pytest.raises(ValueError):
        paper_import.split(["line"] * (paper_import.MAX_LINES + 2))
