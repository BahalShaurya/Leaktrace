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
    page.get_by_role("heading", name="Getting started").wait_for()      # home screen, no exams yet
    check_width(page)
    page.get_by_text("Prepare copies", exact=True).click()
    following = page.get_by_role("button", name="Next", exact=True)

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
    assert following.is_disabled()
    checked = page.get_by_label("I checked the title and every question")
    checked.check()
    following.click()
    page.locator("#mode").select_option("automatic")
    review = page.get_by_role("button", name="Review wording")
    assert review.is_enabled()
    page.get_by_role("button", name=re.compile(r"^1\s*Paper$")).click()
    page.locator("#dt").fill("Mock Science Test A")
    assert not checked.is_checked() and following.is_disabled()
    assert page.get_by_role("button", name=re.compile(r"^2\s*Centres and marks$")).is_disabled(), "an unchecked paper must not go on"
    checked.check()
    following.click()
    review.click()
    page.locator(".review h3").first.wait_for(timeout=60000)
    check_width(page)
    page.get_by_role("button", name=re.compile(r"^2\s*Centres and marks$")).click()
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
    assert not approved.is_checked() and following.is_disabled()
    approved.check()
    following.click()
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
    page.get_by_role("button", name="Change the evidence").click()
    assert page.locator("#tx0").input_value() == "short fragment" and page.locator("#k").input_value() == KEY
    page.locator("#tx0").fill("")
    page.locator("input[type=file]").set_input_files({"name":"page.png", "mimeType":"image/png", "buffer":photo})
    page.get_by_text("Analyse", exact=True).click()
    page.get_by_role("heading", name="West", exact=True).wait_for(timeout=90000)
    assert page.locator(".line .tag").count() >= 2, "the enlarged line shows measured shifts"
    page.get_by_text("Past results", exact=True).click()
    page.get_by_role("button", name="Open", exact=True).first.click()
    page.get_by_role("heading", name="West", exact=True).wait_for()
    with page.expect_download() as report:
        page.get_by_role("link", name="Download report").click()
    assert report.value.path().read_bytes().startswith(b"%PDF")
    page.go_back()
    page.get_by_role("heading", name="Past results", exact=True).wait_for()

    # Rewritten questions in the leaked copy's order: no original sentence survives, the order still names the centre.
    page.get_by_text("Trace a leak", exact=True).click()
    leaked = rewritten(page, "West")
    page.locator("#k").fill(KEY)
    page.locator("#tx0").fill(leaked)
    page.get_by_text("Analyse", exact=True).click()
    page.get_by_role("heading", name="West", exact=True).wait_for(timeout=90000)
    assert "Match" in page.locator(".channel", has_text="Question order").locator(".state").inner_text()
    assert page.get_by_role("heading", name="Questions from this exam").count() == 1
    check_width(page)
    # Look: mode, searchable themes and accents apply at once and survive a reload.
    background = "getComputedStyle(document.body).backgroundColor"
    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_role("radio", name="Dark", exact=True).check(force=True)
    dark = page.evaluate(background)
    page.get_by_role("button", name="Dark theme").click()
    page.keyboard.type("drac")
    page.keyboard.press("Enter")
    assert page.evaluate(background) == "rgb(40, 42, 54)" != dark      # Dracula
    page.get_by_role("radio", name="Green", exact=True).check(force=True)
    accent = page.evaluate("document.documentElement.style.getPropertyValue('--acc')")
    page.locator("#size").select_option("20")
    check_width(page)
    page.reload()
    page.get_by_role("heading", name="Settings").wait_for()
    assert page.evaluate(background) == "rgb(40, 42, 54)" and page.evaluate("document.documentElement.style.getPropertyValue('--acc')") == accent
    page.get_by_role("button", name="Switch to light mode").click()
    assert page.evaluate(background) == "rgb(255, 255, 255)"
    page.get_by_role("button", name="Reset to the original look").click()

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
    verdict = page.locator(".verdict h1").inner_text()
    print("Handwritten case verdict:", verdict, "|", page.locator(".channel").first.inner_text().replace("\n", " "))
    assert verdict == "West", verdict
    check_width(page)

    assert not errors, errors
    print("Browser passed login, review, opt-out, image ZIP, short rejection, West photo, history, report,")
    print("PDF paper draft and check and handwritten case.")
    browser.close()
