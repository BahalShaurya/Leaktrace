"""Exercise review state with a fixed OCR response on the disposable smoke server.

Add --best to also read a page with the installed best-quality reader (about two minutes, 8 GB of free memory).
"""
import os
import sys

from playwright.sync_api import expect, sync_playwright

URL = "http://127.0.0.1:" + os.environ.get("SMOKE_PORT", "8127")      # set SMOKE_PORT for the server and the test if 8127 is taken


def review(page):
    original = "List two sourcs of clean energy."
    suggested = "List two sources of clean energy."
    page.route("**/api/cases", lambda route: route.fulfill(json=[
        dict(case_id="1234567890", title="Review fixture", wording=20, lang="en", archive=True, n_centres=10)
    ]))
    page.route("**/api/handwriting", lambda route: route.fulfill(json=dict(
        guided=True, raw_lines=[dict(text=original, uncertain=True)],
        lines=[dict(text=suggested, uncertain=True)])))
    page.get_by_text("Trace a leak", exact=True).click()
    page.locator("#k").fill("test-only-key")
    page.get_by_label("Handwritten copy", exact=False).check()
    page.get_by_label("Handwritten pages", exact=True).set_input_files(
        dict(name="test.png", mimeType="image/png", buffer=b"mocked-response"))
    text = page.locator("#handText")
    confirm = page.get_by_label("I checked the transcript", exact=False)
    analyse = page.get_by_role("button", name="Analyse", exact=True)
    expect(text).to_have_value(suggested)
    expect(analyse).to_be_disabled()
    confirm.check()
    expect(analyse).to_be_enabled()
    text.fill(suggested + " edited")
    expect(confirm).not_to_be_checked()
    expect(analyse).to_be_disabled()
    page.get_by_label("Printed copy", exact=False).check()
    page.get_by_label("Handwritten copy", exact=False).check()
    expect(analyse).to_be_disabled()
    page.get_by_role("button", name="Restore original OCR", exact=False).click()
    expect(text).to_have_value(original)
    expect(confirm).to_have_count(0)
    expect(analyse).to_be_enabled()
    # Use the real local OCR endpoint for an empty page and a sideways page.
    page.unroute("**/api/handwriting")
    page.get_by_label("Use the original exam", exact=False).uncheck()
    page.get_by_role("button", name="Remove test.png").click()
    import io
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (880, 480), "white")
    def upload(image, name):
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        page.get_by_label("Handwritten pages", exact=True).set_input_files(
            dict(name=name, mimeType="image/png", buffer=buf.getvalue()))
    upload(img, "blank.png")
    expect(page.get_by_text("No lines found", exact=False)).to_be_visible(timeout=45000)
    expect(analyse).to_be_disabled()
    expect(page.locator("#handBlock")).to_contain_text("Analyse needs text")
    page.get_by_role("button", name="Remove blank.png").click()
    font = ImageFont.truetype("C:/Windows/Fonts/Inkfree.ttf", 42)
    for i in range(4):
        ImageDraw.Draw(img).text((40, 55 + i * 96), "List two sources of clean energy.", font=font, fill="#152454")
    upload(img.transpose(Image.Transpose.ROTATE_270), "sideways.png")
    expect(page.get_by_text("Rotated page 1", exact=False)).to_be_visible(timeout=45000)
    expect(analyse).to_be_enabled()
    page.get_by_role("button", name="Rotate page 1 right", exact=False).click()
    expect(page.get_by_text("Previous transcript kept", exact=False)).to_be_visible(timeout=45000)
    page.get_by_role("button", name="Rotate page 1 left", exact=False).click()
    expect(page.get_by_text("Rotated page 1", exact=False)).to_be_visible(timeout=45000)
    expect(analyse).to_be_enabled()
    if "--best" in sys.argv:
        page.get_by_role("button", name="Best-quality read", exact=True).click()
        expect(page.get_by_text("Best-quality read, about 1 to 2 minutes a page", exact=False)).to_be_visible()
        expect(page.get_by_text("believable wrong word", exact=False)).to_be_visible(timeout=300000)
        assert text.input_value().splitlines() == ["List two sources of clean energy."] * 4, text.input_value()
        page.screenshot(path="outputs/e24/best.png", full_page=True)


if __name__ == "__main__":
    with sync_playwright() as engine:
        browser = engine.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(8000)
        page.goto(URL)
        page.locator("#u").fill("demo")
        page.locator("#p").fill("browser-demo-only")
        page.get_by_role("button", name="Sign in").click()
        review(page)
        browser.close()
        print("Guided review, recheck, mode switch and restore passed.")
