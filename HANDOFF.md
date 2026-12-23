# LeakTrace handoff | Start here, Claude or Codex

Last updated 23 December 2026 by Claude. History lives in
[docs/WORKLOG.md](docs/WORKLOG.md); this file is only the current state.

## Latest work · New interface (23 December)

The owner chose the "Typesetter's Proof" look, layout B, and asked for dark mode, accents and a theme list. Built in `web/src/`:

- Home screen; Prepare copies in four steps; a result fills its own page; past results have addresses (`#hist/<id>`), so Back works.
- **The line that shows it best:** `clearest_line()` in `decode/overlay.py` returns the measured line that fits the named centre best
  (`photos[i].line`). It is an illustration and decides nothing. Tracing rules and limits are unchanged.
- **Settings:** light, dark or system; 10 light and 14 dark themes with search; accents or your own colour; font; text size.
  A theme is three colours in `themes.js`; the rest is mixed and kept at 4.5:1 contrast (`themes.test.mjs`, runs before each build).
- The look is saved in a cookie because the desktop app uses a new port each start. `desktop/main.cjs` keeps it in
  `userData/appearance`; the window's other storage is still memory-only.
- Font: Hanken Grotesk (OFL), bundled by npm. Nothing loads from the internet.
- Design pictures and the picker page are in `.impeccable/` (ignored by git). Product facts are in `PRODUCT.md`.
- Checks: 156 Python tests, `smoke_web`, `smoke_guided`, desktop `--self-test` with the pinned Electron.

## Paper-guided handwriting

See [E20 results and reproduction](docs/PAPER_GUIDED_OCR.md). The English
handwriting workflow now uses the selected exam's shared wording, shows
each suggested change and requires review of changed transcripts.
In Trace a leak enter the key before uploading. The guide sees neither
the key nor a centre assignment. Existing attribution rules are untouched.

See the [handwriting and UI roadmap](docs/HANDWRITING_ROADMAP.md) for
the follow-up diagnosis at 2677723. The 80–90% target is proposed.
No recognition or interface changes were made during this review.
The roadmap also saves all six proposed phases, clearer fragment labels
and the [rewrite test](docs/HANDWRITING_ROADMAP.md#when-someone-rewrites-a-leaked-paper).
Keep exam similarity separate from centre attribution and exam validity.

## Where things stand

- **Repo:** https://github.com/BahalShaurya/Leaktrace (teammate BahalShaurya
  owns it; Abijith is the project owner here).
- **Branch:** `upgrade/handwriting-followups`, cut from GitHub main `42391c1`
  (the teammate's merge of all the layered, paper-import, TrOCR and desktop
  work). This branch includes the E19 baseline and E20 guided reader.
  The separate IEEE paper commit is 4935a32. Local paper exports are excluded.
