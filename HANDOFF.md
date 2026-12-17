# LeakTrace handoff | Advanced build

## Current checkpoint · 17 December 2026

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

## Prompt for Codex or Claude

Read HANDOFF.md, docs/ADVANCED.md and the latest section of docs/WORKLOG.md.
Check local changes before editing. Continue the next feasible task with the
available data. Keep automatic wording optional. Preserve account controls,
image-only distribution, older case decoding, conflict rejection and a fixed
server decision threshold. Record commands, results, remaining limits and the
next step at every handoff. Use mock data, never commit secrets or generated
cases, and do not publish or push without the owner's instruction.
