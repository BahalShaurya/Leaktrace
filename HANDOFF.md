# LeakTrace handoff | Start here, Claude or Codex

## Branch status · 18 December 2026

CURRENT BRANCH: upgrade/handwriting-followups, cut from GitHub main 42391c1
(the teammate's merge of the layered/classroom work). It carries only what
main lacked: the E16 TrOCR rerun, the demo-guide fix, E18 and the Teacher
demo tab removal. Old pull request #1 (upgrade/secure-layered-pr) is closed;
do not continue on upgrade/secure-layered or upgrade/secure-layered-pr.
Not carried over (main kept the teammate's versions; owner to decide): the
advice guard for text-only/ambiguous wording cases, the strength ->
gap_evidence rename, sharpness measured on the unrestored photo, and the
"Under the unrelated-copy model" match wording in Result.jsx.

## Teacher demo tab removed · 18 December 2026

Owner asked to remove the Teacher demo tab. Removed web/src/Classroom.jsx,
its TABS entry in App.jsx and the .classroom/.quiz CSS; scripts/smoke_web.py
lost its teacher section and unused handwritten() helper; desktop/main.cjs
--self-test now opens Past results instead of drawing a quiz. Backend
common/classroom.py, api/classroom.py and tests are untouched (E15–E18 use
them). Checks: web build OK, smoke_web.py passed (run it with the system
Python that has Playwright), desktop rebuilt with
`node desktop/package.cjs ../Studio/node_modules/electron/dist` and
--self-test passed. ON HOLD by the owner: moving the classroom wording
choices off the first word (E18 follow-up); nothing was changed for it.

## TrOCR, paper import and classroom upgrade · 17 December 2026 · pushed

This work is now in GitHub main (42391c1). Historical notes follow; the branch
upgrade/secure-layered is obsolete.
Checks before the commit: pytest 109 passed, scripts/smoke_web.py passed
with TrOCR installed, desktop --self-test passed.

Done:
- decode/handwriting.py: optional TrOCR line reader (Microsoft
  trocr-base-handwritten, MIT; fp32 ONNX by Xenova, revision e301d1c4).
  trocr() returns None if files are missing, so the app falls back to the
  bundled PP-OCRv5 mobile reader. When installed, transcribe() crops each
  detected line and calls read_lines(): batches of 16 lines, greedy decode,
  KV cache via decoder_with_past_model.onnx. Same text as uncached decoding,
  about 2.2x faster (~10 s for a 16-line page). Lines with mean token
  probability < .80 are flagged uncertain (threshold not calibrated).
- Files: encoder_model.onnx, decoder_model.onnx, decoder_with_past_model.onnx
  and vocab.json (2.2 GB) in models/handwriting/trocr/. Gitignored, never
  commit them. SHA-256 in TROCR_HASHES. scripts/get_handwriting_model.py
  downloads the pinned revision, verifies checksums, keeps nothing on mismatch.
  Do NOT use the int8 (quantized) export: it invents text on real photos.
- eval/e16_real_handwriting.py (real GNHK handwriting) and
  eval/e17_readers.py (mobile vs PP-OCRv5 server vs TrOCR). E17's trocr
  reader is the app path (hw.transcribe); mobile/server patch hw.trocr off.
  Data lives outside the repo in ../datasets (gnhk, candidates).
- Handwriting.jsx shows "up to 20 seconds a page". Web rebuilt.

E17 results (40 real GNHK photos; 30 collage quiz pages):

| Reader | Mean / median CER | Words found | s/page | Quiz traced |
| --- | --- | --- | --- | --- |
| PP-OCRv5 mobile (old default) | 29.6% / 27.1% | 35.3% | 0.6 | 0/30, 0 wrong |
| PP-OCRv5 server | 28.7% / 26.7% | 42.7% | 16.6 | 0/30, 0 wrong |
| TrOCR fp32, batched + KV cache | 34.4% / 26.5% | 57.1% | 6.4 | 0/30, 0 wrong |

TrOCR finds the most words on real single-writer pages; its mean CER is
pulled up by a few hallucinated pages. The collage quiz pages mix a
different writer for every word, which makes TrOCR's language model invent
fluent text (it flags those lines uncertain). Treat the collage test as a
harsh stress test, not real-copy performance.

Interrupted: the E16 rerun on TrOCR (all 172 photos) was stopped at
149/172 when the owner paused. outputs/e16/ holds that PARTIAL run;
outputs/e16_mobile/ holds the complete old-reader E16. Not yet rerun with
TrOCR installed: pytest, smoke_web.py, desktop --self-test.

Next steps:
1. DONE: E16 full rerun on TrOCR (172 photos): words recovered 58.8% vs 40.9%,
   more words on 137/172 pages, but inserted text on 17 pages. See WORKLOG.
   Command, for reruns:
   `.venv\Scripts\python.exe -X utf8 -m eval.e16_real_handwriting "D:/gpt doing stuff/datasets/gnhk"`
2. Done: pytest 109 passed, smoke_web.py and desktop --self-test passed.
3. Update DEMO_GUIDE.md, CLASSROOM.md, README and models/handwriting/README.md
   (TrOCR attribution, MIT, how to fetch).
4. Tried 18 Dec (see WORKLOG): word snapping did not help (removed).
   Paper-guided reading (eval/e18_guided.py, experiment only) reads the
   mid-sentence choice reliably (72 right, 0 wrong at margin 4) but the
   first-word choice at chance, so 0/10 quiz pages traced (0/10 false on
   non-quiz pages); 5-10 min a page. Owner to decide: move the classroom
   choices off the first word and retest before wiring it into the app.
5. DONE: PDF, Word and photo question papers. common/paper_import.py,
   POST /api/paper/extract (preparer), Prepare.jsx draft editor with a
   required "I checked" box (editing clears it; OCR papers re-read when the
   language changes), submitted as the normal JSON paper.
   tests/test_paper_import.py passes 3/3 (text PDF and Word exact; scanned
   PDF and photo via Tesseract within 90% similarity; role, DOCTYPE, fake
   PDF, wrong type and blank photo rejected; draft passes /api/inspect).
   scripts/smoke_web.py passes end to end with TrOCR installed, including
   the PDF draft check (handwritten case West, 31/32 choices). Handwriting
   timeouts raised: TrOCR takes ~15 s a dense page plus ~16 s first load
   (5 s checksums, 11 s model load in WSL).

## Claude finished classroom and desktop · 17 December 2026 (uncommitted, on top of e2b6661)

The classroom and desktop upgrade is complete and verified on synthetic
data. The changes are in the working tree, NOT committed (`git status`).
Commit them first if the owner agrees. Plain-language summary and teacher
script: [DEMO_GUIDE.md](docs/DEMO_GUIDE.md). Verification: CLASSROOM.md
and the last WORKLOG section (106 pytest passes, E14, E15 30/30,
extended browser test, Electron UI self-test).

Release: ../output/LeakTrace-classroom-desktop.zip and the separate
../output/LeakTrace-10-papers.zip. Launchers: start-leaktrace.bat
(browser) and start-desktop.bat (window).

E16 (real GNHK handwriting) showed the PP-OCRv5 mobile reader is weak on
real handwriting: 38% character error, 0/30 quiz pages traced from raw OCR,
0 wrong centres. Demo relies on the teacher's corrected transcript. See
WORKLOG. Still open, optional: a stronger free local recognizer tested on
eval/e16_real_handwriting.py; a standalone installer that bundles WSL setup;
any real phone, printer or human-handwriting trials (owner excluded
them); Hindi handwriting (the reader is English-only).

## What the owner wants

- Improve sparse substitutions and mixed-centre detection.
- Keep the browser app and add a Windows Electron window.
- A teacher draws one of ten anonymous one-page mock papers, handwrites
  it, photographs it, uploads it, reviews transcription, and compares the
  detected centre to the hidden draw. Support handwriting for ordinary
  prepared grammar cases too. Provide a short plain-language upgrade list.
- Update this handoff and work log as you go. No real-world trials, paid
  service, upload of papers to third parties or GitHub push requested.

## Next steps in order

All five earlier steps are done. If more work is wanted, start with the
optional items above. Rerun `python scripts/smoke_web.py` against the mock
server and the desktop `--self-test` after any UI change.

## Ready-to-paste prompt

> Continue LeakTrace in D:\gpt doing stuff\Leaktrace on upgrade/handwriting-followups.
> Read HANDOFF.md, docs/DEMO_GUIDE.md, docs/CLASSROOM.md and the last section
> of docs/WORKLOG.md. The classroom and desktop upgrade is finished but
> uncommitted. Preserve it. Use synthetic mock data only. Do not push.

---

## Previous completed release · Historical reference

The four requested software upgrades are complete on top of local 2f8e552.
Start with [ADVANCED.md](docs/ADVANCED.md) for usage, algorithms, simulation
results and limits. The owner excluded physical testing. Keep all work local
unless explicitly instructed otherwise. The final runs passed all 103 unique tests, the production web build and the
Chromium workflow. The final section of [WORKLOG.md](docs/WORKLOG.md)
records verification.

Start in D:\gpt doing stuff\Leaktrace on upgrade/handwriting-followups. Run git status
and git log -3 --oneline before editing. The integration is based on GitHub
main c41bc1a. Both remote branches pointed at that commit when fetched.
The earlier local grammar work is preserved at 27aacf1 on the separate branch
upgrade/layered-watermarks. No changes were pushed to GitHub.

## Completed

- [x] Compare upstream changes with the original 3cc7755 and local grammar build.
- [x] Bring automatic and supplied wording into the account-based app.
- [x] Preserve image-only output, audit, photo combination and upstream scoring.
- [x] Add per-page coverage, repeated-fragment pooling and conflict handling.
- [x] Integrate reports, history, real browser checks and legacy-case support.
- [x] Re-run regression and wording trials, update documentation and package source.
- [x] Add up to two independent wording choices and review all four versions.
- [x] Compare task, scope, quantities, content and reading load offline.
- [x] Recover linear camera motion and retry weak OCR with sharpening.
- [x] Screen interleaved sources, veto conflicting fragment leads and require
  at least 90% agreement for a wording lead.
- [x] Check proposed leads for new cases against a private issued image.
  Keep paper.json, copies.zip and the original rendering environment.

Use [the upgrade review](docs/UPGRADE.md) for findings and next priorities,
[the layered guide](docs/LAYERED.md) for algorithms and results, and
[the work log](docs/WORKLOG.md) for history. Old work log sections refer
to superseded branches. The latest archive is ../output/LeakTrace-advanced.zip.
The full patch from c41bc1a is ../output/LeakTrace-advanced.patch.
It excludes accounts, generated cases, environment files and installed dependencies.
Use the current checkout for further changes.

## Run and check

On this Windows checkout, double-click start-leaktrace.bat or build with
npm.cmd run build --prefix web, then run the following in PowerShell.

```powershell
wsl -d Ubuntu-24.04 -- bash scripts/env.sh bash scripts/start.sh
```

On first start create a private account in the terminal. Open
http://localhost:8000. A fresh machine needs the dependencies in README.md.
The ignored .venv/leaktrace.sh on this machine selects extracted Ubuntu
libraries and fonts in .venv/linux. The Windows Python environment alone
cannot run the full typesetting and OCR pipeline.

From Ubuntu in the project root, run

```bash
bash scripts/env.sh python -m pytest -q
bash scripts/env.sh python -m eval.e9_wording
bash scripts/env.sh python -m eval.e10_layered
bash scripts/env.sh python -m eval.e11_automatic
bash scripts/env.sh python -m eval.e12_recovery
bash scripts/env.sh python -m eval.e13_advanced
```

To test the browser, build the web app, start the disposable server with
`bash scripts/env.sh python -m scripts.smoke_server` in WSL, and run
`python scripts/smoke_web.py` in PowerShell with Playwright, Chromium and
PyMuPDF installed. Stop the mock server after testing. Never put real data
into the test server. Its public demo credentials apply to temporary data only.

## Code map

- api/main.py handles roles, case lifecycle, image-only ZIPs, evidence and audit.
  api/layers.py selects OCR readings, fuses channels and supports legacy keys.
- common/grammar.py and embed/layered.py draft and filter changes.
  common/assessment.py flags demand changes. common/wording.py indexes
  phrases and scores each choice once. common/mixture.py screens coverage
  by multiple patterns. api/issued.py compares an archived page to a fresh render.
- decode/restore.py estimates camera shake. decode/pipeline.py reuses OCR with the upstream multi-photo spacing method.
  embed/typeset.py annotates private Hindi reference text before rasterization.
- web/src/Review.jsx, Prepare.jsx, Investigate.jsx, Result.jsx and History.jsx
  cover the workflow. api/report.py provides printable evidence.
- Tests include the upstream suite and tests/test_automatic.py,
  tests/test_layered.py and tests/test_advanced.py.
  Upstream E6–E8 have different names and inputs from older local experiments.

## Remaining limits and future work

- Small substitutions can evade the mixed-source screen. The held-out mock
  simulations produced 38 single leads in 100 mixes with every tenth question
  replaced. Report uncertainty. A match cannot prove responsibility.
- The editing rules cannot certify equivalent difficulty. Preserve human
  approval. Avoid forcing rewrites on every question.
- Further mock studies could vary subjects, centre counts, motion paths,
  compression and error rates. Keep the present results as a baseline.
- Deployment work such as case isolation, retention and external audit
  anchoring is separate. No printer, phone or student trials were performed.

## Previous release guidance

Read HANDOFF.md, docs/ADVANCED.md and the latest section of docs/WORKLOG.md.
Check local changes before editing. Continue the next feasible task with the
available data. Keep automatic wording optional. Preserve account controls,
image-only distribution, older case decoding, conflict rejection and a fixed
server decision threshold. Record commands, results, remaining limits and the
next step at every handoff. Use mock data, never commit secrets or generated
cases, and do not publish or push without the owner's instruction.
