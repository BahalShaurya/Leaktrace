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
