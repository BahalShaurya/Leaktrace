"""Turn a PDF, Word (.docx) or photographed question paper into title, instructions and questions.

The result is a draft: the preparer checks and edits it before any copies are made.
Computer-made PDFs and Word files give exact text. Scans and photos go through
Tesseract OCR and may contain reading errors.
"""
import difflib
import io
import math
import re
import time
import zipfile
from xml.etree import ElementTree

import cv2
import numpy as np

from common.order import HEADING as SECTION

MAX_PAGES = 30          # pages read from one PDF
MAX_OCR_PAGES = 20      # scanned pages sent through OCR
MAX_DOCX_XML = 20 << 20  # bytes of word/document.xml after unzipping
MAX_PAGE_PIXELS = 12_000_000  # one rendered scan page; A4 at 300 dpi is 8.7 million
MAX_LINES = 5000        # text lines in one paper
OCR_SECONDS, OCR_TOTAL = 120, 600  # Tesseract time limits: one page with all its table cells, and a whole PDF
MAX_ASPECT = 15         # longest side / shortest side of a page; a long thin strip would blow up when rescaled

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# "Q1.", "Q.1", "Question 1:", "प्रश्न 1" may skip the punctuation; a bare "1" needs "." or ")".
LABELLED = re.compile(r"^\s*(?:Q(?:uestion)?|Ques|प्रश्न)\s*[.:]?\s*([0-9०-९]{1,3})\s*[.):\-–]?\s*(.*)$", re.I)
BARE = re.compile(r"^\s*\(?([0-9०-९]{1,3})\s*[.)]\s+(.*)$")
PAGE_NUMBER = re.compile(r"^\s*(?:page\s*)?\d{1,3}\s*(?:/|of)\s*\d{1,3}\s*$|^\s*-?\s*\d{1,3}\s*-?\s*$", re.I)
HEADING = re.compile(r"^\s*(?:(?:general\s+)?instructions?|notes?)\s*:?\s*$|^\s*(?:सामान्य\s+)?निर्देश\s*:?\s*$", re.I)


def tesseract(image, lang, psm, until, extra=""):
    """until: time.monotonic() at which this page has to be finished."""
    import pytesseract
    slow = "Reading this page took too long. Use a smaller, clearer scan."
    left = until - time.monotonic()
    if left <= 0:  # pytesseract would take 0 as "no limit"
        raise ValueError(slow)
    image = cv2.copyMakeBorder(image, 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255)  # Tesseract reads cut-out cells better with a margin
    try:
        return pytesseract.image_to_string(image, lang="hin+eng" if lang == "hi" else "eng",
                                           config=f"--psm {psm} {extra}", timeout=left)
    except RuntimeError as exc:  # pytesseract reports its timeout this way
        raise ValueError(slow) from exc


def centres(mask):
    """Indices of a boolean profile -> centre of each run of neighbouring indices."""
    idx = np.flatnonzero(mask)
    return [int(g.mean()) for g in np.split(idx, np.flatnonzero(np.diff(idx) > 3) + 1)] if idx.size else []


