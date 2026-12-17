# LeakTrace

Invisible per-centre fingerprints for printed exam papers (tiny word-gap and line-position shifts), and a
deterministic decoder that takes a **photo** of a leaked paper — cropped, blurred, resized, JPEG/WhatsApp-compressed —
and reports which centre's copy it most probably came from, **with a significance level, or rejects the photo**.

> **LeakTrace is an investigative-lead tool. It does not prove who leaked a paper.** A retyped paper carries no
> fingerprint (tested in E5). Every result below that comes from the simulator is labelled as simulation.

SDG 4 (Quality Education). English and Hindi (Devanagari). Mock papers only (`data/mock_papers/`, written by us).

## How it works (one paragraph)
`embed/` typesets the master with WeasyPrint/HarfBuzz, one CSS span per word. A centre's copy is the *same* HTML with
`position:relative` offsets: gaps are grouped in pairs `(+s,-s)` (one word moves by ±δ, line width and justified margins
are unchanged), lines are grouped in pairs `(+s,-s)` moved vertically by ±ε. Signs come from
`HMAC-SHA256(secret key, centre id)`. `decode/` flattens illumination, finds words with Tesseract (OCR is used **only** to
locate words), matches them to the master by sequence alignment, fits a homography with RANSAC, then measures every word's
sub-pixel displacement against the master raster with ECC. Score `T(c) = Σ q_j s_j(c) r_j / Σ q_j`; the p-value is
the exact chance that a centre whose copy was *not* photographed scores this high on the same measurements (computed over all possible
keyed sign patterns, no sampling or bell-curve estimate), Bonferroni-corrected over the candidate centres. If it is not below the fixed
threshold (10⁻³) the photo is **rejected**. It is **not** the probability that a centre is guilty.

## Start the app
**Windows:** double-click `start-leaktrace.bat`. It needs Ubuntu in WSL and Node.js; it builds the web app, sets up Python the first time, asks you to
create an account if there is none, and opens http://localhost:8000. **Linux:** `cd web && npm ci && npm run build && cd ..`, then
`bash scripts/env.sh bash scripts/start.sh`. Cases and results are kept in `outputs/cases/` (or the folder in `LEAKTRACE_DATA`).

## Commands (from this folder)
```
make setup          # pinned dependencies (Python 3.11+; needs tesseract with eng + hin, and WeasyPrint's pango)
make test           # unit tests (determinism, exact embedding, round trip 100 %, monotonicity, rejection, Hindi shaping, API)
make e1             # E1 objective half: SSIM / pixel-change vs offset size           -> outputs/e1/
make study          # E1 human half: build a new, private reader-study kit             -> private/reader_study/ (git-ignored)
make e2             # E2 full-page identification, false-accept rate, ablation, baselines  -> outputs/e2/
python -m eval.e2b_printer && python -m eval.e2b_printer analyse    # offset size x printer dpi
make e3             # E3 partial leaks (add --v2 for the multi-scale-OCR decoder)      -> outputs/e3/
make e4             # E4 English vs Hindi                                              -> outputs/e4/
make e5             # E5 attacks (rescale, rotation, collusion, noise injection, retyping) -> outputs/e5/
make e6             # E6 false matches on ~4000 innocent photos, 200 and 5000 centres    -> outputs/e6/
make e7             # E7 photocopies, screenshots, forwarding; several photos; mixed copies -> outputs/e7/
make e8             # E8 denser marks (experiment only, not used by the app)             -> outputs/e8/
make printkit       # print test: 5 sheets to print + instructions -> print_kit/ (git-ignored; holds its secret key)
make printtest      # check the photos of those sheets (Windows: check-print-test.bat)
make user NAME=asha ROLE=both      # create an account first (preparer | investigator | both); asks for a password
make api            # FastAPI on :8000        make web   # React UI on :5173 (proxies /api), for development
python docs/build_report.py     # final report PDF -> docs/LeakTrace_report.pdf
```
All experiments use fixed seeds (`common/config.py: SEED`), a key different from the one used while developing, and write
raw per-trial results as `*.jsonl` next to the tables/plots, so every number in the report can be re-derived.