- **Pull request [#2](https://github.com/BahalShaurya/Leaktrace/pull/2)**
  into main was open when the owner requested the E19 and E20 push.
  The request covers this branch only. Leave merging to the owner or teammate.
- **Closed / obsolete:** pull request #1 and the branches
  `upgrade/secure-layered`, `upgrade/secure-layered-pr`,
  `upgrade/layered-watermarks`. Do not continue on them.
- **E20 checks (18 Dec)** · Full pytest run passed 129 tests. A fifth
  guide test was added after collection and all five passed separately.
  Web build, both browser smoke tests and desktop `--self-test` passed.
- **Pushed after E20 (Claude, 18 Dec):** `e791d37` default admin / 1234
  when no account exists; `2677723` localhost-only Host names (DNS
  rebinding guard); `34570b0` env.sh honours `LEAKTRACE_VENV` from the
  local environment file (fast start-up, see below). Full pytest then:
  132 passed. The IEEE paper is in `paper/` (`main.tex`, figures,
  `LeakTrace_IEEE_paper_final.pdf`, A4, 5 pages, six authors incl. mentors
  K. Gajalakshmi and Ramaa A). `paper/main.pdf`, the old
  `LeakTrace_IEEE_paper.pdf` and the Overleaf zip are local duplicates.
- **Rewritten copies (Claude, 22 Dec; owner approved shuffling):** see
  [docs/REWRITTEN_COPIES.md](docs/REWRITTEN_COPIES.md). `common/rewrite.py` matches rewritten questions,
  `common/order.py` is the question-order mark, `api/layers.py` `ordered()` traces shuffled cases, and
  `meta["order"]` holds the sections. Prepare copies shuffles by default; the API default is off. Importer,
  .txt and JSON papers keep Part A / Part B. This also fixed Part A questions landing in the instructions.
  Handwriting: `read_oriented(mode="unclear")` re-reads unclear lines with TrOCR, `blurred()` warns about
  focus. The IEEE paper does not describe question order yet.
- **Quick fixes (Claude, 22 Dec):**
  - IEEE paper corrected: the wording rule is full agreement, not 90%
    (Table II: three choices reversed is 0/200 correct on current code);
    handwriting tracing was on 30 rebuilt pages, not 172 photos; sparse
    mixtures can go unnoticed (10/100). All 21 references checked. PDF rebuilt.
  - Table-paper import (`common/paper_import.py`): cleans photos, reads
    ruled question tables row by row with marks, continues over pages and
    tolerates misread headings. A POME CIE-1 phone photo went from 57% to
    98.7% of words, 10/10 questions.
  - `/api/decode` checks the key whenever no centre is named and says "Key
    check failed" (`issued_mismatch`), instead of "Not enough evidence".
  - Prepare copies starts on Spacing + automatic wording. The API default is
    still spacing only. README covers admin / 1234 and these changes.
  - Checks: 140 tests, both browser smoke tests, desktop --self-test;
    `desktop/dist` rebuilt.
- **By Codex (18 Dec):** quick and thorough reading,
  automatic page rotation, a stop button and Analyse hints. Tests pass, but it
  has no worklog entry. Files: api/main.py, decode/handwriting.py, eval/e19_case.py,
  web/src/FilePick.jsx, Handwriting.jsx, Investigate.jsx, styles.css,
  tests/test_handwriting_speed.py, scripts/smoke_guided.py, docs/WORKLOG.md
  and docs/HANDWRITING_ROADMAP.md.

## Owner's standing rules

- Synthetic / mock data only. No real-world, printer, phone or human trials.
- Everything free and local. No paid services, no uploading papers anywhere.
- Commit, push or open pull requests only when the owner asks.
- Never commit secrets, accounts, cases, `.venv`, `node_modules`, or the
  TrOCR model files (2.2 GB, gitignored).
- Keep this file and docs/WORKLOG.md current at every stopping point.
- Changes to false-match rules (fuzzy matching, thresholds) are the
  owner's decision; propose, don't just ship.

## What the app does

LeakTrace gives every exam centre a slightly different copy of the same
paper, then traces a leaked copy back to the centre it came from.
A match identifies a copy; it never proves who leaked it.

Tabs (web app and the Windows desktop window are the same React UI):

1. **Prepare copies** (preparer role). Upload the paper as PDF, Word
   (.docx), scan/photo, plain text or LeakTrace JSON, plus a centre list.
   Imported papers become an editable draft that must be ticked
   "I checked". Watermark layers:
   - *Spacing:* keyed word-spacing shifts, decided by family-wise p < alpha.
   - *Wording (optional):* keyed choices between equivalent phrasings
     (automatic grammar edits or owner-supplied pairs), reviewed by a human.
   Output: image-only PDFs per centre, plus a private archive for copy checks.
2. **Trace a leak** (investigator role). Input: photos of a printed copy,
   typed/pasted text, or "Handwritten copy" photos (read locally, then the
   paper-guided suggestions must be checked). Result: a centre with its chance-match
   odds, or Inconclusive with advice on what to collect next.
3. **Past results.** Saved analyses and printable evidence reports.

Safeguards: per-account roles and audit log, mixed-copy screen and veto,
full agreement for multi-centre wording leads, re-render copy check against the private
archive, conflicting-reading rejection, a server-fixed threshold (alpha,
default .001 in common/config.py, set only by the operator via
LEAKTRACE_ALPHA; layered cases give each layer half, .0005).

The Teacher demo tab was removed on 18 December at the owner's request.
Its backend (`common/classroom.py`, `api/classroom.py`, `/api/classroom/*`,
`tests/test_classroom.py`) stays: the E15–E18 handwriting experiments use it.

## Machine setup and running

Windows 11 + WSL Ubuntu-24.04. The engine (typesetting, OCR) runs in WSL;
`scripts/env.sh` selects the extracted libraries through the ignored
local file `.venv/leaktrace.sh`.

**Start-up speed (fixed 18 Dec, this machine only).** Loading Python from
`.venv/linux` on the D: drive goes through WSL's slow /mnt/d bridge:
`import fastapi` alone took 38 s and a launch took ~5 min, so the desktop
window hit its 180 s limit ("Startup timed out"). The 836 MB environment
was copied once to WSL's own disk, `~/.leaktrace-linux` (i.e.
/root/.leaktrace-linux), and `.venv/leaktrace.sh` now uses it
(`root="$HOME/.leaktrace-linux"`, falling back to `.venv/linux` if the
copy is missing; it exports `LEAKTRACE_VENV`). A full desktop launch with
sign-in now takes ~45 s. To recreate the copy:
`cp -a "/mnt/d/gpt doing stuff/Leaktrace/.venv/linux" ~/.leaktrace-linux`
(about 12 minutes). If packages are added to `.venv/linux`, recopy or
install them into the copy too. Remaining ~13 s is WeasyPrint looking up
libraries (`weasyprint/text/ffi.py` `_dlopen`): misses fall back to
`ctypes.util.find_library`, which runs gcc (~0.5 s per name), and
harfbuzz-subset / harfbuzz-vector do not exist here. Shortcut symlinks
(`libgobject-2.0-0`, `libpango-1.0-0`, `libpangoft2-1.0-0`, ...) were added
in `~/.leaktrace-linux/usr/lib/x86_64-linux-gnu` so most first tries hit.
Not done: trimming that last 13 s.

