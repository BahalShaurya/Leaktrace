# Work log

## 2026-12-17 | Setup

- Cloned BahalShaurya/Leaktrace locally and branched from main at 3cc7755.
- Inspected common, embed, decode, api, web, existing tests and mock papers.
- Installed pinned Python packages in .venv and ran npm ci --prefix web --ignore-scripts.
  Native Windows lacks the required OCR and rendering stack. Preparing an isolated
  Ubuntu-24.04 WSL environment under .venv/linux using local extracted packages.
- Existing report and outputs describe the original spacing experiments only.

## Baseline and wording experiment

- WSL Ubuntu packages extracted in .venv/linux, with .venv/leaktrace.sh setting
  PATH, fonts and OCR data paths. Inside Ubuntu from the repository root, run
  source .venv/leaktrace.sh then python -m pytest -q. Original 11 tests passed in
  99.81s (local .venv/baseline.log). Both alternative layouts of layered.json use
  34, 36 and 16 lines across three pages in this environment.
- Added common/wording.py, embed/layered.py, layered.json and centres.csv.
  First E6 run found 6 single-centre leads among 100 mixed transcripts. Added a
  veto for strong competing sections and a second deterministic trial seed.
  A shared section alone is insufficient for conflict if the entire copy matches.
- In progress: API jobs and OCR reuse, then UI, integration tests and final E6.

## Implementation checkpoints

- Added api/cases.py for parsing, filename validation, per-case key derivation,
  private artifacts and ZIP creation. Each new case has its own 128-bit random
  ID. The downloadable ZIP excludes the original and layout. Old case IDs remain
  usable for photo analysis, while their unsafe archives are withheld.
- Refactored decode/pipeline.py so api/investigate.py can reuse the same OCR for
  both layers and rebuild a visual reference. Photo decoder state and null matrices
  are request-local. api/main.py exposes inspection, case jobs, example downloads,
  transcript and photo analysis. The optional web build mounts on the API port.
- Updated web/src/App.jsx and styles.css with pair review, explicit author
  confirmation, example downloads, progress, transcript input and separate evidence.
  It no longer reports 1 minus p as confidence. No frontend dependencies changed.
- Added numeric and bracket checks, a legacy API regression test, E7 photo
  experiment, local launcher and optional Playwright smoke test.
- README.md and docs/LAYERED.md describe usage, design, assumptions and results.
  The old report and earlier raw outputs remain unchanged.

## Checks

- npm.cmd run build --prefix web passed. The 15-test intermediate suite passed.
- The first browser run timed out locating the evidence dropdown by literal label.
  Switching the test to its accessible combobox role fixed it. The rerun at desktop
  and phone widths passed with no page errors, including ZIP download, extracting
  C03 from a PDF, finding C03 in a transcript and withholding a short-text lead.
- E6 final run recorded 1,800 trials over two seeds in outputs/e6/trials.jsonl.
  E7 recorded six simulated photos in outputs/e7/trials.jsonl, including two
  correct wording-only matches with spacing removed. See docs/LAYERED.md.
- No physical printer or phone capture used. No human assessment of equivalence.
- Final Ubuntu regression run passed all 16 tests in 107.20 seconds. npm build,
  browser workflow and git diff --check passed. Temporary smoke server stopped.
- Created ../output/LeakTrace-handoff.zip with the source and only the E6/E7
  JSONL evidence from outputs. Use the current checkout for further edits.

## Automatic grammar | 2026-12-17

User requested automatic alternatives with equivalent meaning and difficulty.
Plan: conservative local transformations, protected spans, uniqueness and layout
checks, paper-wide preview with per-item opt-outs, integration and browser tests.

### Automatic grammar implementation and checks

- Added offline English and Hindi prompt transformations in common/grammar.py.
  Applied one rule per eligible question, preserved the original file and added
  number, layout, length and unique phrase checks. Changed common/wording.py to
  support exact five-word context for otherwise ambiguous edge edits in automatic
  cases. Existing manual cases continue using the original four-word logic.
- Updated inspection and preparation in api/main.py, api/cases.py, embed/layered.py
  and the React review screen. Plain text and JSON work. The preview shows skipped
  reasons, highlights changes and permits per-question exclusions. One checkbox
  confirms the selected set. Excluding an item resets confirmation.
- Generated 25/40 English and 26/40 Hindi pairs. The first E8 run recovered
  English PDF text but Hindi extraction merged words and substituted glyphs.
  Added position-checked Unicode ActualText to automatic Hindi PDFs. Compared
  all three page rasters before and after annotation, with exact pixel equality.
  Inspected page one with Poppler. The initial full suite then caught a PDF
  reader splitting a vowel sign at word 149. Added narrow whitespace repair
  before Devanagari vowel signs and retained checks for all raw characters,
  normalized word boundaries and pixel identity.
