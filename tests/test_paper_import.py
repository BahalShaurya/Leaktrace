"""PDF, scanned PDF, Word and photo papers become the same reviewed draft."""
import difflib
import io
import json
import zipfile

import cv2
import numpy as np
import pymupdf
import pytest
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
MORE = ["Explain how a lever makes heavy work easier for a person.", "Compare two methods used to separate a mixture of salt and sand.",
        "Describe how sound travels through a solid object."]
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


def table_photo(page_two=False):
    """page_two: the next page of the same table, with no title or column names above its rows.
    A college-style paper ruled as a table (No. | Questions | M | BT | CO, Part A and Part B rows),
    photographed small, tilted and compressed. Before table reading, Tesseract lost the left of each row."""
    rows = [("", "Questions", "M", "BT", "CO"), ("", "Part - A", "", "", ""), *[(str(i + 1), q[:-4], q[-2], "L2", "01")
            for i, q in enumerate(QUESTIONS[:3])], ("", "Part - B", "", "", ""), *[(str(i + 1), q[:-4], q[-2], "L3", "02")
            for i, q in enumerate(QUESTIONS[3:])]]
    if page_two:
        rows = [(str(i + 6), q, "5", "L2", "03") for i, q in enumerate(MORE)]
    xs, y = [40, 80, 470, 510, 545, 580], 140
    with pymupdf.open() as doc:
        page = doc.new_page(width=620, height=842)
        if not page_two:
            page.insert_text((40, 60), "DEPARTMENT OF SCIENCE", fontsize=14, fontname="tiro")
            page.insert_text((40, 90), f"Course Title: {TITLE}", fontsize=11, fontname="tiro")
            page.insert_text((40, 120), "Note: 1. Answer all questions.", fontsize=10, fontname="tiro")
        for cells in rows:
            height = 22 if len(cells[1]) < 70 else 36
            page.draw_line((xs[0], y), (xs[-1], y))
            for k, text in enumerate(cells):
                box = pymupdf.Rect(xs[k] + 3, y + 3, xs[k + 1] - 3, y + height)
                page.insert_textbox(box, text, fontsize=10, fontname="tiro", align=1 if text.startswith("Part") else 0)
                if not text.startswith("Part") or k == 0:
                    page.draw_line((xs[k], y), (xs[k], y + height))
            page.draw_line((xs[-1], y), (xs[-1], y + height))
            y += height
        page.draw_line((xs[0], y), (xs[-1], y))
        img = cv2.imdecode(np.frombuffer(page.get_pixmap(dpi=110).tobytes("png"), np.uint8), cv2.IMREAD_COLOR)
    img = cv2.warpAffine(img, cv2.getRotationMatrix2D((img.shape[1] / 2, img.shape[0] / 2), 1.2, 1), img.shape[1::-1],
                         borderValue=(255, 255, 255))
    return cv2.imencode(".jpg", cv2.GaussianBlur(img, (3, 3), 0), [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def test_question_tables_are_read_row_by_row():
    draft = extract("cie.jpg", table_photo(), "en", read)
    assert draft["ocr"] and draft["title"] == TITLE and draft["instructions"] == ["Answer all questions."], draft
    assert len(draft["questions"]) == 5, draft["questions"]
    assert all(close(a, b) for a, b in zip(draft["questions"], QUESTIONS)), draft["questions"]
    assert [q[-3:] for q in draft["questions"]] == [q[-3:] for q in QUESTIONS], draft["questions"]  # marks kept as [n]


def test_no_table_row_is_lost_silently(monkeypatch):
    """A missed rule joins "Part - B" to its first question, a row can read as nothing at first, and a question can be two words."""
    from common import paper_import
    page = np.full((900, 1200), 255, np.uint8)
    rules = np.zeros_like(page)
    walls = np.zeros_like(page)
    for y in range(100, 801, 100):
        rules[y:y + 3, 50:1150] = 255
    walls[100:800, 1000:1003] = 255
    page[140:150, 200:300] = page[240:250, 200:300] = page[340:350, 200:300] = page[440:450, 200:300] = page[540:550, 200:300] = page[640:650, 200:300] = 0
    cells = iter(["Questions", "Questions", "Part - A Explain how rain forms.", "", "Name three metals here.", "Define osmosis.", "Define osmosis.", "OR", "OR",
                  "Part - B Describe one simple machine.", ""])
    monkeypatch.setattr(paper_import, "row_text", lambda *_: next(cells))
    monkeypatch.setattr(paper_import, "tesseract", lambda image, lang, psm, *_: "" if psm == 4 else marks())
    column = iter(["2", "2", "3", "", "", "5"])
    marks = lambda: next(column)
    lines = paper_import.table_lines(page, rules, walls, "en", float("inf"))
    assert lines == ["Part A", "Q1. Explain how rain forms. [2]", "Q2. Name three metals here. [2]", "Q3. Define osmosis. [3]",
                     "Part B", "Q4. Describe one simple machine. [5]"], lines


def test_question_tables_continue_on_the_next_page():
    with pymupdf.open() as doc:
        for shot in (table_photo(), table_photo(page_two=True)):
            doc.new_page(width=620, height=842).insert_image(pymupdf.Rect(0, 0, 620, 842), stream=shot)
        draft = extract("cie.pdf", doc.tobytes(), "en", read)
    expected = QUESTIONS + [q + " [5]" for q in MORE]
    assert draft["title"] == TITLE and len(draft["questions"]) == len(expected), "\n".join(["", draft["title"], *draft["questions"]])
    assert all(close(a, b) for a, b in zip(draft["questions"], expected)), draft["questions"]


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
    monkeypatch.setattr(paper_import, "ocr", lambda image, lang, done, until: sizes.append(image.size) or (["Title", "1. One question here."], 0))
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


def test_slow_pages_share_one_time_limit(monkeypatch):
    import pytesseract
    from common import paper_import
    page = np.full((1600, 1200), 255, np.uint8)
    for y in range(100, 1500, 60):
        cv2.line(page, (50, y), (1150, y), 0, 3)
    limits, clock = [], [0.]
    def slow(*_, timeout, **__):
        limits.append(timeout); clock[0] += 25
        return "Explain three words here"
    monkeypatch.setattr(pytesseract, "image_to_string", slow)
    monkeypatch.setattr(paper_import.time, "monotonic", lambda: clock[0])
    with pytest.raises(ValueError, match="too long"):
        paper_import.ocr(page, "en")
    assert len(limits) == 5 and limits[-1] == paper_import.OCR_SECONDS - 100       # a table has more cells than that
    for shape in ((20000, 100), (100, 20000)):
        with pytest.raises(ValueError, match="narrow"):
            paper_import.ocr(np.full(shape, 255, np.uint8), "en")