## Layout
```
embed/      typesetting + fingerprint embedding        decode/   OCR anchors, alignment, measurement, scoring, overlay
degrade/    photo simulator + post-capture attacks     eval/     experiments E1–E8, baselines, print test, real-photo evaluator
common/     keys (HMAC signs) + constants              api/      FastAPI (prepare / decode), accounts, activity log, PDF report      web/   React UI
data/mock_papers/  English + Hindi mock papers         data/photos/  real-photo protocol + labels template
tests/      pytest (also run on GitHub for every push)                                     docs/     report + notes
```

## Using the app
* **Paper preparation:** upload the paper (our JSON, or a .txt with blank-line-separated paragraphs), a centre list (one id per
  line, ≤ 5000), a secret key (≥ 12 chars) → ZIP with one image-only PDF per centre (600 dpi; print at 100 %). The unmarked
  original is a separate, logged download. The key is used in memory only.
* **Investigation:** pick the case, enter the same key and add up to 10 photos of the same leaked copy. Small crops are added together, so several
  photos that prove nothing alone can be enough as a set. The result shows the centre (or that none can be named), how likely such a match is by
  chance, and an overlay of the measured spacing on each photo. If several copies were mixed line by line, it lists every centre it can show was used.
* **What to do next:** if no centre can be named, the app says why for each photo (out of focus, too small, too few lines, not matched to this exam) or
  that the photo is clear but matches no centre, so retaking it will not help. Checked in simulation: `python -m eval.advice_check`.
* **Past results:** every analysis is saved with its measurements and can be downloaded as a PDF report. The marked-up pictures are kept; the original photo files are not, only their SHA-256.

## Security
* **Accounts and roles.** Every route needs a sign-in; preparers make copies, investigators analyse photos. Passwords are stored as salted
  scrypt hashes in `secrets/users.json` (git-ignored). Five failed sign-ins lock a name for 5 minutes.
* **Key.** Stretched with scrypt and a random salt per case. Nothing derived from it is written to disk. Use a long random key: stretching
  slows guessing down but does not rescue a weak one. Cases made before this version still open, without this protection.
* **Fixed threshold.** The accept level is set on the server (`LEAKTRACE_ALPHA`, at most 0.01) and recorded with every result.
* **Activity log.** `outputs/cases/audit.jsonl`, each entry chained to the previous one by hash; check it with `make audit`. Someone who can write
  the file could rebuild the whole chain or cut off its end, so keep the printed entry count and last hash somewhere else.
* **Limits.** Upload sizes, photo dimensions and centre ids are checked.
* **Deploying beyond localhost** needs HTTPS in front of the API; then set `LEAKTRACE_HTTPS=1` so the session cookie is only sent over HTTPS.

**What this does not stop.** The word-gap marks are visible to anyone who looks for them: lines are justified, so a normal line has equal gaps.
From a text PDF (the earlier output format) they could be read and evened out completely without the key. Image-only copies remove the exact
coordinates and make this more work, but a person with a copy can still scan it, even out the spacing and reprint it, and centres can
compare copies. LeakTrace traces careless leaks; it does not defeat a determined forger.

## Honest limits (see the report for numbers)
Paper source must be typeset by LeakTrace (arbitrary PDFs cannot be re-flowed); one good photo needs about 4 text lines (simulation: 24/30 at 3 lines, 30/30 at 4),
a low-quality one 8–12; about 1 in 1,275 checks of innocent photos still names a centre (limit: 1 in 1,000); a nearly unreadable extra photo can weaken a set;
strong motion blur defeats it; retyping removes the mark; the physical channel (printer placement
error, paper curl, lens distortion, motion blur) is only *modelled* until the real-photo protocol in `data/photos/README.md`
has been carried out; and the offset size must be fixed by the human reader study (E1), which this repository supports but
cannot perform.