- E8 recovered all eight codes per language from extracted whole-PDF text, with
  both unmarked controls rejected. The raw results live in outputs/e8/trials.jsonl.
  The tests concern recovery, not the educational equivalence of the wording.
- Final regression suite passed 30 tests in 132.79 seconds. React build and
  browser tests passed with highlights, exclusion and approval reset, generation,
  C03 text recovery and short-text rejection. Temporary test server stopped.
- Added docs/GRAMMAR_EXAMPLES.md for all 80 mock questions. Packaged the
  current source, docs and E6–E8 rows as ../output/LeakTrace-automatic-grammar.zip.
  The prior handoff archive remains unchanged. No GitHub push.

## Integration with c41bc1a | 2026-12-17

Fetched GitHub main and security-confidence-fixes. Preserved the local draft
at 27aacf1. New branch upgrade/secure-layered starts from upstream main.
Upstream E6–E8 are different experiments. Local language experiments move to
E9–E11. New copies must retain upstream image-only output, accounts, audit,
exact spacing decision and saved results. Earlier notes are historical.

### Integration checks and release checkpoint

- Upstream 67 tests passed (130.15 s) in the isolated Ubuntu copy of c41bc1a.
- Integrated 87 tests passed (159.76 s). After the final conflict-reason
  redaction, all 20 layered and automatic tests passed again (41.74 s).
- npm.cmd run build --prefix web passed. Playwright passed login, highlights,
  page count, opt-out and review reset, 600 dpi image-only ZIP, short text
  rejection, correct West photo, history and PDF report on the mock server.
- E9 reproduced 1,800 transcript rows. E10 produced six image-only simulation
  rows and E11 produced 18 private pre-conversion rendering checks. See
  docs/LAYERED.md for the distinction and docs/UPGRADE.md for the audit.
- New snapshot ../output/LeakTrace-integrated.zip includes the versioned source
  and reports plus the three new mock experiment logs. No private case data.
  No physical print tests or assessment of equal difficulty were conducted.
  The next priority is validation on held-out print and phone captures.

## 17 December 2026 · Advanced upgrade

Started at 2f8e552 with a clean tree. Preserve existing case decoding. Add and test multiple edits, question assessment, mixed-copy abstention and photo recovery. No physical trials or remote changes.

Checkpoint 1 · The first dual-choice pass recovered every bit across 50 copies
per language. The Hindi assessment caught an overlapping normalization rule
on Q31. Recheck after applying the longer form first. E12 completed on the
local Linux stack. The first eight simulated motion cases went from two
correct leads to eight. Both unmarked controls were rejected. Implemented
a bounded unnamed pair and triple veto. Next run E13, regressions and UI checks.

Checkpoint 2 · The review shows 33 choices in 25 English questions and 35
in 26 Hindi questions. Protected questions stay unchanged. The first E13
trial set exposed a misleading single lead on a three-copy mix with five
disagreements in 33 readings. Added a 90% wording agreement floor and ran
fresh seeds plus sparse substitutions. See ADVANCED.md for limits. The
production web build and Chromium workflow passed, including removal of
both choices on Q5, history and report. Regression checks are in progress.

Checkpoint 3 · During the first full suite a short rewrite was correctly
flagged for reading length. Corrected the test expectation and added a
longer control. Fixed Hindi hyphen recognition and added operator and
reordered-number checks. Re-ran E13 with identical final totals.

The initial suite also exposed a chance spacing lead for a wrong secret.
The same test passed on an independent run with different random salt.
Added a separate archive consistency check for new cases instead of
relying on chance. The server stores the original text for new spacing
cases, excludes unused supplied alternatives, and reconstructs the most
populated page of the proposed copy. A mismatch blocks the lead and clears
the photo identities. No secret or password verifier was added. Keep the
private case files and matching fonts and renderer. Pre-existing cases
lack this extra check. The server can still accept a statistical false lead
with a valid key.

Verification used the local Ubuntu environment and temporary case folders.
The earlier full rerun passed 101 tests before the archive check. The final
API, security, layered and automatic tests plus the direct archive test
passed 65 checks. The production web build passed and Playwright passed
again after enabling the archive check. It exercised both viewport widths,
dual-choice exclusion and approval reset, generation, a short transcript,
a photo from the issued PDF, saved history and report download. The mock
server shut down. E12 and E13 produced 12 and 1,300 rows respectively.
ADVANCED.md separates the initial and fresh E13 seeds and documents the
limits. GRAMMAR_EXAMPLES.md lists the additional 17 combinations.

