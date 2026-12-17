# Classroom and desktop | In-progress engineering notes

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
| UI | web/src/Classroom.jsx and Handwriting.jsx and new CSS are written. App.jsx still lacks the tab and first-account UI. Investigate.jsx still lacks the handwriting mode. No production web build or browser test has yet exercised those new components. |
| Desktop | desktop/main.cjs, package.cjs, package.json and scripts/desktop.py exist. The local ignored desktop/dist/LeakTrace.exe passed a hidden test with temporary data. It needs this checkout, built web/dist and working WSL. It is not a standalone installer. |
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
