"""Exercise review state with a fixed OCR response on the disposable smoke server."""
from playwright.sync_api import expect, sync_playwright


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


if __name__ == "__main__":
    with sync_playwright() as engine:
        browser = engine.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(8000)
        page.goto("http://127.0.0.1:8127")
        page.locator("#u").fill("demo")
        page.locator("#p").fill("browser-demo-only")
        page.get_by_role("button", name="Sign in").click()
        review(page)
        browser.close()
        print("Guided review, recheck, mode switch and restore passed.")