The second final run passed 39 tests across test_advanced, test_combine,
test_score and test_core, including the forced wrong-key lead. The two
final runs overlap by one archive test, giving 103 unique passing tests.
No physical tests, remote publication or user data were involved. The
release files are ../output/LeakTrace-advanced.zip and the cumulative
../output/LeakTrace-advanced.patch from c41bc1a. The ZIP includes the
existing E9–E11 logs plus E12 and E13. Future work should independently
evaluate sparse mixtures on unseen mock papers and larger rosters.

## 17 December 2026 · Classroom and desktop upgrade

Starting from eb4d945. Keep the browser workflow, add a Windows Electron
launcher, local handwriting transcription with review, a blind ten-copy
teacher activity and conservative sparse-substitution handling. Verify with
synthetic data and temporary accounts. No physical testing or publication.

Checkpoint A · Pinned two PP-OCRv5 ONNX artifacts and the character list.
Added an English transcription path that receives no case information.
Thirty synthetic font samples were processed locally, with no physical trials.
The mock activity uses ten questions with twenty wording choices. Draw and
reveal are independent of trace. Multi-centre leads now need full agreement
among readable choices. Conflicting duplicates veto a lead. The mixture
screen groups edits within questions. E14 separately counts swaps with
unchanged wording. Next verify the new UI and Electron lifecycle.

### Paused at the owner's request · 17 December 2026

The next edit is web/src/App.jsx. The new React components exist but
have no imports in App.jsx or Investigate.jsx. The existing desktop
binary still serves the earlier frontend. First-account setup is implemented
in the private server and still needs its UI. Resume from HANDOFF.md
and docs/CLASSROOM.md for exact commands, routes, test data and packaging.

The Electron hidden test passed using a temporary account. The first
combined test run had 104 passes and two failures. Both test issues were
corrected and the focused rerun passed 46/46. A clean full rerun after UI
integration remains outstanding. E14 finished 1,800 trials and E15 traced
30 synthetic font samples. None were human handwriting. The E14 repeat
set still had 10 single leads in 100 sparse swaps, all textually identical.

The checkpoint is local only. Earlier release ZIPs and patches are unchanged.
No completed desktop release, physical testing or GitHub push.

## 17 December 2026 · Classroom and desktop finished (Claude)

Resumed from e2b6661 at web/src/App.jsx, per HANDOFF.md. Uncommitted at
handoff time: the owner had not asked for a commit.

- App.jsx: Teacher demo tab for investigators. First-account form when the
  private desktop server's /api/health reports setup=true (password 10+,
  repeated). Browser login unchanged.
- Investigate.jsx: Printed/Handwritten switch for wording cases. Handwritten
  mode reuses Handwriting.jsx, sends only reviewed text to /api/decode with
  no photo (so no spacing analysis), clears state on case and mode change and
  disables Analyse during OCR. Handwriting.jsx now reads several pages in order.
- First browser run found a single handwritten page of the three-page English
  paper gave Not enough evidence. Multi-page reading fixed it: West, 32/32.
- desktop/main.cjs self-test now drives the React screens. package-lock.json
  added (npm --package-lock-only, Electron 43.3.0). start-desktop.bat added.
  LeakTrace.exe rebuilt from the Studio runtime read-only. Self-test exit 0;
  no backend left in WSL.
- Checks: web build; extended scripts/smoke_web.py passed (details in
  CLASSROOM.md); full pytest 106 passed in 221 s (.venv/claude-suite.log);
  E14 matches the earlier numbers (repeat tenth 10 single leads, fresh tenth
  95 withheld and 5 leads; .venv/claude-e14.log); E15 30/30 font samples
  (.venv/claude-e15.log). 90/90 classroom 5+5 mixes withheld.
- Release files: ../output/LeakTrace-classroom-desktop.zip (source, docs,
  E14/E15 rows; no accounts, cases, venv or node_modules) and the separate
  teacher pack ../output/LeakTrace-10-papers.zip. Plain summary:
  docs/DEMO_GUIDE.md. No GitHub push, no physical or human-handwriting tests.

## 17 December 2026 · E16 real handwriting (Claude)

