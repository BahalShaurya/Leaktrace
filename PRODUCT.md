# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Exam office staff first (confirmed by the owner, 23 December 2026). Two roles: a **preparer** makes one marked copy of a
question paper for every exam centre before the exam; an **investigator** traces a leaked copy afterwards. They work at a
desk in an office, often under time pressure, and mistakes are costly. Project evaluators watching a demo are a second audience.

## Product Purpose
Every centre gets a copy of the same paper that is subtly different. If a photo, retyped text, rewritten text or a
handwritten copy leaks, LeakTrace compares it with the issued copies and names the centre whose copy it came from,
or says there is not enough evidence. Success: the right centre, or an honest "no centre identified".

## Positioning
Three marks in one paper: word and line spacing shifts of a fraction of a point, reviewed wording choices, and a question
order of its own for each centre. The order survives a complete rewrite. A false match is limited to 1 in 1,000 by design.

## Operating Context
Runs on one computer without internet, as a Windows desktop window (1180 x 860) or in a browser. Papers come as PDF,
Word, photo or text; centre lists as CSV. Copies are printed at actual size and handed out by centre. Each exam has a secret
key that LeakTrace never stores. Reports are PDF.

## Capabilities and Constraints
- React and Vite, no other interface library. Everything is local and free: no web fonts from the internet, no trackers.
- Screens: sign in, first account, home, prepare copies, trace a leak, past results, settings. Light, dark and system themes, accents.
- Tracing rules, thresholds and wording of evidence are not design decisions and stay as they are.
- Terms: centre, copy, exam, secret key, spacing, wording, question order, match, no centre identified.
- Analysis takes 10 to 30 seconds a photo; best-quality handwriting reading 1 to 2 minutes a page.

## Brand Commitments
The name LeakTrace and its mark: two rows of three bars, one bar shifted.

## Evidence on Hand
Mock papers and centre lists in data/mock_papers. No customers, testimonials or real exam data exist; none may be invented.

## Product Principles
1. A match points to a copy. It never proves who leaked it. Say so wherever a centre is named.
2. "No centre identified" is a proper answer, not an error.
3. One decision at a time; nothing irreversible happens without a review.
4. Show the evidence behind every result.
5. Plain words before statistics.

## Accessibility & Inclusion
Keyboard and screen-reader use of every control, visible focus, state never by colour alone, English and Hindi text.
