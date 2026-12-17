"""Use only with python -m scripts.smoke_server and a built web/dist."""
import io
import re
import random
from zipfile import ZipFile

import pymupdf
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import expect, sync_playwright

KEY = "public-browser-test-only"


def handwritten(lines, font="C:/Windows/Fonts/Inkfree.ttf"):
    """Synthetic handwriting-style photo. A computer font, not a person's writing."""
    rng = random.Random(7)
    img = Image.new("RGB", (1680, 1500), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        x = 65
        for word in f"{i + 1}. {line}".split():
            face = ImageFont.truetype(font, rng.randint(37, 41))
            draw.text((x, 86 + i * 138 + rng.randint(-3, 3)), word, font=face, fill="#192a52")
            x += draw.textlength(word, font=face) + rng.randint(13, 19)
    out = io.BytesIO()
    img.rotate(rng.uniform(-2, 2), fillcolor="white").save(out, "JPEG", quality=80)
    return out.getvalue()


def check_width(page):
    for width in (375, 1280):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


with sync_playwright() as engine:
    browser = engine.chromium.launch()
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto("http://127.0.0.1:8127")
    page.locator("#u").fill("demo")
    page.locator("#p").fill("browser-demo-only")
    page.get_by_role("button", name="Sign in").click()

    # A computer-made PDF paper becomes a draft that must be checked before use.
    with pymupdf.open() as doc:
        sheet = doc.new_page()
        for i, line in enumerate(["Mock Science Test", "1. Name two planets near the Sun. [2]",
                                  "2. List two gases in the air and give one use of", "each. [4]", "3. State one property of iron. [1]"]):
            sheet.insert_text((50, 70 + i * 28), line, fontsize=12)
        paper_pdf = doc.tobytes()
    page.locator("input[type=file]").first.set_input_files({"name": "paper.pdf", "mimeType": "application/pdf", "buffer": paper_pdf})
    page.locator("input[type=file]").last.set_input_files(
        {"name": "list.csv", "mimeType": "text/csv", "buffer": b"East\nWest\nNorth"})
    expect(page.locator("#dq")).to_have_value(re.compile("each. \\[4\\]"), timeout=60000)
    assert page.locator("#dt").input_value() == "Mock Science Test"
    assert page.get_by_text("3 questions", exact=False).count() == 1
    page.locator("#mode").select_option("automatic")
    review = page.get_by_role("button", name="Review wording")
    assert review.is_disabled()
    checked = page.get_by_label("I checked the title and every question")
    checked.check()
    assert review.is_enabled()
    page.locator("#dt").fill("Mock Science Test A")
    assert not checked.is_checked() and review.is_disabled()
    checked.check()
    review.click()
    page.locator(".review h3").wait_for(timeout=60000)
    check_width(page)
    page.locator("#mode").select_option("spacing")
    page.locator("input[type=file]").first.set_input_files("data/mock_papers/english.json")
    page.locator("input[type=file]").last.set_input_files(
        {"name": "list.csv", "mimeType": "text/csv", "buffer": b"East\nWest\nNorth"})
    page.locator("#mode").select_option("automatic")
    page.get_by_text("Review wording", exact=True).click()
    page.locator(".pairs mark").first.wait_for()
    assert page.locator(".coverage li").count() == 3
    assert page.get_by_text("Both edits", exact=True).count() > 0
    assert page.get_by_text("Similar demand", exact=False).count() > 0
    assert "33 choices across 25 questions" in page.locator(".review h3").inner_text()
    dual = page.get_by_role("checkbox", name="Include question 5", exact=True)
    dual.uncheck()
    assert "31 choices across 24 questions" in page.locator(".review h3").inner_text()
    dual.check()
    check_width(page)
    approved = page.get_by_role("checkbox", name="I reviewed")
    approved.check()
    page.get_by_role("checkbox", name="Include question 1", exact=True).uncheck()
    assert not approved.is_checked()
    approved.check()
    page.locator("#k").fill(KEY)
    page.get_by_text("Make copies", exact=True).click()
    link = page.get_by_text("Download copies", exact=True)
    link.wait_for(timeout=120000)
    with page.expect_download() as download:
        link.click()
    with ZipFile(download.value.path()) as archive:
        with pymupdf.open(stream=archive.read("copies/West.pdf"), filetype="pdf") as pdf:
            assert not any(p.get_text() for p in pdf)
            photo = pdf[0].get_pixmap(dpi=170).tobytes("png")
            pages = [{"name": f"hand{i + 1}.png", "mimeType": "image/png", "buffer": p.get_pixmap(dpi=150).tobytes("png")} for i, p in enumerate(pdf)]
    page.get_by_text("Trace a leak", exact=True).click()
    page.locator("#tx0").fill("short fragment")
    page.locator("#k").fill(KEY)
    page.get_by_text("Analyse", exact=True).click()
    page.get_by_text("No centre identified", exact=True).wait_for()
    check_width(page)
    page.locator("#tx0").fill("")
    page.locator("input[type=file]").set_input_files({"name":"page.png", "mimeType":"image/png", "buffer":photo})
    page.get_by_text("Analyse", exact=True).click()
    page.get_by_role("heading", name="West", exact=True).wait_for(timeout=90000)
    page.get_by_text("Past results", exact=True).click()
    page.get_by_role("button", name="Open", exact=True).first.click()
    page.get_by_role("heading", name="West", exact=True).wait_for()
    with page.expect_download() as report:
        page.get_by_text("Download report (PDF)").click()
    assert report.value.path().read_bytes().startswith(b"%PDF")

    # Handwritten copy of a prepared case: only the reviewed text goes to /api/decode.
    page.get_by_text("Trace a leak", exact=True).click()
    page.get_by_label("Handwritten copy", exact=False).check()
    page.locator("input[type=file]").set_input_files(pages)
    expect(page.locator("#handText")).to_have_value(re.compile(r".{40,}", re.S), timeout=300000)  # TrOCR: ~15 s a dense page + first load
    page.locator("#k").fill(KEY)
    page.get_by_text("Analyse", exact=True).click()
    page.locator(".verdict").wait_for(timeout=90000)
    assert page.locator(".tabs2").count() == 0, "handwritten photo must not enter spacing analysis"
    verdict = page.locator(".verdict h2").inner_text()
    print("Handwritten case verdict:", verdict, "|", page.locator(".channel").first.inner_text().replace("\n", " "))
    assert verdict == "West", verdict
    check_width(page)

    # Teacher demo: blind draw, handwritten photo, unrelated copy, correction, reveal and reset.
    page.get_by_text("Teacher demo", exact=True).click()
    with page.expect_download() as pack:
        page.get_by_text("Download all 10 PDFs").click()
    with ZipFile(pack.value.path()) as archive:
        assert len(archive.namelist()) == 10
        with pymupdf.open(stream=archive.read("Centre 07.pdf"), filetype="pdf") as pdf:
            assert not pdf[0].get_text(), "teacher pages must be image-only"
            other = pdf[0].get_pixmap(dpi=150).tobytes("png")
    page.get_by_role("button", name="Draw a random paper").click()
    page.locator(".quiz li").nth(9).wait_for()
    drawn = page.locator(".quiz li").all_inner_texts()
    assert len(drawn) == 10
    page.locator("input[type=file]").set_input_files({"name": "hand.jpg", "mimeType": "image/jpeg", "buffer": handwritten(drawn)})
    page.locator(".classroom .verdict").wait_for(timeout=180000)
    found = page.locator(".classroom .verdict h2").inner_text()
    page.get_by_role("button", name="Reveal drawn centre").click()
    status = page.get_by_role("status").filter(has_text="Drawn paper").inner_text()
    assert found in status and "Match" in status, (found, status)
    check_width(page)
    page.locator("#handText").fill("\n".join(page.locator("#handText").input_value().splitlines()[:4]))
    page.get_by_role("button", name="Trace transcript").click()
    page.get_by_role("heading", name="Inconclusive").wait_for()
    page.get_by_role("button", name="Draw again").click()
    assert page.locator("#handText").input_value() == "" and page.locator(".classroom .verdict").count() == 0
    page.locator("input[type=file]").set_input_files({"name": "other.png", "mimeType": "image/png", "buffer": other})
    page.locator(".classroom .verdict").wait_for(timeout=180000)
    assert page.locator(".classroom .verdict h2").inner_text() == "Centre 07", "result must follow the pixels"
    page.get_by_role("button", name="Reveal drawn centre").click()
    status = page.get_by_role("status").filter(has_text="Drawn paper").inner_text()
    assert ("Match" in status) == ("Centre 07" in status), status
    assert not errors, errors
    print("Browser passed login, review, opt-out, image ZIP, short rejection, West photo, history, report,")
    print("PDF paper draft and check, handwritten case, teacher draw, handwriting OCR, correction, reveal, reset, unrelated copy and pack.")
    browser.close()
