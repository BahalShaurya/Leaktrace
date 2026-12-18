# Classroom and desktop | Engineering notes
> **18 December 2026 · Teacher demo tab removed** from the web and desktop app at the
> owner's request. The classroom exercise and its /api/classroom routes stay in the
> backend (tests and the E15–E18 handwriting experiments use them).

Read [HANDOFF.md](../HANDOFF.md) first. This checkpoint follows eb4d945.
The normal app is a React web client served by FastAPI in Ubuntu 24.04
under WSL on this Windows machine. The desktop shell starts the same
Python engine privately. The earlier browser workflow stays available.

## What exists on disk

| Area | Implementation and state |
| --- | --- |
| Mixed copies | common/mixture.py groups both readings in one question. A candidate has to match the whole observed question to explain it. common/wording.py withholds a multi-centre wording lead if any readable vote disagrees. api/layers.py vetoes even one contradictory duplicate. Result.jsx and api/report.py show review question numbers where available. |
| Handwriting | decode/handwriting.py loads local English PP-OCRv5 detection and recognition models through ONNX Runtime. It finds lines, corrects their angle, reads them and marks uncertain lines. Model hashes and Apache licence are included under models/handwriting. No network at inference time. |
| Classroom | common/classroom.py has ten English questions with two instruction choices each. api/classroom.py generates ten anonymous one-page image PDFs, a blind random draw and a separate reveal. It uses a fixed public mock key and no real cases. |
| UI | App.jsx registers the Teacher demo tab (investigator role) and shows a first-account form when /api/health reports setup=true. Investigate.jsx has a Printed/Handwritten switch for wording cases; Handwriting.jsx reads several pages in order and joins them. Handwritten mode sends only the reviewed text, never the photo, so it is excluded from spacing analysis. Analyse is disabled while OCR runs. |
| Desktop | desktop/main.cjs, package.cjs, package.json, package-lock.json (Electron 43.3.0) and scripts/desktop.py. start-desktop.bat builds web, installs Electron with npm ci on first run, assembles desktop/dist/LeakTrace.exe and opens it. Needs this checkout, built web/dist and WSL. Not a standalone installer. |
| Verification | tests/test_classroom.py, tests/test_security.py, eval/e14_sparse.py and eval/e15_handwriting.py. Local ignored logs are under .venv and outputs/e14 and outputs/e15. |

### API contracts

All classroom and handwriting calls require an investigator session. Use
call and form from web/src/api.js. The current React activity expects these
interfaces.

- POST /api/classroom/draw returns questions, nonce and ticket. No centre
  name. The ticket is bound to the draw and expires on server restart.
- GET /api/classroom/pack downloads ten PDFs named by centre. Printed
  pages have no centre name. Teachers keep the filename mapping privately.
- POST /api/handwriting takes one photo field. It returns lines with text
  and uncertain flags. The audit records a hash and line count. The
  reader gets no list of answers or centres.
- POST /api/classroom/trace takes only text. Do not pass the draw,
  nonce, ticket, filenames, centre ID or expected questions to the reader.
  It returns centre or null, observed, available, conflicts and reason.
  The twenty-choice exercise needs at least fifteen readable choices
  and must pass the existing score, balance and ambiguity rules.
- POST /api/classroom/reveal takes nonce and proof, where proof is the
  ticket. This returns the actual draw so the teacher can compare.
- In the normal workflow, Handwriting accepts value, change(text),
  onBusy(boolean), and an optional onRead(text). Keep the operator in
  control of the reviewed transcript. Use the existing authenticated
  /api/decode route for ordinary cases. Never use the public classroom
  key for real case data. Handwriting loses the original printed spacing.
- Desktop uses an isolated Electron session and a per-launch header.
  The backend binds a random loopback port and exits on stdin close.
  Only the private wrapper exposes first-account creation. It returns
  the same session cookie and user object as normal login. The browser's
  existing account setup remains scripts/start.sh.

## Verification record

The initial combined pytest run returned 104 passes and two failures.
The new classroom test accidentally flipped two edits while testing
a single substitution. The route inventory test also assumed that every
FastAPI route has a path, including the included router. Fixed both
tests, including explicit access checks for the new routes. The focused
rerun passed 46/46. The complete suite still needs a fresh run on the
final integrated code. Logs are .venv/class-suite.log and .venv/class-fixes.log.

E14 used two mock papers, eight centres and 1,800 simulated transcripts.
For the same 100 every-tenth-question trials as the previous comparison,
single leads fell from 38 to 10. Those ten swaps left identical wording.
On 100 fresh trials, 95 changed the wording and all 95 were withheld.
The other five were textually identical. All 100 fresh clean copies and
all 100 fresh copies missing a question matched correctly. All 100 fresh
trials with one deliberately visible substitution withheld attribution.
A single OCR mistake can now trigger review. Abstention alone does not
prove a mixture or identify contributors. E14 logs are .venv/e14-final.log
and outputs/e14/trials.jsonl.

E15 matched 30/30 simulated pages using Ink Free, Segoe Script and Comic
Sans with rotation, position variation and JPEG compression. These are
computer fonts. Human handwriting, lighting and camera photos are untested.
Do not advertise a human handwriting accuracy rate. The separate API test
draws one centre, OCRs a different mock PDF and checks that the result
follows the pixels. The hidden Electron test passed isolation, account
setup, blocking repeat setup, session cookie and drawing questions over
the API. It did not click through the new React screens.

### Claude verification · 17 December 2026

