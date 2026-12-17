"""Use only with python -m scripts.smoke_server and a built web/dist."""
from zipfile import ZipFile

import pymupdf
from playwright.sync_api import sync_playwright

KEY = "public-browser-test-only"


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
    assert not errors, errors
    print("Browser passed login, review, opt-out, image ZIP, short rejection, West photo, history and report.")
    browser.close()
