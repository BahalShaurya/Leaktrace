"""Use only with python -m scripts.smoke_server and a built web/dist."""
import json
import os
import re
from zipfile import ZipFile

import pymupdf
from playwright.sync_api import expect, sync_playwright

URL = "http://127.0.0.1:" + os.environ.get("SMOKE_PORT", "8127")      # set SMOKE_PORT for the server and the test if 8127 is taken

KEY = "public-browser-test-only"


def rewritten(page, centre):
    """The mock paper's hand-written rewrites, in the order printed on one centre's copy."""
    page.get_by_text("Prepare copies", exact=True).click()
    href = page.get_by_text("Answer order", exact=True).first.get_attribute("href")
    page.get_by_text("Trace a leak", exact=True).click()
    rows = page.request.get(URL + href).text().lstrip("\ufeff").splitlines()
    order = next(r for r in rows if r.startswith(centre + ",")).split(",")[1:13]
    texts = json.load(open("data/mock_papers/rewrites.json", encoding="utf8"))["rewrites"]
    return "\n".join(texts[int(q) - 1] for q in order)


def check_width(page):
    for width in (375, 1280):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


with sync_playwright() as engine:
    browser = engine.chromium.launch()
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(URL)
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
    page.locator(".review h3").first.wait_for(timeout=60000)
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
    assert "33 choices across 25 questions" in page.locator(".review h3").first.inner_text()
    dual = page.get_by_role("checkbox", name="Include question 5", exact=True)
    dual.uncheck()
    assert "31 choices across 24 questions" in page.locator(".review h3").first.inner_text()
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

    # Rewritten questions in the leaked copy's order: no original sentence survives, the order still names the centre.
    page.get_by_text("Past results", exact=True).click()
    page.get_by_text("Trace a leak", exact=True).click()
    leaked = rewritten(page, "West")
    page.locator("#k").fill(KEY)
    page.locator("#tx0").fill(leaked)
    page.get_by_text("Analyse", exact=True).click()
    page.get_by_role("heading", name="West", exact=True).wait_for(timeout=90000)
    assert "Question order · Match" in page.locator(".result").inner_text()
    assert page.get_by_role("heading", name="Questions from this exam").count() == 1
    check_width(page)
    # Theme switch: applies at once and survives a reload.
    page.get_by_label("Theme").select_option("dark")
    dark = page.evaluate("getComputedStyle(document.body).backgroundColor")
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark" and page.evaluate("getComputedStyle(document.body).backgroundColor") == dark
    page.get_by_label("Theme").select_option("light")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") != dark
    page.get_by_label("Theme").select_option("")

    # Handwritten copy of a prepared case: only the reviewed text goes to /api/decode.
    page.get_by_text("Prepare copies", exact=True).click()      # starts Trace a leak afresh, without a key
    page.get_by_text("Trace a leak", exact=True).click()
    page.get_by_label("Handwritten copy", exact=False).check()
    page.locator("#k").fill(KEY)
    page.locator("input[type=file]").set_input_files(pages)
    expect(page.locator("#handText")).to_have_value(re.compile(r".{40,}", re.S), timeout=300000)  # TrOCR: ~15 s a dense page + first load
    expect(page.get_by_text("Exam guidance applied.", exact=False)).to_be_visible(timeout=300000)      # shown after the second look at unclear lines
    confirmation = page.get_by_label("I checked the transcript", exact=False)
    if confirmation.count():
        expect(page.get_by_text("Analyse", exact=True)).to_be_disabled()
        confirmation.check()
    expect(page.get_by_text("Analyse", exact=True)).to_be_enabled(timeout=300000)      # unclear lines get a second reading first
    page.get_by_text("Analyse", exact=True).click()
    page.locator(".verdict").wait_for(timeout=90000)
    assert page.locator(".tabs2").count() == 0, "handwritten photo must not enter spacing analysis"
    verdict = page.locator(".verdict h2").inner_text()
    print("Handwritten case verdict:", verdict, "|", page.locator(".channel").first.inner_text().replace("\n", " "))
    assert verdict == "West", verdict
    check_width(page)

    assert not errors, errors
    print("Browser passed login, review, opt-out, image ZIP, short rejection, West photo, history, report,")
    print("PDF paper draft and check and handwritten case.")
    browser.close()
