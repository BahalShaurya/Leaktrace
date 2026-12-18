# E20 · Paper-guided handwriting · 18 December 2026

## Using the feature

In **Trace a leak**, choose a layered English exam with an issued archive.
Enter the key, choose **Handwritten copy**, keep original exam guidance
enabled and upload upright page photos in order. If you entered the key
after uploading, use **Read again**. This replaces the current transcript.

Compare the original OCR and suggestions with the photo, especially the
instruction words. Correct the text or restore the original OCR. If the app
suggested changes, confirm your review before pressing **Analyse**. Editing
again clears that confirmation. The result identifies a possible copy.
It cannot establish who shared a paper.

## What the reader does

- The API verifies the supplied key against an archived copy before using
  approved text. A failed check stops guided reading. Turn guidance off
  for plain OCR. A request without a key or case, or an unsupported case,
  uses plain OCR. The audited event records a photo hash and line count.
- The same detector regions feed the installed TrOCR model and bundled
  PP-OCRv5 reader. The latter works alone when TrOCR is absent. This is a
  change to recognition and review. The model weights are unchanged.
- The guide aligns a line to words shared in order by the original and
  approved alternatives. It requires multiple anchors and a clear margin.
  Near spellings can be corrected in that shared text. For instance,
  “List two sourcs of clean energy” can become “List two sources of clean
  energy”. The guide never fills “Name” from the master. For an uncertain
  line it can select a substantially better second OCR reading. Conflicting
  instructions stay with the original reading and are flagged for review.
- The guide receives no centre identities, key, assigned wording or expected
  winner. It checks the actual phrase index before accepting changes to
  a line and again across the page. It keeps all pre-existing indexed
  phrases, including contradictory ones. New support requires positive
  wording evidence. A missing word alone cannot unlock a new vote.
- The existing decoder receives just the reviewed transcript in handwriting
  mode. Scoring, thresholds, grammar generation and mixed-copy handling
  are unchanged. The UI review step relies on the reviewer. The API still
  accepts typed text, which by itself cannot authenticate a photo.

## Paired measurements

Every comparison uses the same image and primary OCR run on both sides.
The experiment scores suggestions before manual corrections. All tests
are local simulations. There were no new human or camera trials.

| Fixture | Original OCR | Guided OCR |
| --- | --- | --- |
| 40-question exam, word error | 8.04% | 7.53% |
| Exam, matching choices | 31/33, West | 31/33, West |
| TrOCR quiz, correct centres | 20/20 | 20/20 |
| TrOCR quiz, readable choices | 399/400 | 399/400 |
| Mobile quiz, correct centres | 17/20 | 20/20 |
| Mobile quiz, readable choices | 366/400 | 383/400 |
| Mobile quiz, mean word error | 3.83% | 1.92% |
| Multi-writer collages, mean word error | 66.18% | 53.66% |
| Multi-writer collages, readable choices | 1/200 | 6/200 |
| Multi-writer collages, correct centres | 0/10 | 0/10 |

**Regular exam.** A disposable WSL case issued the regular English mock
paper to three centres. The West copy was rendered in Ink Free as four
JPEG pages. The authenticated handwriting API returned all 81 lines,
changed five, and took 13.31–14.84 seconds per page after loading models.
The exact transcript gave 33/33. Both OCR transcripts agreed with every
readable choice. New cases have random salts, so runs can differ.

**Quiz.** Twenty pages cover ten centres, each clear and softened, using
Ink Free and Segoe Script. The mobile comparison uses its own image reads
with no TrOCR text. Neither configuration named a centre for the unissued
original, mixed, unrelated or blank controls. No wrong readable choice
was recorded on the twenty issued pages. These are simulated fonts.

**Stress test.** Ten new quiz collages and two controls used the E16
generator, existing GNHK word crops from many writers and four font
substitutions per page. GNHK attribution and dataset details are in
`eval/e16_real_handwriting.py`. No images are distributed. Neither
the mixed nor the original collage received a centre. The guide improved
word error on all ten issued pages but no page reached the required
15/20 choices. This is a development benchmark, not an independent
estimate for handwritten exam photos. Unreadable or missing instructions
still require review. A future incorrect OCR reading can produce a false lead.

## Repeat from the repository root

~~~powershell
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m eval.e19_case /mnt/c/Windows/Fonts/Inkfree.ttf --guided
.venv/Scripts/python.exe -X utf8 -m eval.e20_guided --fonts C:/Windows/Fonts/Inkfree.ttf C:/Windows/Fonts/segoesc.ttf
.venv/Scripts/python.exe -X utf8 -m eval.e20_guided ../datasets/gnhk C:/Windows/Fonts/Inkfree.ttf
.venv/Scripts/python.exe -X utf8 -m eval.e20_guided --replay
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m pytest -q tests/test_guided.py
~~~

The model comparisons require the optional local TrOCR files. Ignored
`outputs/e20/` contains case.json, fonts.json, collages.json and the
numbered paired OCR readings for collage replay. Replay skips inference.
Never put user transcripts or real exam images in the evaluation fixtures.
The earlier [E19 report](HANDWRITING_TEST.md) uses a separately issued case.
Local development probes and the synthetic collage images are grouped
under `outputs/e20/scratch/`. Use the eval modules above for new runs.
The [handoff](../HANDOFF.md) includes the browser and desktop checks.
