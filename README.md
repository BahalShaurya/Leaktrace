# LeakTrace
> **17 December 2026 · Classroom and desktop upgrade.** The handwriting reader and Windows desktop window are wired in and tested on
> synthetic data (the teacher demo tab was removed on 18 December). Plain-language summary: [DEMO_GUIDE.md](docs/DEMO_GUIDE.md). Engineering
> notes: [CLASSROOM.md](docs/CLASSROOM.md) and [the handoff](HANDOFF.md).

Trace a mock exam copy from photos, transcribed fragments or a combination
of both. Each centre receives a 600 dpi image-only PDF with keyed spacing
shifts. Optionally add reviewed wording choices generated offline in English
or Hindi, or upload your own alternatives.

**A match is an investigative lead. It cannot establish who leaked a paper.**
Retyping removes the spacing marks. Enough intact readings can preserve a
wording lead. Full rewrites and short extracts can defeat both layers.

The [advanced guide](docs/ADVANCED.md) covers dual wording choices, automatic
question checks, motion recovery, mixed-copy warnings and verification against
the issued ZIP. Keep the private archive and rendering environment available.
The current mock papers carry 33 English and 35 Hindi wording choices.

See the [layered guide and trial results](docs/LAYERED.md), [sample
alternatives](docs/GRAMMAR_EXAMPLES.md), [upgrade review](docs/UPGRADE.md)
and [handoff](HANDOFF.md). The existing research report covers E1–E8.

SDG 4 (Quality Education). English and Hindi (Devanagari). Mock papers only (`data/mock_papers/`, written by us).

## Spacing method
`embed/` typesets the master with WeasyPrint/HarfBuzz, one CSS span per word. For each selected reading, a copy uses the same HTML with
`position:relative` offsets: gaps are grouped in pairs `(+s,-s)` (one word moves by ±δ, line width and justified margins
are unchanged), lines are grouped in pairs `(+s,-s)` moved vertically by ±ε. Signs come from
`HMAC-SHA256(secret key, centre id)`. `decode/` flattens illumination, finds words with Tesseract (layered cases also use OCR to select the wording reference), matches them to the master by sequence alignment, fits a homography with RANSAC, then measures every word's
sub-pixel displacement against the master raster with ECC. Score `T(c) = Σ q_j s_j(c) r_j / Σ q_j`; the p-value is
a conservative grid bound on the chance that unrelated keyed signs score this high on the same measurements (computed over all possible
keyed sign patterns, no sampling or bell-curve estimate), Bonferroni-corrected over the candidate centres.
The operator sets the threshold (default 10⁻³). The p-value does not measure guilt.

## Start the app
**Windows:** double-click `start-leaktrace.bat`. It needs Ubuntu in WSL and Node.js; it builds the web app, sets up Python the first time and opens http://localhost:8000. **Linux:** `cd web && npm ci && npm run build && cd ..`, then
`bash scripts/env.sh bash scripts/start.sh`. Cases and results are kept in `outputs/cases/` (or the folder in `LEAKTRACE_DATA`).

**Windows desktop window:** double-click `start-desktop.bat`. The first run installs the pinned Electron from
`desktop/package-lock.json`. The window starts the engine privately in WSL, and stops the engine when closed. It uses the same accounts and cases as the browser app. It needs
this folder, Ubuntu in WSL and Node.js; it is not a standalone installer.

**First sign-in:** when there is no account yet, both launchers create user `admin` with password `1234` (both roles). It is
never added next to existing accounts. This password is for demos on your own computer: the app only answers `localhost`
unless `LEAKTRACE_HOSTS` names another host. Before anyone else can reach the app, add your own accounts with
`make user NAME=asha ROLE=both` and delete the default with `bash scripts/env.sh python -m api.auth remove admin`.

## Commands (from this folder)
```
make setup          # pinned dependencies (Python 3.12+; needs tesseract with eng + hin, and WeasyPrint's pango)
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
make e9             # controlled transcript experiments on the supplied English pairs
make e10            # layered simulated photos after image-only conversion
make e11            # private English and Hindi typesetting checks before image conversion
make e12            # paired recovery trials on simulated photos
make e13            # automatic wording, interleaving and unissued controls
python -m eval.e21_rewrite && python -m eval.e23_shuffle      # rewritten questions; photos of shuffled copies
python -m eval.e22_unclear <gnhk folder> lines|blur           # second look at unclear handwriting; blur warning
make printkit       # print test: 5 sheets to print + instructions -> print_kit/ (git-ignored; holds its secret key)
make printtest      # check the photos of those sheets (Windows: check-print-test.bat)
make user NAME=asha ROLE=both      # add an account (preparer | investigator | both); asks for a password
make api            # FastAPI on :8000        make web   # React UI on :5173 (proxies /api), for development
python docs/build_report.py     # final report PDF -> docs/LeakTrace_report.pdf
```
All experiments use fixed seeds (`common/config.py: SEED`), a key different from the one used while developing, and write
raw per-trial results as `*.jsonl` next to the tables/plots, so every number in the report can be re-derived.

## Layout
```
embed/      typesetting + fingerprint embedding        decode/   OCR anchors, alignment, measurement, scoring, overlay
degrade/    photo simulator + post-capture attacks     eval/     experiments E1–E13, baselines, print test, real-photo evaluator
common/     keys (HMAC signs) + constants              api/      FastAPI (prepare / decode), accounts, activity log, PDF report      web/   React UI
data/mock_papers/  English + Hindi mock papers         data/photos/  real-photo protocol + labels template
tests/      pytest (also run on GitHub for every push)                                     docs/     report + notes
```

