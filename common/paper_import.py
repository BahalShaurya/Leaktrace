"""Turn a PDF, Word (.docx) or photographed question paper into title, instructions and questions.

The result is a draft: the preparer checks and edits it before any copies are made.
Computer-made PDFs and Word files give exact text. Scans and photos go through
Tesseract OCR and may contain reading errors.
"""
import io
import re
import zipfile
from xml.etree import ElementTree

import cv2
import numpy as np

MAX_PAGES = 30          # pages read from one PDF
MAX_OCR_PAGES = 20      # scanned pages sent through OCR
MAX_DOCX_XML = 20 << 20  # bytes of word/document.xml after unzipping

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# "Q1.", "Q.1", "Question 1:", "प्रश्न 1" may skip the punctuation; a bare "1" needs "." or ")".
LABELLED = re.compile(r"^\s*(?:Q(?:uestion)?|Ques|प्रश्न)\s*[.:]?\s*([0-9०-९]{1,3})\s*[.):\-–]?\s*(.*)$", re.I)
BARE = re.compile(r"^\s*\(?([0-9०-९]{1,3})\s*[.)]\s+(.*)$")
PAGE_NUMBER = re.compile(r"^\s*(?:page\s*)?\d{1,3}\s*(?:/|of)\s*\d{1,3}\s*$|^\s*-?\s*\d{1,3}\s*-?\s*$", re.I)
HEADING = re.compile(r"^\s*(?:general\s+)?instructions?\s*:?\s*$|^\s*(?:सामान्य\s+)?निर्देश\s*:?\s*$", re.I)


def ocr(image, lang):
    import pytesseract
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    return pytesseract.image_to_string(gray, lang="hin+eng" if lang == "hi" else "eng").splitlines()


def pdf_lines(raw, lang):
    import pymupdf
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if doc.page_count > MAX_PAGES:
            raise ValueError(f"Use a PDF of at most {MAX_PAGES} pages.")
        lines = [line for page in doc for line in page.get_text("text").splitlines()]
        if sum(len(x.strip()) for x in lines) >= 40 * doc.page_count:
            return lines, False
        if doc.page_count > MAX_OCR_PAGES:
            raise ValueError(f"A scanned PDF can have at most {MAX_OCR_PAGES} pages.")
        lines = []
        for page in doc:  # scanned: no text layer
            pix = page.get_pixmap(dpi=300, colorspace=pymupdf.csGRAY)
            lines += ocr(np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width), lang)
        return lines, True


def docx_lines(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML:
                raise ValueError("This Word file is too large.")
            xml = archive.read(info)
    except (zipfile.BadZipFile, KeyError) as exc:
        raise ValueError("This is not a readable .docx Word file.") from exc
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise ValueError("This Word file contains unsupported markup.")
    lines, counters = [], {}
    for p in ElementTree.fromstring(xml).iter(W + "p"):
        text = "".join(n.text or "" if n.tag == W + "t" else " " for n in p.iter() if n.tag in (W + "t", W + "tab", W + "br"))
        if not text.strip():
            continue
        num = p.find(f"{W}pPr/{W}numPr")
        if num is not None:  # Word's automatic numbering is not part of the text
            level = num.find(W + "ilvl")
            key = (num.find(W + "numId").get(W + "val") if num.find(W + "numId") is not None else "",
                   level.get(W + "val") if level is not None else "0")
            if key[1] == "0":
                counters[key] = counters.get(key, 0) + 1
                text = f"{counters[key]}. {text}"
        lines.append(text)
    return lines


def image_lines(image, lang):
    return ocr(image, lang)


def start(line):
    m = LABELLED.match(line) or BARE.match(line)
    return (int(m.group(1).translate(DIGITS)), m.group(2).strip()) if m else None


def join(lines):
    """Rejoin lines a PDF or OCR wrapped, mending words hyphenated across lines."""
    out = ""
    for line in lines:
        line = line.strip()
        if out.endswith("-") and line[:1].islower():
            out = out[:-1] + line
        else:
            out = (out + " " + line).strip()
    return re.sub(r"\s+", " ", out)


def split(lines):
    lines = [x.strip() for x in lines if x.strip() and not PAGE_NUMBER.match(x)]
    if not lines:
        raise ValueError("No text was found in this file.")
    title, body = lines[0], lines[1:]
    marks = [(i, *s) for i, line in enumerate(body) if (s := start(line))]
    # Longest run numbered 1, 2, 3 ... is the question list; a later run wins ties,
    # so a numbered instruction list before the questions is not mistaken for them.
    best, run = [], []
    for mark in marks:
        if mark[1] == 1:
            run = [mark]
        elif run and mark[1] == run[-1][1] + 1:
            run.append(mark)
        else:
            continue
        if len(run) >= len(best):
            best = list(run)
    if not best:  # no numbering: one question per line, as plain text input would
        return dict(title=title, instructions=[], questions=body, numbered=False)
    questions = []
    for k, (i, _, first) in enumerate(best):
        end = best[k + 1][0] if k + 1 < len(best) else len(body)
        questions.append(join([first, *body[i + 1:end]]))
    head = [x for x in body[:best[0][0]] if not HEADING.match(x)]
    numbered = [(i, *s) for i, x in enumerate(head) if (s := start(x))]
    if numbered:  # numbered instructions
        cuts = [i for i, *_ in numbered]
        instructions = [join([x for x in head[:cuts[0]]])] if cuts[0] else []
        instructions += [join([numbered[k][2], *head[i + 1:(cuts[k + 1] if k + 1 < len(cuts) else len(head))]])
                         for k, i in enumerate(cuts)]
    else:  # a new instruction after each line that ends a sentence
        instructions, current = [], []
        for x in head:
            current.append(x)
            if re.search(r"[.?!:।]$", x):
                instructions.append(join(current))
                current = []
        if current:
            instructions.append(join(current))
    return dict(title=title, instructions=[x for x in instructions if x], questions=questions, numbered=True)


def extract(name, raw, lang, read_image):
    """read_image(raw) -> BGR array, with the caller's size checks. Returns the draft plus an ocr flag."""
    kind = (name or "").lower().rsplit(".", 1)[-1]
    if kind == "pdf":
        lines, used_ocr = pdf_lines(raw, lang)
    elif kind == "docx":
        lines, used_ocr = docx_lines(raw), False
    elif kind in ("png", "jpg", "jpeg"):
        lines, used_ocr = image_lines(read_image(raw), lang), True
    else:
        raise ValueError("Upload a .pdf, .docx, .png or .jpg paper, or use .txt or .json.")
    draft = split(lines)
    draft["ocr"] = used_ocr
    return draft


if __name__ == "__main__":
    paper = split(["Science Test", "Time: 2 hours", "Instructions", "1. Answer all questions.",
                   "2. Marks are shown in brackets.", "Q1. Explain why the sky is", "blue. [3]",
                   "Page 1 of 2", "Q2. Name two plan-", "ets near the Sun. [2]", "3) List one gas. [1]"])
    assert paper["title"] == "Science Test", paper
    assert paper["questions"] == ["Explain why the sky is blue. [3]", "Name two planets near the Sun. [2]",
                                  "List one gas. [1]"], paper["questions"]
    assert paper["instructions"] == ["Time: 2 hours", "Answer all questions.", "Marks are shown in brackets."], paper
    print("paper_import self-check passed")