- Browser app: double-click `start-leaktrace.bat`, open http://localhost:8000.
- Desktop window: double-click `start-desktop.bat`.
- Default account: with no accounts at all, `scripts/start.sh` and the
  desktop wrapper create **admin / 1234** (both roles) via
  `auth.ensure_default_admin()` (`python -m api.auth default`). Owner's
  choice for demos; weak on purpose, localhost only. It is never added when
  any account exists (this machine already has `abijith`; the owner also
  added admin / 1234 to it on 18 Dec). api/main.py only answers Host
  localhost / 127.0.0.1 / [::1] (TrustedHostMiddleware, against DNS
  rebinding with the known password); set LEAKTRACE_HOSTS to deploy elsewhere.
- Stronger handwriting reader (optional, 2.2 GB, MIT, checksum-pinned):
  `python scripts/get_handwriting_model.py` → `models/handwriting/trocr/`.
  Without it the bundled PP-OCRv5 mobile reader is used.
- Best-quality reader (optional, 3.4 GB, checksum-pinned): `bash scripts/env.sh python scripts/get_handwriting_model.py best`.
  On this laptop both readers load from WSL's `~/.leaktrace-models/`, not from D: (too slow from Linux).
- Browser tests: set `SMOKE_PORT` for both the server and the test when 8127 is taken.

```powershell
npm.cmd run build --prefix web
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m pytest -q
```

Browser smoke test (uses the system Python, which has Playwright; the
`.venv` does not):

```powershell
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m scripts.smoke_server
python -X utf8 scripts/smoke_web.py
python -X utf8 scripts/smoke_guided.py
```

Stop the smoke server afterwards (`wsl -d Ubuntu-24.04 -- pkill -f scripts.smoke_server`).
Its demo credentials are for disposable test data only.