def prepare(gray):
    """Phone photos and scans -> upright ink mask (white on black) plus its horizontal and vertical rules."""
    h, w = gray.shape
    if max(h, w) > MAX_ASPECT * min(h, w):
        raise ValueError("This page is too long and narrow to read. Upload one page per photo.")
    if w < 2000:  # small photos: Tesseract wants text about 30 px tall
        f = min(2200 / w, (MAX_PAGE_PIXELS / (h * w)) ** .5)
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
        h, w = gray.shape
    flat = cv2.divide(gray, cv2.medianBlur(gray, max(31, (min(h, w) // 40) | 1)), scale=255)  # even out shadows
    ink = 255 - cv2.adaptiveThreshold(flat, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 15)
    small = cv2.resize(ink, (800, max(1, round(800 * h / w))), interpolation=cv2.INTER_AREA)
    turn = lambda img, a, interp, fill=0: cv2.warpAffine(img, cv2.getRotationMatrix2D((img.shape[1] / 2, img.shape[0] / 2), a, 1),
                                                         img.shape[1::-1], flags=interp, borderValue=fill)
    angle = max(np.arange(-4, 4.01, .25), key=lambda a: turn(small, a, cv2.INTER_NEAREST).sum(1).var())  # text rows sharpest
    ink, flat = turn(ink, angle, cv2.INTER_NEAREST), turn(flat, angle, cv2.INTER_CUBIC, 255)
    hor = cv2.morphologyEx(cv2.dilate(ink, np.ones((5, 1), np.uint8)), cv2.MORPH_OPEN,
                           cv2.getStructuringElement(cv2.MORPH_RECT, (w // 25, 1)))
    ver = cv2.morphologyEx(cv2.dilate(ink, np.ones((1, 5), np.uint8)), cv2.MORPH_OPEN,
                           cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(40, h // 50))))
    return flat, ink, hor, ver


def heading(text):
    """'title' for a column-title row ("Sl No | Questions"), 'section' for a "Part A" row, else None.

    OCR often misreads these short cells ("Quest", "Pant - A"), so near spellings count."""
    if re.match(r"\W*(part|section)\W*([a-e]|[ivx]{1,4}|\d)\b", text, re.I):
        return "section"
    words = re.findall(r"[^\W\d_]{3,}", text.lower())
    near = [difflib.get_close_matches(x, ("question", "questions", "part", "section"), 1, .7) for x in words]
    if not near or not all(near):
        return None
    return "title" if near[0][0].startswith("question") else "section"


def table_lines(clean, hor, ver, lang, until, done=0):
    """A paper printed as a table (No. | Question | Marks ...): one question per row between ruled lines.

    done is the number of table questions on earlier pages: numbering continues, and the rows need no new heading.
    Returns header lines plus "Qn. text [marks]" lines for split(), or None if the page has no such table."""
    h, w = clean.shape
    n, _, stats, cents = cv2.connectedComponentsWithStats((hor > 0).astype(np.uint8))
    ys = sorted(int(cents[i][1]) for i in range(1, n) if stats[i, cv2.CC_STAT_WIDTH] > .3 * w)
    ys = [y for k, y in enumerate(ys) if not k or y - ys[k - 1] > 15]
    if len(ys) < 4:
        return None
    vertical = cv2.dilate(ver, np.ones((1, 7), np.uint8)) > 0
    header, questions, rows = tesseract(clean[:ys[0]], lang, 4, until).splitlines(), [], []
    for y0, y1 in zip(ys, ys[1:]):
        if y1 - y0 < 25:
            continue
        xs = [0, *centres(vertical[y0:y1].mean(0) > .5), w]
        cells = [(a, b) for a, b in zip(xs, xs[1:]) if b - a > 20]
        a, b = max(cells, key=lambda c: c[1] - c[0])
        cell = clean[y0 + 4:y1 - 4, a + 6:b - 6]
        text = row_text(cell, lang, until)
        if count_words(text) < 3 and (cell < 128).any():      # nearly nothing read from a row with ink: try another size
            again = row_text(cv2.resize(cell, None, fx=.7, fy=.7, interpolation=cv2.INTER_AREA), lang, until)
            text = again if count_words(again) >= 3 else text
        rows.append((y0, y1, cells, b, text))
    # The questions follow the column-title row or, on the first page, a "Part A" row.
    begin = next((i for i, r in enumerate(rows) if heading(r[4]) == "title" or (not done and heading(r[4]))), None)
    if begin is None and not done:
        return None
    count = sections = 0
    for i, (y0, y1, cells, b, text) in enumerate(rows):
        if begin is not None and i < begin:  # rows of a header table (date, course title ...) keep all their cells
            header.append(row_text(clean[y0 + 4:y1 - 4, 6:w - 6], lang, until))
            continue
        if heading(text):
            if heading(text) == "section":      # keep it for split(), repairing a misread "Pant - A"
                letter = re.search(r"\b([A-E]|[IVX]{1,4}|\d)\W*$", text)
                sections += 1
                joined = re.match(r"\W*\w+\W*([A-E]|[IVX]{1,4}|\d)\b\W*(?=\w)", text)      # a missed rule leaves "Part - B Describe ..." in one row
                if joined and count_words(text[joined.end():]) >= 3:
                    questions.append(f"Part {joined.group(1)}")
                    text = text[joined.end():]
                else:
                    questions.append(text if SECTION.fullmatch(text) else f"Part {letter.group(1) if letter else 'ABCDEFGH'[min(sections, 8) - 1]}")
                    continue
            else:
                continue
        words = count_words(text)
        if not words:
            continue
        right = [c for c in cells if c[0] >= b]  # the marks column follows the question column; marks sit on its first line
        marks = None
        if right:  # black and white; read normally first ("2 L1" from a merged Marks | BT cell gives 2), then digits only
            top = cv2.threshold(clean[y0 + 4:min(y1 - 4, y0 + 80), right[0][0] + 8:right[0][1] - 8], 0, 255,
                                cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
            marks = (re.match(r"\W*(\d{1,3})\b", tesseract(top, lang, 7, until))
                     or re.match(r"\W*(\d{1,3})\b", tesseract(top, lang, 7, until, "-c tessedit_char_whitelist=0123456789")))
        if words < 3 and not marks:      # "OR" and stray cells; "Define osmosis." has marks beside it
            continue
        text = re.sub(r"^\(?\d{1,3}[.)]?\s+(?=\w)", "", text)
        count += 1
        questions.append(f"Q{done + count}. {text}" + (f" [{marks.group(1)}]" if marks and f"[{marks.group(1)}]" not in text else ""))
    if count < (1 if done else 2):
        return None
    # The header above the questions is a mix of crest, logo and table cells: keep the course title
    # and any "Note:" / "Instructions:" items, otherwise all of it for the preparer to tidy.
    blob = " ".join(header)
    note_at = r"\b\S?(?:ote|nstructions?)\s*[:;]"
    title = re.search(rf"title\s*[:;]\s*(.+?)\s*(?:\b\S{{0,2}}ourse\s+c\w*|\||{note_at}|$)", blob, re.I)
    note = re.search(rf"{note_at}\s*(.+)$", blob, re.I)
    if title:
        items = re.split(r"\s*\b(?:\d{1,2}|[IVX]{1,3})[.)]\s+", note.group(1)) if note else []
        header = [title.group(1), *(x for x in items if x.strip())]
    if done:  # a repeated page heading is dropped; other text stays, for the preparer to see
        header = [] if title else [x for x in header if len(re.findall(r"[^\W\d_]{2,}", x)) >= 4]
    return header + questions


def count_words(text):
    return len(re.findall(r"[^\W\d_]{2,}", text))


def row_text(cell, lang, until):
    return re.sub(r"\s+", " ", tesseract(cell, lang, 6, until)).strip(" |_—-–~")


def ocr(image, lang, done=0, until=math.inf):
    """-> (text lines, number of questions read from a table)"""
    until = min(until, time.monotonic() + OCR_SECONDS)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    flat, ink, hor, ver = prepare(gray)
    clean = np.where(cv2.dilate(hor | ver, np.ones((3, 3), np.uint8)) > 0, 255, flat).astype(np.uint8)  # even grey page, rules erased
    table = table_lines(clean, hor, ver, lang, until, done)
    return (table, sum(bool(re.match(r"Q\d+\. ", x)) for x in table)) if table else (tesseract(clean, lang, 4, until).splitlines(), 0)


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
        lines, done, until = [], 0, time.monotonic() + OCR_TOTAL
        for page in doc:  # scanned: no text layer
            # 300 dpi, lowered for large pages; a page that would need under 100 dpi to fit
            # the pixel budget is refused, so no crafted page size can exhaust memory.
            w, h = page.rect.width / 72, page.rect.height / 72
            if not (math.isfinite(w) and math.isfinite(h) and w > 0 and h > 0):
                raise ValueError("This PDF has a page with an invalid size.")
            dpi = min(300, (MAX_PAGE_PIXELS / (w * h)) ** .5)
            if dpi < 100:
                raise ValueError("This PDF has a page too large to read. Scan it at A4 or A3 size.")
            pix = page.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72), colorspace=pymupdf.csGRAY)
            more, found = ocr(np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width), lang, done, until)
            lines, done = lines + more, done + found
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
    # Word writes UTF-8. Check and parse the same decoded text, so another encoding
    # cannot hide a DTD or entity declaration from the check.
    try:
        text_xml = xml.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("This Word file is not in the expected format.") from exc
    declared = re.match(r"\s*<\?xml[^>]*encoding=[\"']([^\"']+)", text_xml)
    if (declared and declared.group(1).lower().replace("_", "-") not in ("utf-8", "utf8")) or re.search(r"<!(DOCTYPE|ENTITY)", text_xml, re.I):
        raise ValueError("This Word file contains unsupported markup.")
    text_xml = re.sub(r"^\s*<\?xml[^>]*\?>", "", text_xml)  # str input; the declaration is already checked
    lines, counters = [], {}
    for p in ElementTree.fromstring(text_xml).iter(W + "p"):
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
    return ocr(image, lang)[0]


def start(line):
    m = LABELLED.match(line) or BARE.match(line)
    return (int(m.group(1).translate(DIGITS)), m.group(2).strip()) if m else None


def join(lines):
    """Rejoin lines a PDF or OCR wrapped, mending words hyphenated across lines. Linear time."""
    parts = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if parts and parts[-1].endswith("-") and line[:1].islower():
            parts[-1] = parts[-1][:-1] + line
        else:
            parts.append(line)
    return re.sub(r"\s+", " ", " ".join(parts))


def split(lines):
    lines = [x.strip() for x in lines if x.strip() and not PAGE_NUMBER.match(x)]
    if len(lines) > MAX_LINES:
        raise ValueError(f"This paper has more than {MAX_LINES} lines of text.")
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
        return dict(title=title, instructions=[], questions=body, numbered=False, sections=[])
    # Part A 1-5, Part B 1-5: each named part has its own list, which may also go on counting (6-10).
    named = [i for i, x in enumerate(body) if SECTION.fullmatch(x)]
    parts, last = [], 0
    for a, b in zip(named, [*named[1:], len(body)]):
        run = []
        for mark in (m for m in marks if a < m[0] < b):
            if mark[1] == (run[-1][1] if run else last) + 1 or (not run and mark[1] == 1):
                run.append(mark)
        if run:
            parts.append((body[a], run)); last = run[-1][1]
    sections = []
    if sum(len(run) for _, run in parts) >= len(best):
        best = []
        for label, run in parts:
            sections.append([len(best), label]); best += run
    questions = []
    for k, (i, _, first) in enumerate(best):
        end = min([best[k + 1][0] if k + 1 < len(best) else len(body), *(s for s in named if s > i)])
        questions.append(join([first, *body[i + 1:end]]))
    head = [x for x in body[:best[0][0]] if not HEADING.match(x) and not SECTION.fullmatch(x)]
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
    return dict(title=title, instructions=[x for x in instructions if x], questions=questions, numbered=True, sections=sections)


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
    paper = split(["Test", "Note:", "Part - A", "1. Why is A?", "2. Why is B?", "Part - B", "1. Explain C", "in detail.", "2. Explain D."])
    assert paper["questions"] == ["Why is A?", "Why is B?", "Explain C in detail.", "Explain D."], paper
    assert paper["sections"] == [[0, "Part - A"], [2, "Part - B"]] and not paper["instructions"], paper
    print("paper_import self-check passed")
