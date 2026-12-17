"""What to do when no centre could be named: one plain instruction per problem that the measurements really show.

Limits were set on simulated photos (eval/advice_check.py).  Camera shake and a photo of a different paper look the same to the
decoder (text is there, but it cannot be matched), so that advice names both."""
import math

SMALL_PX, BLURRED, FEW_LINES = 700, 0.035, 5

TEXT = dict(
    no_pattern=("The photo is clear, but it matches no centre", "A better photo is unlikely to help. Check that you chose the right exam and pasted the whole key. If both are right, this may be an unmarked copy, a copy from a centre that is not on the list, or one whose spacing was changed."),
    conflict=("The photos are from different copies", "Analyse the photos of each copy separately."),
    mixed=("The evidence points to different copies", "Check each photo or piece of text separately. Also compare any typed text with the leaked copy."),
    small=("The picture is too small", "Use the original photo, not a preview or a shrunken copy. On WhatsApp, send it as a document."),
    blurry=("The photo is out of focus", "Tap the text on the phone screen to focus, hold still, and use good light."),
    unmatched=("The text could not be matched to this exam", "Check that you chose the right exam. If you did, take the photo again: hold the phone still, use good light, and show more of the page."),
    few_lines=("Too little of the page is visible", "Show at least 8 full lines, or add photos of other parts of the same copy."),
    unclear=("The text is not clear enough to measure", "Move closer, hold the phone straight above the page, and use good light. Add the new photo to the ones you already have."),
    more_text=("More of the leaked text is needed", "Add more of the questions exactly as they appear in the leak, or add a photo of the copy."),
    more=("A little more evidence is needed", "Keep these photos and add another clear one showing a different part of the same copy."))

def photo_problem(r):
    """Main problem of one decoded photo, or None if it can be measured well."""
    d = r.get("diag") or {}; lines = d.get("lines_visible")
    if lines is None:      # never matched to the paper
        return "small" if d.get("height", SMALL_PX) < SMALL_PX and d.get("width", SMALL_PX) < SMALL_PX else "blurry" if d.get("sharpness", 1) < BLURRED else "unmatched"
    if lines <= FEW_LINES: return "few_lines"
    if r.get("strength", 0) < 1.5 * lines: return "blurry" if d.get("sharpness", 1) < BLURRED else "unclear"
    return None

def advise(combined, singles, n_centres, alpha):
    """-> list of {code, title, text, photos} (photos = 1-based numbers, empty when it is about all of them)."""
    if combined.get("accept"): return []
    item = lambda code, photos=(): dict(code=code, title=TEXT[code][0], text=TEXT[code][1], photos=list(photos))
    if combined.get("issued_mismatch"): return []      # the result already says what to check
    if combined.get("conflict"): return [item("conflict")]
    if combined.get("ambiguous"): return [item("mixed")]
    if not singles: return [item("more_text")]
    # Wording cases carry no combined strength: their reference page is rebuilt from the words that were read, so "no pattern" would be unsafe.
    if combined.get("strength", 0) >= 2.5 * math.log2(n_centres / alpha): return [item("no_pattern")]      # a marked copy would have been named
    found = {}
    for i, s in enumerate(singles, 1): found.setdefault(photo_problem(s), []).append(i)
    out = [item(c, [] if len(p) == len(singles) else p) for c, p in found.items() if c]
    return out or [item("more")]