Desktop build and self-test (`npm run build --prefix desktop` needs
`npm install --prefix desktop` first; this uses the already-installed runtime).
Close LeakTrace before rebuilding. To test from source instead:
`..\Studio\node_modules\electron\dist\electron.exe desktop --self-test`.

```powershell
node desktop/package.cjs ../Studio/node_modules/electron/dist
$proc = Start-Process -FilePath '.\desktop\dist\LeakTrace.exe' -ArgumentList '--self-test' -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput .venv/desktop-test.log -RedirectStandardError .venv/desktop-err.log; $proc.ExitCode; Get-Content .venv/desktop-test.log
```

Windows-side eval scripts: `PYTHONPATH=. .venv/Scripts/python.exe -X utf8 ...`
(needs `PYTHONPATH=.` and `-X utf8`).

## Code map

- `api/main.py` routes, roles, cases, image-only ZIPs, evidence, audit.
  `api/layers.py` fuses spacing + wording; `api/issued.py` copy check;
  `api/report.py` printable report; `api/classroom.py` exercise routes.
- `common/wording.py` phrase index and scoring; `common/grammar.py`
  equivalent-wording edits; `common/assessment.py` demand checks;
  `common/mixture.py` mixed-copy screen; `common/paper_import.py`
  PDF/Word/photo → draft; `common/classroom.py` fixed 10-centre exercise.
- `decode/pipeline.py` photo reading and spacing decode; `decode/restore.py`
  camera-shake recovery; `decode/handwriting.py` line detection
  (`lines`, `row_crop`), PP-OCRv5 reading and TrOCR `read_lines` (batched,
  KV cache, lines under .80 mean probability flagged uncertain);
  `decode/guided.py` shared-word alignment and watermark phrase guard,
  `decode/advice.py` what-to-collect-next advice.
- `embed/` typesetting and layered watermarks.
- `web/src/` App (shell, sign-in), Home, Prepare, Investigate, Handwriting, Result, Line, History, Settings, Picker, themes.js.
- `desktop/main.cjs` Electron shell (private server header, `--self-test`).
- `eval/e1…e20` experiments; `tests/` pytest suite; `.github/workflows/tests.yml` CI.

## Results so far (all synthetic or public-dataset)

- E9–E13: wording, layered, automatic grammar, photo recovery and
  interleaved-transcript simulations. See docs/ADVANCED.md and docs/LAYERED.md.
- E14 sparse mixes: false single-centre answers fell from 38 to 10 in 100.
- E15: computer-font "handwriting" of the classroom quiz traced 30/30.
- E16 (172 real GNHK handwriting photos, CC BY 4.0): TrOCR recovers 59% of
  words vs 41% for the mobile reader, but invents text on 17 pages (7 for
  mobile). Collage quiz pages from raw OCR: 0/30 traced, 0 wrong.
- E17 readers on 40 photos: mobile 35% words, server 43%, TrOCR 57%.
- E18 paper-guided reading (`eval/e18_guided.py`, experiment only, 5–10 min
  a page): the mid-sentence give/state choice reads 72 right / 0 wrong, the
  first-word Name/List choice is a coin flip, so 0/10 quiz pages traced and
  0/10 unrelated pages falsely traced. Word snapping was tried and removed.

- [E19 handwriting test](docs/HANDWRITING_TEST.md) compared the active
  TrOCR reader with the mobile fallback on identical synthetic pages.
  The regular 40-question API test traced West with 31/33 readable edits.
  On the quiz fixtures TrOCR traced 20/20 and mobile 17/20. Both withheld all four controls.
  The two saved mixed-writer collages retried with TrOCR yielded no
  readable choices. Do not infer human handwriting accuracy from fonts.

- [E20 paper-guided OCR](docs/PAPER_GUIDED_OCR.md) preserved all 31/33
  readable choices on a new 40-question case and reduced word error from
  8.04% to 7.53%. TrOCR kept 20/20 quiz matches. Mobile improved from
  17/20 to 20/20. Neither reported a centre for any of four controls.
  Ten synthetic multi-writer collages improved from 66.18% to 53.66%
  mean word error. Just 6/200 choices were readable, so 0/10 traced.