## Using the app

For a first demo, sign in with both roles. Choose **Prepare copies** and
download the English paper and centre list. Keep the default **Spacing +
automatic wording**, review the highlighted wording and page counts, exclude
any unsuitable pairs, then confirm the remaining set. Save the secret privately.
Choose **Spacing only** when every centre must get identical question text;
those copies cannot be traced once someone retypes them. A short paper may
not have enough wording choices, and the review then asks for spacing only.

**Give every centre its own question order** is on by default. The order survives rewriting, so a paper copied
in someone's own words can still be traced. Download the answer order with the copies: every centre needs its own
marking order. Put `Part A`, `Part B` on their own line between questions to keep parts separate. See
[rewritten copies](docs/REWRITTEN_COPIES.md) for how many questions are needed and the limits.

**Trace a leak** accepts up to ten photos plus ten optional transcribed
texts. It shows which questions of the exam the text contains, even when rewritten. The detector pools distinct phrases and checks
for conflicting readings. For copies with spacing marks only, text shows the exam but not the centre.
For a stronger handwriting reader run `python scripts/get_handwriting_model.py`
once (2.2 GB, see models/handwriting/README.md). For messy handwriting add the best-quality reader with
`bash scripts/env.sh python scripts/get_handwriting_model.py best` (3.4 GB): it read 93% of words on 19 real
photos, takes 1 to 2 minutes a page on the processor and needs 8 GB of free memory. For a layered English
exam with an issued archive, enter the key and choose **Handwritten copy**
before uploading. The local reader uses wording shared by the original
and approved alternatives. Check suggested changes against the photo
or restore the original OCR. Only the reviewed text is analysed.
See [paper-guided handwriting tests and limits](docs/PAPER_GUIDED_OCR.md).
**Past results** shows saved reports. The service stores hashes of transcripts
and photo files, plus any generated overlays. Keep private text out of notes.


* **Paper preparation:** upload the paper (a PDF, Word .docx, scan or photo, our JSON, or a .txt with blank-line-separated paragraphs; PDF, Word and photo papers are converted into an editable draft that you must check and tick before copies are made; scanned question tables with a marks column are read row by row, over several pages), a centre list (one id per
  line, ≤ 5000), a secret key (≥ 12 chars) → ZIP with one image-only PDF per centre (600 dpi; print at 100 %). The unmarked
  original is a separate, logged download. The key is used in memory only.
* **Investigation:** pick the case, enter the same key and add up to 10 photos of the same leaked copy. Small crops are added together, so several
  photos that prove nothing alone can be enough as a set. The result shows the centre (or that none can be named), how likely such a match is by
  chance, and an overlay of the measured spacing on each photo. If several copies were mixed line by line, it lists every centre it can show was used.
* **What to do next:** if no centre can be named, the app says why for each photo (out of focus, too small, too few lines, not matched to this exam) or
  that the photo is clear but matches no centre, so retaking it will not help. Checked in simulation: `python -m eval.advice_check`.
* **Wrong key:** if no centre can be named, the app also checks whether the key opens this exam's archived copies and says so if it does not.
* **Past results:** every analysis is saved with its measurements and can be downloaded as a PDF report. The marked-up pictures are kept; the original photo files are not, only their SHA-256.

## Security
* **Accounts and roles.** Every route needs a sign-in; preparers make copies, investigators analyse photos. Passwords are stored as salted
  scrypt hashes in `secrets/users.json` (git-ignored). Five failed sign-ins lock a name for 5 minutes.
* **Key.** Stretched with scrypt and a random salt per case. New cases store the salt and no key verifier. Use a long random key: stretching
  slows guessing down but does not rescue a weak one. Cases made before this version still open, without this protection.
* **Fixed threshold.** Layered cases split the error budget equally across spacing and wording. The overall accept level is set on the server (`LEAKTRACE_ALPHA`, at most 0.01) and recorded with every result.
* **Activity log.** `outputs/cases/audit.jsonl`, each entry chained to the previous one by hash; check it with `make audit`. Someone who can write
  the file could rebuild the whole chain or cut off its end, so keep the printed entry count and last hash somewhere else.
* **Limits.** Upload sizes, photo dimensions and centre ids are checked.
* **Deploying beyond localhost** needs HTTPS in front of the API; then set `LEAKTRACE_HTTPS=1` so the session cookie is only sent over HTTPS.

**What this does not stop.** The word-gap marks are visible to anyone who looks for them: lines are justified, so a normal line has equal gaps.
From a text PDF (the earlier output format) they could be read and evened out completely without the key. Image-only copies remove the exact
coordinates and make this more work, but a person with a copy can still scan it, even out the spacing and reprint it, and centres can
compare copies. LeakTrace traces careless leaks; it does not defeat a determined forger.

## Honest limits (see the report for numbers)
LeakTrace needs the paper source. It cannot reflow arbitrary PDFs. In the upstream
simulation, good photos often needed about four lines and low-quality photos
needed 8–12. With 200 centres, E6 recorded 3 false matches in 3,977 scored
innocent photos. These figures describe spacing-only experiments. A nearly
unreadable extra photo can weaken a set. Motion blur disrupts spacing, and
major rewrites can remove wording evidence. Physical validation, the E1
reader study and human review of difficulty remain outstanding.