- Production web build passed. scripts/smoke_web.py (extended) passed on
  the mock server: the earlier flow plus a three-page handwritten-mode
  trace of a prepared English case (West, 32/32 choices, adjusted p
  6.98e-10, no photo tab), Teacher demo pack (10 image-only PDFs), a draw,
  an Ink Free synthetic handwriting photo traced to the drawn centre and
  revealed as Match, a truncated correction giving Inconclusive, Draw
  again clearing the transcript, and printed Centre 07 tracing to Centre
  07 regardless of the draw. Widths 375 px and 1280 px had no overflow.
- The ordinary-case handwritten check used printed page images through
  the handwriting reader, not handwriting fonts.
- API probes: blank and black photos return no lines; a non-image returns
  400; a forged reveal returns 400. All 90 ordered 5+5 mixes of two
  classroom centres are withheld.
- Electron --self-test now drives the React screens: first-account form,
  short-password block, account creation and cookie, Teacher demo draw,
  409 on repeat setup, sign out to the normal login. Exit code 0. No
  scripts.desktop process remained in WSL afterwards.
- Full suite, E14 and E15 reruns: see the WORKLOG entry for this date.
- E16 · real human handwriting (GNHK, CC BY 4.0, 172 real camera photos
  from writers around the world). Reader alone: mean character error 38%
  (median 30%), 41% of words recovered, 36% of isolated word crops exact.
  Quiz pages rebuilt from real handwritten word crops (50 of 54 words real,
  4 absent from GNHK drawn in a font), 3 writer mixes x 10 centres: raw OCR
  traced 0/30, wrongly named 0/30, withheld 30/30, 63% word error. So with
  real handwriting the reviewed transcript does the work: expect to retype
  most words. The withholding rule held (no false centre). E15's 30/30 used
  computer fonts and overstates real performance.
  Run: `python -m eval.e16_real_handwriting <gnhk folder> [--tracing-only]`.
- E16 full rerun on TrOCR (all 172 GNHK test photos; outputs/e16, old reader in
  outputs/e16_mobile):
  
  | | Old PP-OCRv5 mobile | TrOCR |
  | --- | --- | --- |
  | Words recovered (page) | 40.9% | 58.8% |
  | Single words exact (first 16 per page) | 38.0% | 45.4% |
  | Character error, mean / median | 38.4% / 30.4% | 44.1% / 32.6% |
  | Pages with inserted text (CER > 100%) | 7 | 17 |
  | Collage quiz pages traced | 0/30, 0 wrong | 0/30, 0 wrong |
- E18 · paper-guided reading (experiment, not in the app): TrOCR scores the
  known versions of each line instead of free-reading. On 10 collage quiz
  pages the mid-sentence give/state choice was 72 right, 0 wrong; the
  first-word Name/List choice was at chance. Quiz pages traced 0/10; real
  non-quiz pages falsely traced 0/10. See WORKLOG 18 December.
  
  TrOCR gets more words right on 137 of 172 pages (fewer on 31). Its
  character error is higher because when it is wrong it writes fluent wrong
  words, and on 17 pages it invented extra lines. For LeakTrace, which matches
  whole phrases, words right matters most, so TrOCR stays the default when
  installed; reviewers must delete invented lines (they are usually flagged
  uncertain). The single-word metric uses the first 16 words of each page
  because TrOCR on every crop costs ~100 s a page.
  GNHK is not redistributed; it was downloaded to ../datasets/gnhk.

## Commands from the project root in PowerShell

~~~powershell
Set-Location -LiteralPath 'D:\gpt doing stuff\Leaktrace'
git status -sb
git log -3 --oneline
npm.cmd run build --prefix web
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m pytest -q --tb=short
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m eval.e14_sparse
.venv\Scripts\python.exe -X utf8 -m eval.e15_handwriting C:/Windows/Fonts/Inkfree.ttf C:/Windows/Fonts/segoesc.ttf C:/Windows/Fonts/comic.ttf
~~~

Use the existing virtual environments. The Linux one has native libraries,
Tesseract and fonts plus ONNX Runtime 1.32.0. A fresh environment needs
requirements.txt and the Linux dependencies listed in README.md. Run the
web smoke server in one terminal and the Playwright test from a second.

~~~powershell
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m scripts.smoke_server
python scripts/smoke_web.py
~~~

Extend scripts/smoke_web.py or add a separate browser check. The mock server
uses temporary accounts and case files. Stop it after the test. Do not use
real login data. To make a teacher pack without signing in to a live server,
run the following inside Ubuntu from the project root.

~~~bash
bash scripts/env.sh python -c 'from api.classroom import pack; from pathlib import Path; Path("../output/LeakTrace-10-papers.zip").write_bytes(pack())'
~~~

The current local desktop distribution was assembled using the already
installed Electron 43.3.0 runtime from Studio in read-only fashion. Do
not change Studio. A clean build should install the pinned dependency in
desktop and generate a lockfile.

~~~powershell
npm.cmd install --prefix desktop --no-audit --no-fund
npm.cmd run build --prefix desktop
# Local alternative using the installed runtime
node desktop/package.cjs ../Studio/node_modules/electron/dist
$proc = Start-Process -FilePath '.\desktop\dist\LeakTrace.exe' -ArgumentList '--self-test' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput .venv/desktop-test.log -RedirectStandardError .venv/desktop-err.log
$proc.ExitCode
Get-Content .venv/desktop-test.log
~~~

The desktop root is resolved relative to desktop/dist/resources. Keep the
folder structure intact. The --self-test switch uses disposable case and
user paths. Verify setup UI in an equally isolated run, including sign out,
second launch, case selection and download behaviour. Keep sandboxing,
context isolation and navigation restrictions. Check small-screen layout,
edits after reveal, stale upload results, uncertain lines and blank photos.
Use fresh release filenames to preserve the earlier integrated and advanced
snapshots. Keep installed dependencies, test credentials, secrets, raw photos
and generated private cases out of all source bundles.