No wrong centre appeared in these trials. A future false lead remains
possible. Review transcripts against the original photo before attribution.

Data outside the repo: `../datasets/gnhk` (GNHK) and
`../datasets/candidates/trocr_merges/merges.txt` (needed by E18; sha256
1ce1664773c50f3e0cc8842619a93edc4624525b728b188a9e0be33b7726adc5).
Releases in `../output/` (`LeakTrace-classroom-desktop.zip`,
`LeakTrace-10-papers.zip`) predate the tab removal.

## Open decisions and next steps

**Do not run AI models on this laptop's graphics card without asking the owner.**
On 22 Dec 2026 a `qwen3-vl:8b` test in Ollama hit a CUDA error seconds after loading and
the whole laptop shut off. No page was scored and the cause is not proven.

**Handwriting target of 90% of words right: met on public photos, and in the app** as "Best-quality read"
(`decode/vision.py`, Qwen3.5 4B, processor only, 1 to 2 minutes a page, 8 GB of free memory). 93.5% on 19 real
photos; 10/10 E20 quiz collages traced, 0 wrong. Not shown: a full exam copied by one real person. It can swap
plausible words, so keep the review step. Details: end of the [work log](docs/WORKLOG.md).

**IEEE paper, postponed by the owner on 22 Dec 2026 (wait for their go-ahead)** · Add question
order as the third mark, and rewritten-question matching, to `paper/main.tex`.
Sources: `docs/REWRITTEN_COPIES.md`, E21 and E23. State the limits: 10 questions
in 5 + 5 parts allow 7 centres, or 4 with automatic wording on; rearranging
removes the mark; the rewrites were written by one author. Then rebuild the PDFs.

**Next** · Photo beside each uncertain handwritten line, then option order for
multiple-choice questions. Status of every idea: top of the
[roadmap](docs/HANDWRITING_ROADMAP.md).

1. **Merge pull request #2** (owner or teammate).
   **Short papers get almost no wording marks:** the 10-question POME paper
   yields 1 automatic choice where 3 centres need 13, so only spacing
   and question order protect it (question order was added on 22 Dec).
2. **Four code details main kept from the teammate's merge** (listed in
   #2; owner and teammate to decide whether to restore ours):
   advice skipped for text-only/ambiguous wording results (main can show
   photo tips there), `strength` → `gap_evidence` rename, sharpness measured
   on the unrestored photo, and the match wording "Under the unrelated-copy
   model…" (main says "most probably came from this centre", which
   overclaims).
3. **On hold by the owner:** move the classroom wording choices off the
   first word (both mid-sentence), then rerun E18. Nothing changed yet.
   The quiz/gnhk/summary commands are in WORKLOG (18 Dec, E18).
4. **Next OCR experiment** · Re-read short, uncertain word regions from
   the pixels on fresh synthetic collages, including mixed and unissued
   controls. Compare correct, lost and wrong choices against E20. Keep
   the same thresholds and review step. E18 remains separate and off the
   live path. E20 needs no merges.txt or downloads.
5. Optional: calibrate TrOCR's .80 uncertain threshold; Hindi handwriting
   (reader is English-only); an installer that sets up WSL.

## Known limits

- A match points to a centre's copy, never to a person.
- A full rewrite of every question removes the evidence.
- Small substitutions can still slip past the mixed-copy screen.
- Editing rules cannot certify equal difficulty; keep human approval.
- No printer, phone or student trials were done (owner's rule).

## Ready-to-paste prompt

> Continue LeakTrace in D:\gpt doing stuff\Leaktrace on branch
> upgrade/handwriting-followups (pull request #2 into main). Read HANDOFF.md
> first, then docs/PAPER_GUIDED_OCR.md and the end of docs/WORKLOG.md. Run `git status` and
> `git log -3 --oneline` before editing. Synthetic data only, everything
> local and free, keep HANDOFF.md and WORKLOG.md updated, and do not commit
> or push unless I ask.
