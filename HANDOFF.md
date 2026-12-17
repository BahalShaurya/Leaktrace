# LeakTrace handoff | Start here, Claude or Codex

## Interrupted checkpoint · 17 December 2026 · 11:22 local

Work in `D:\gpt doing stuff\Leaktrace` on branch `upgrade/secure-layered`.
The last complete release was eb4d945. This newer classroom work is **in
progress**. Inspect `git status -sb`, `git log -3 --oneline` and untracked
files before editing. Stay in this checkout. Earlier ZIPs lack this work.

**Resume at web/src/App.jsx.** I had just written Classroom.jsx and
Handwriting.jsx. Neither is imported into the app yet. The local Electron
executable launches the earlier web build. Its hidden self-test passed,
but the teacher demo and first-run setup are not yet visible. Do not
claim a finished desktop release.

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

1. Read [the implementation and test notes](docs/CLASSROOM.md). In
   web/src/App.jsx import Classroom and register a Teacher demo tab for
   investigator accounts in TABS. Use the existing tab and session pattern.
2. For desktop first launch, read GET /api/health. When setup is true,
   show a first-account form, confirm a password of 10+ characters, then
   POST user and password as form data to /api/desktop/setup. Use the
   returned signed-in user. Keep regular browser login unchanged. The
   setup endpoint only exists on the private Electron server.
3. In web/src/Investigate.jsx add a handwriting option for cases with
   wording. Reuse Handwriting.jsx. Submit the reviewed text as a text
   fragment to /api/decode with case ID and key. Exclude the handwritten
   photo from spacing analysis. Clear stale state on changing case, mode
   or file. Disable Analyse while OCR runs. Preserve existing uploads.
4. Build the frontend. Test the draw, an unrelated uploaded copy, correction,
   inconclusive results, reveal, reset, download and normal case tracing.
   Check 375 px and desktop widths. Test actual Electron setup using
   temporary data. Rerun the full suite, E14 and E15. Commands are in
   [CLASSROOM.md](docs/CLASSROOM.md).
5. Finish launcher and packaging. Add a reproducible desktop lockfile,
   check WSL startup and shutdown, and package the app plus a separate
   teacher PDF pack. Do not distribute accounts, cases or the virtual
   environment. Update docs, make a new local release and report limitations.

## Ready-to-paste prompt

> Continue LeakTrace in D:\gpt doing stuff\Leaktrace on upgrade/secure-layered.
> Read HANDOFF.md, docs/CLASSROOM.md and the last section of docs/WORKLOG.md.
> Preserve the work already on disk. Finish the frontend wiring starting at
> web/src/App.jsx, desktop onboarding, normal-case handwriting, tests and
> packaging. Use synthetic mock data only. Keep the draw separate from
> detection. Update the handoff after each checkpoint. Give me a short
> explanation of each upgrade. Do not push or publish.

---

## Previous completed release · Historical reference

The four requested software upgrades are complete on top of local 2f8e552.
Start with [ADVANCED.md](docs/ADVANCED.md) for usage, algorithms, simulation
results and limits. The owner excluded physical testing. Keep all work local
unless explicitly instructed otherwise. The final runs passed all 103 unique tests, the production web build and the
Chromium workflow. The final section of [WORKLOG.md](docs/WORKLOG.md)
records verification.

Start in D:\gpt doing stuff\Leaktrace on upgrade/secure-layered. Run git status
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