Owner asked to test the reader on real handwritten photos. Downloaded the
GNHK test split (172 photos + labels) and 18 training photos from the
Hugging Face mirror aryaman27/goodnotes-handwritten-dataset into
../datasets/gnhk (outside the repo). First composed pages had grey crop
boxes and clipped strokes; fixed whitening and padding before measuring.
E16 · real human handwriting (GNHK, CC BY 4.0, 172 real camera photos
from writers around the world). Reader alone: mean character error 38%
(median 30%), 41% of words recovered, 36% of isolated word crops exact.
Quiz pages rebuilt from real handwritten word crops (50 of 54 words real,
4 absent from GNHK drawn in a font), 3 writer mixes x 10 centres: raw OCR
traced 0/30, wrongly named 0/30, withheld 30/30, 63% word error. So with
real handwriting the reviewed transcript does the work: expect to retype
most words. The withholding rule held (no false centre). E15's 30/30 used
computer fonts and overstates real performance.
Logs: .venv/e16.log, outputs/e16/*.jsonl and summary.json (ignored).
Next option: test a stronger free local recognizer on the same benchmark.

## 17 December 2026 · Stronger handwriting reader, E17 (Claude) · PAUSED

Owner asked for a stronger free local model. Candidates downloaded to
../datasets/candidates: PP-OCRv5 server recognizer (official ONNX, Apache
2.0, same dictionary as mobile apart from YAML quoting) and TrOCR base
handwritten (MIT). The int8 TrOCR export hallucinated even on clean GNHK
lines ("Did i tell you..." -> "Bed still gone..."); fp32 read the same
lines almost exactly at ~1 s a line. Integrated fp32 TrOCR as an optional
reader in decode/handwriting.py with scripts/get_handwriting_model.py
(pinned revision e301d1c4, SHA-256 checked, files gitignored). The owner
then added read_lines: batching of 16 lines plus a KV cache through
decoder_with_past_model.onnx, identical text and 2.2x faster (66.8 s ->
30.5 s on 4 test pages). The four TrOCR files total 2.2 GB and stay out of git.

E17 (eval/e17_readers.py) on 40 GNHK test photos and 30 collage quiz pages.
Mobile and server legs ran first; the old run was stopped before its slow
TrOCR leg and that leg was rerun with --only trocr through hw.transcribe.
- mobile: mean CER 0.296, median 0.271, words 0.353, 0.6 s/page; quiz 0/30
  traced, 0 wrong, mean 0.2 readable choices, WER 0.627.
- server: 0.287 / 0.267, words 0.427, 16.6 s/page; quiz 0/30, 0 wrong,
  1.0 choices, WER 0.528.
- trocr: 0.344 / 0.265, words 0.571, 6.4 s/page; quiz 0/30, 0 wrong,
  0.4 choices, WER 0.633. On collage pages (a different writer for each
  word) TrOCR writes fluent invented text and flags those lines uncertain.
Logs: .venv/e17.log, .venv/e17-trocr.log, outputs/e17 (ignored).

Paused at the owner's request during the E16 TrOCR rerun (149/172 photos
read; stopped). outputs/e16 is partial; outputs/e16_mobile is the complete
old-reader run. Remaining steps are listed in HANDOFF.md.

## 17 December 2026 · Paper import from PDF, Word and photos (Claude) · ON HOLD

Owner asked for PDF, Word and image question papers, then put it on hold.
Done: common/paper_import.py (self-check passes) and POST /api/paper/extract.
Not done: security route list (its test fails until updated), Prepare.jsx
draft editor, tests, docs. Exact checkpoint and steps: HANDOFF.md step 5.

## 17 December 2026 · Paper import finished, TrOCR checks, commit and push (Claude)

Resumed the on-hold paper import: security route list, Prepare.jsx draft
editor, tests/test_paper_import.py (3/3), browser test section for a PDF
paper. First browser rerun with TrOCR timed out at the 3-page handwritten
case (~15 s a dense page + ~16 s first load in WSL); raised the test's
handwriting timeouts, then it passed end to end (West, 31/32 choices).
Full pytest 109 passed (.venv/claude-suite2.log). Desktop self-test passed.
Owner asked to commit to github.com/BahalShaurya/Leaktrace: committed on
upgrade/secure-layered and pushed that branch only; main not touched.

## 17 December 2026 · Paper import hardening (Claude)

An automated security review of d46e41b flagged three denial-of-service
paths in common/paper_import.py. Fixed: scanned PDF pages render at most
12 million pixels (dpi lowered for oversized pages) and Tesseract has a
60 s limit per page; document.xml must be UTF-8 and the DTD/entity check
runs on the same decoded text that is parsed; join() is linear and a paper
is capped at 5,000 lines. A follow-up review noted the 1 dpi floor could
still exceed the budget on a giant page: pages with an invalid size, or that
would need under 100 dpi to fit 12 MP (over ~34 x 34 inches), are now
refused. Tests cover a UTF-16 hidden DTD, a 30-inch page within budget, a
200-inch page refused and the line cap. test_paper_import + test_security: 47 passed.

## 17 December 2026 · E16 full rerun on TrOCR (Claude)

E16 full rerun on TrOCR (all 172 GNHK test photos; outputs/e16, old reader in
outputs/e16_mobile):

| | Old PP-OCRv5 mobile | TrOCR |
| --- | --- | --- |
| Words recovered (page) | 40.9% | 58.8% |
| Single words exact (first 16 per page) | 38.0% | 45.4% |
| Character error, mean / median | 38.4% / 30.4% | 44.1% / 32.6% |
| Pages with inserted text (CER > 100%) | 7 | 17 |
| Collage quiz pages traced | 0/30, 0 wrong | 0/30, 0 wrong |

TrOCR gets more words right on 137 of 172 pages (fewer on 31). Its
character error is higher because when it is wrong it writes fluent wrong
words, and on 17 pages it invented extra lines. For LeakTrace, which matches
whole phrases, words right matters most, so TrOCR stays the default when
installed; reviewers must delete invented lines (they are usually flagged
uncertain). The single-word metric uses the first 16 words of each page
because TrOCR on every crop costs ~100 s a page.

## 18 December 2026 · Handwriting tracing experiments, E18 (Claude)

Goal: make raw handwriting readings trace without retyping. Two ideas tried.

1. Snapping misread words to the nearest word on the paper (difflib, with a
   margin between the two closest words). Removed: on the 30 E16 collage
   pages it raised readable wording choices from 12 to 14 in total. TrOCR
   does not misspell, it writes fluent wrong words ("two sources of chief
   officers"), so nothing is close enough to snap. Before removing it, E9,
   E11, E13 and E14 gave identical results with it on and off, and pytest
   passed 124.

2. Paper-guided reading (eval/e18_guided.py, experiment only, NOT in the
   app). Each detected line is free-read, the closest question spans are
   shortlisted, and TrOCR scores log P(span | line image) for every version
   of those spans (teacher forcing, case-blind: "name" and "Name" both
   scored, best kept). A version counts only if it beats the other versions
   of the same span by a margin. The text then goes through the unchanged
   classroom tracer. 10 collage quiz pages + 10 real GNHK pages that are not
   the quiz (outputs/e18):

   | Margin (nats) | give/state choice right / wrong | first-word choice right / wrong | Quiz traced | Non-quiz falsely traced |
   | --- | --- | --- | --- | --- |
   | 1 | 74 / 2 | 4 / 8 | 0/10 | 0/10 |
   | 4 | 72 / 0 | 4 / 5 | 0/10 | 0/10 |
   | 4, span widened a word | 75 / 1 | 8 / 21 | 0/10 | 0/10 |

   Free reading gave 0 to 2 choices a page; guided reading gives about 8 to
   9, and the mid-sentence give/state choice is essentially always right.
   The first-word choice (Name/List) is at chance or worse, even scored
   case-blind and with the span widened, though the word is inside the line
   crop. Summed scores also favour the span without the first word. Half
   the classroom exercise's 20 choices are first words, so no page reaches
   the tracer's threshold. Nothing false was traced.

   Cost: 5 to 10 minutes a page on this laptop (every candidate re-runs the
   decoder's image attention). Too slow for the app as written.
   Needs merges.txt from the pinned TrOCR revision (not fetched by
   get_handwriting_model.py; sha256 1ce1664773c50f3e0cc8842619a93edc4624525b728b188a9e0be33b7726adc5),
   kept in ../datasets/candidates/trocr_merges.
   Run: `PYTHONPATH=. .venv/Scripts/python.exe -X utf8 eval/e18_guided.py <gnhk> <merges.txt> quiz|gnhk [pages]`,
   then `... summary`.

Other changes: decode/handwriting.py row_crop() factored out of transcribe()
(same behaviour); E16 Part B rows now store the transcript (text field) so
tracing rules can be retried offline.

Open decision for the owner: move the classroom exercise's wording choices
off the first word (mid-sentence choices read reliably), rerun E18, and only
then wire guided reading into the app and make it fast.

## 18 December 2026 · Teacher demo tab removed (Claude)

- Owner request: remove the Teacher demo tab from the application.
- Removed web/src/Classroom.jsx, the TABS entry and import in App.jsx, the
  first-account hint's mention of it, and the .classroom/.quiz CSS rules.
- scripts/smoke_web.py: teacher section and the now-unused handwritten()
  helper and imports removed. desktop/main.cjs --self-test clicks Past
  results instead of drawing a quiz.
- Kept: common/classroom.py, api/classroom.py (/api/classroom/*), and
  tests/test_classroom.py; the E15–E18 handwriting experiments use them.
- Checks: `npm run build` in web OK; smoke_web.py passed against
  scripts.smoke_server; desktop rebuilt with the installed Electron runtime
  and --self-test passed.
- On hold by the owner: moving the wording choices off the first word.

## 18 December 2026 · Codex E19 handwriting verification

Read Claude's revised HANDOFF.md at 0f6f34a and preserved the local edits.
Used the installed checksum-verified TrOCR and compared it with PP-OCRv5.
Added eval/e19_handwriting_check.py and eval/e19_case.py. Reproduction
commands, timing and caveats are in [HANDWRITING_TEST.md](HANDWRITING_TEST.md).

The regular WSL API returned West for an uncorrected four-page synthetic
exam, 31 of 33 wording choices readable and all 31 agreeing. The exact
reference recovered 33. Paired font simulations traced 20/20 with TrOCR
and 17/20 with mobile. Both withheld all four controls. Two saved E16
composite pages yielded no readable choices when re-run. Re-scored all
30 archived TrOCR collage transcripts and checked the 172-page GNHK
summaries. No fresh human trials or changes to scoring, app or layout.
Leave E18 and placement of choices on hold. No commit, push or PR.

## 18 December 2026 · E20 paper-guided OCR

Continuing from E19 on upgrade/handwriting-followups. The owner asked for
recognition guided by the original exam without erasing grammar marks.
Compare all approved readings equally, protect explicit wording evidence,
keep the raw reading available, and test against controls and fresh mock
collages. Keep centre keys and scoring out of recognition. Leave the
Teacher tab removed, and preserve existing scoring rules and concurrent
edits outside the OCR work.

Implemented paired row reads in decode/handwriting.py and conservative
reference alignment in decode/guided.py. The API verifies archive access
before constructing the guide. Investigate and Handwriting show the
original OCR and proposed changes with a review gate, retry and restore.
The browser sends only reviewed text to the existing decoder.
No weights, wording generation, scoring, or centre assignments changed.
E18 and the position of the first-word choices remain on hold.

[Reproduction and measurements](PAPER_GUIDED_OCR.md) cover the regular
case (eval/e19_case.py --guided) and synthetic quiz and collage pairs
(eval/e20_guided.py). The regular case retained 31 correct choices out
of 33 and traced West. Mobile improved from 17/20 to 20/20 on simulated
quiz pages, with TrOCR at 20/20. Neither reader named a centre on the
four controls. Ten harder synthetic collages remained inconclusive even
after word error declined from 66.18% to 53.66%. Next, test short word
regions on fresh mock collages without guessing instructions.

Built web/dist. The full browser smoke test traced West through the
handwriting form with 30/32 readable choices on a separate opt-out case.
scripts/smoke_guided.py used a fixed response to check review, editing,
switching modes and restoring OCR. Both passed. Stopped the disposable
server. Full pytest passed 129 tests in 336.91 seconds. The follow-up
five-test guide run included one test added after full-suite collection.
The existing desktop passed its isolated self-test with the rebuilt web app.
No repackaging. The concurrent paper/ work at 4935a32 and local paper
outputs were left alone.

## 18 December 2026 · GitHub handoff

The owner requested a push after testing. E19 and E20 share one commit
on upgrade/handwriting-followups for existing pull request #2. The commit
excludes local paper exports, datasets, OCR outputs and model weights.
Merge remains a separate decision.

## 18 December 2026 · Handwriting and usability review

Reviewed 2677723 and replayed the saved E20 OCR rows for ten composite
mock pages. Guidance aligned 624/1,230 words. Removing only the opening
instruction from otherwise perfect quiz text left 91.9% of words intact
and just 10/20 readable choices per copy. All ten remained inconclusive.
See [the roadmap](HANDWRITING_ROADMAP.md) for metrics, UI changes and
the next experiment. Planning only. No changes to the app or thresholds.

## 18 December 2026 · Rewritten-copy question and saved backlog

Saved the full follow-up list, including fragment labels, in the
[roadmap](HANDWRITING_ROADMAP.md). Ran 70 synthetic text checks through
the classroom matcher across ten centres. With two questions rewritten,
all ten still traced. With three rewritten, all ten were inconclusive.
Changing one instruction to its opposite approved form also withheld all
ten. The roadmap records the inputs, limits and proposed separate outcomes
for exam similarity and source evidence. No app change, commit or push.

## 22 December 2026 · Five quick fixes (Claude)

Owner approved: correct the IEEE paper, fix two-page table import, warn on a
wrong key, default to both layers, update the README. Details are in HANDOFF.md.

- Reran E9, E13 and E14 on current code. E9: verbatim, reflowed, shuffled and
  random-24 200/200 correct; three choices reversed 0/200 (the paper had 199,
  from before the full-agreement rule); all other rows withheld. E13 seeds
  50-99: every tenth question swapped gave 10/100 single leads, all with
  identical wording. E5 attack trials: no accepted wrong centre.
- Table import: a second page restarted at Q1, so split() kept one page's
  questions. ocr() now carries the count of table questions between pages.
  Exact heading matching also lost whole tables when OCR read "Quest" or
  "Pant - A"; heading() accepts near spellings. Two new tests; the first
  fails on the old importer.
- Known gap: numbered papers without ruled tables that restart at 1 in Part B
  still put Part A into the instructions (split() keeps one numbered run).
- Checks: 140 tests in parallel groups, smoke_web.py, smoke_guided.py,
  desktop --self-test. Nothing committed.

## 22 December 2026 · Rewritten copies, question order, unclear handwriting, theme (Claude)

Owner chose the order of work and approved a different question order per centre.

- E21, E22, E23 results and limits: REWRITTEN_COPIES.md. E22 on real GNHK photos: strong reader on unclear lines only
  took words right from 55.3% to 62.4% on 19 pages, 16 better, 0 worse (all lines: 70.4%, 15 better, 4 worse).
  Contrast and size variants for the quick reader did not help on 86 pages, so they were not built.
  Blur warning: 0/25 focused pages, 22/25 at a blur of 6% of the line height.
- First photo version kept only centres whose order fitted, and lost 1 of 6 photos to a misread edge question and 5 of
  6 four-line crops at 200 centres. It now ranks centres by neighbouring questions instead of ruling any out.
- Guessed matches count for the order only when the clear ones are too few; otherwise they appear as a review note.
- Part A / Part B in numbered papers are now separate parts, which closes the known gap from the quick fixes.
- Nothing committed.

## 23 December 2026 · E24 stronger handwriting readers, on Kaggle (Claude)

Owner asked for 90% of words right on real handwriting. A first try on the laptop's GPU shut the laptop down, so
`eval/e24_vision_kaggle.py` ran on Kaggle in a private notebook. 58 GNHK photos, same word scoring as E22.

| Reader | Words right, 19 photos | Words right, 58 photos | Photos at 90%+ | Kaggle GPU, s/page |
| --- | ---: | ---: | ---: | ---: |
| TrOCR, every line (saved E16 run) | 69.2% | 59.7% | 8/58 | |
| PaddleOCR-VL 1.6 | 89.9% | 87.3% | 28/58 | 27 |
| Qwen3-VL 4B | 92.7% | 91.3% | 40/58 | 13 |
| Qwen3-VL 8B (4-bit) | 92.8% | 91.6% | 38/58 | 15 |
| Qwen3.5 4B | 93.2% | 92.2% | 43/58 | 10 |

- Chandra OCR 2 did not run (missing pypdfium2 in the notebook), so it has no score.
- Extra words are mostly printed text on the photo, which GNHK labels separately. Word order is not scored here;
  median word error with those extras counted is 10.7% for Qwen3.5 4B.
- The models quietly correct some spelling ("perrforms" to "performs") and misread digits in phone numbers.
- GNHK is public, so the models may have seen it. Not tested: exam copies, wording choices, tracing, Q4 files, laptop speed.
- Nothing in the app changed. Page texts: `outputs/e24` (ignored by git).

## 23 December 2026 · E24 part 2, compressed Qwen3.5 4B on a processor only (Claude)

4-bit file (2.7 GB) plus image part (0.7 GB), llama.cpp b13638, Kaggle CPU notebooks: 4 virtual cores at 2.2 GHz.
Scripts: `eval/e24_cpu_kaggle.py`, `eval/e24_score.py`.

| Input | Words right | Median time |
| --- | ---: | ---: |
| 19 GNHK photos, long side 1280 px | 93.5% (full-size model: 93.2%) | 175 s |
| 5 of them at 1024 px | 93.3% | 116 s |
| the same 5 at 1280 px | 93.3% | 167 s |
| the same 5 at 1800 px | 94.7% | 437 s |

- The ten E20 quiz collages: **10/10 traced, 0 wrong centres**, 18 to 20 of 20 choices read, none read wrong, word error 0.8
  to 2.4%, about 7 minutes a page at 1600 px. E20 on the same pages: 0/10. No paper guidance was used.
  Both controls withheld: the unissued original and the mix of two copies.
- It can still swap a plausible word: "metals used in buildings" was read as "bridges". Review stays necessary.
- The quiz has simple, predictable sentences and words cut from public GNHK photos. It is not one person's exam copy.
- Peak memory 6.6 to 7.1 GB. Laptop speed and stability not measured. Nothing in the app changed.

## 23 December 2026 · Best-quality handwriting reader in the app (Claude)

Owner approved a processor-only test on the laptop; it ran well, so the reader was added as an option.

- **Laptop test**, native Windows, 6 threads: 5 GNHK photos 26 to 36 s each, 93.3% of words; quiz pages 48 to 49 s. No crash.
- **In the app** (`decode/vision.py`, mode `best`, button "Best-quality read"): quiz pages 67 to 93 s inside WSL. All ten E20
  copies traced, 0 wrong centres, the unissued original and the mixed copy withheld. Photos are read at 1280 px.
- The model starts for one page and is then stopped, checks for 8 GB of free memory, uses a processor-only build and
  dies with LeakTrace. Lines are marked unsure when any word piece had less than .80 probability: over 12 quiz pages that
  marked 21 of 24 wrong lines and 36 of 96 right ones. The level was picked on 3 of those pages.
- Two traps: Linux reads /mnt/d at 12 MB/s, so under WSL the files live in `~/.leaktrace-models/best`; and leaktrace.sh's
  `OMP_THREAD_LIMIT=1` made a page take 322 s until the child stopped inheriting it.
- TrOCR had the same slow-drive problem: the automatic second look waited on a cold D: drive and failed `smoke_web`. It now
  also loads from `~/.leaktrace-models` when a copy is there (9 s on this laptop). The copy inside the project still works.
- `smoke_guided` stopped once after sign-in, straight after `smoke_web`. It passed the other four runs, including the same
  order again, so the cause is unknown.
- Checks: 153 tests in parallel groups (the handwriting, classroom and security groups again after the TrOCR change), `tests/test_vision.py` with a stand-in model, `smoke_guided --best` with the real one,
  `smoke_web`. Browser tests take `SMOKE_PORT` because another program of the owner uses 8127.
- Nothing committed.

Later that day the owner asked for everything to be committed and pushed to `upgrade/handwriting-followups` (pull request 2): this
work, the 22 December work and Codex's 18 December handwriting update.

## 23 December 2026 · After the push: security review and a failed GitHub check (Claude)

- **Security review of d4dcaec, all three confirmed and fixed:** text such as 200,000 `[` took time with the square of its length
  (`common/rewrite.py`); a long thin photo was enlarged without limit (a 100 x 20,000 image took 19.5 s, 20 x 200,000 crashed OpenCV);
  each table cell had its own 60 s OCR limit. Now: linear patterns, transcripts up to 200 KB, pages up to 15:1, 120 s per page
  and 600 s per PDF.
- **GitHub's Python check failed** (152 passed, 1 failed): the two-page table import returned 6 of 8 questions there and all 8 here.
  Not reproduced on this laptop; same library versions and Tesseract language files of the same package.
- While looking, two ways to lose a question silently were found and fixed: a missed rule joined "Part - B" to the question below it,
  and two-word questions such as "Define osmosis." were skipped. A row that reads as nearly nothing is read again at another size.
  The test now prints every question it got. GitHub passed after the next push (156 passed on 7ee1cbb).

## 23 December 2026 · New interface (Claude)

The owner asked for a more professional, finished look, for exam office staff first. Eight looks and three layouts were drawn as
pictures; the owner chose Typesetter's Proof with the answer on top, then asked for dark mode, accents and a theme list.

- Built: home screen, Prepare in four steps, full-page results with a real measured line, addresses for past results, Settings.
- The enlarged line uses the shifts the decoder already measured. On a mock photo they were 0.30 to 0.42 pt where 0.30 was set.
- Every theme with every accent, plus yellow, black, white and grey as own colours (312 pairs), keeps text at 4.5:1 or better.
- Tried a 70-character centre name, 22 px text and widths from 375 to 1180 px: nothing runs off the page.
- Test changes: `smoke_web.py` follows the new steps with the same checks and adds going back, themes and the measured line.
  The desktop self-test also checks that the chosen look is saved.
- Checks: 156 Python tests in three groups, both browser tests, desktop self-test. Mock data only.
- Committed and pushed to `upgrade/handwriting-followups` (pull request 2) on the owner's request.

## 23 December 2026 · Merge, and the IEEE paper updated (Claude)

- Pull request 2 merged into main (`92b78cb`) at the owner's request. GitHub's tests on main passed.
- The owner then asked for the postponed paper update. New branch `paper/question-order`.
- **E25** (`eval/e25_order.py`): nobody had measured rewritten paper in, centre out. All 40 questions rewritten: 200/200; 12 of 40: 196/200;
  8 of 40 withheld by design; no wrong centre in 2,600 trials. **E23** repeated with 20 photos per setting instead of 5.
- Paper: question-order channel, content matching, Table III, photos of shuffled copies, the Qwen3.5 reader (E24), new limits,
  Figure 1 labels, one reference (citation text from the model's own page). Claims that were no longer true were corrected: "full
  rewrites defeat both channels", "out of scope: an adversary who rewrites every question", handwriting never traced.
- The rewrites were not written independently of the matcher; the paper says so. Mock data and simulated photos only.
- Committed and pushed on `paper/question-order` at the owner's request; no pull request yet.
