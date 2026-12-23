# Handwriting test · E19 · 18 December 2026

For the later guided reader see [E20](PAPER_GUIDED_OCR.md).

Tested locally at 0f6f34a on upgrade/handwriting-followups. The active
reader was the checksum-verified full-precision TrOCR model. The app's
PP-OCRv5 detector located the lines. The paired fallback test disabled
only the optional TrOCR reader. No recognition or decision rules changed.

## Regular exam workflow

A disposable case issued the 40-question English mock paper to East,
West and North using automatic wording and normal PDF generation. The
test rendered West's wording as four simulated handwritten pages in Ink
Free. It sent each JPEG separately through the authenticated WSL
/api/handwriting endpoint and joined the returned text in page order.
The /api/decode request used only that transcript, case ID and secret.

| Input | Readable choices | Matching choices | Lead |
| --- | ---: | ---: | --- |
| Uncorrected OCR | 31/33 | 31/31 | West |
| Exact source wording control | 33/33 | 33/33 | West |

All 81 lines came back. Normalized word error rate was 8.8%, including
numbering. One line was flagged uncertain. Low uncertainty does not
guarantee accurate wording. OCR took 16.39, 12.18, 11.75 and 11.56 seconds
per page after TrOCR initialization. This was one case with a fresh random
salt. Later runs can assign different edits.

## Paired synthetic test

The ten retained mock quiz patterns were each tested at two image qualities.
Ink Free and Segoe Script alternated by centre. Each reader saw the same
pixels. The soft version was resized from 1680 × 1500 to 840 × 750,
blurred with sigma 0.95 and JPEG-compressed at quality 48. No manual
correction, filename or draw information went into tracing.

| Reader and input | Correct | Inconclusive | Wrong | Word error rate | Mean OCR time |
| --- | ---: | ---: | ---: | ---: | ---: |
| TrOCR clear | 10 | 0 | 0 | 1.88% | 5.49 s |
| TrOCR soft | 10 | 0 | 0 | 2.26% | 5.64 s |
| Mobile clear | 10 | 0 | 0 | 0.45% | 0.81 s |
| Mobile soft | 7 | 3 | 0 | 7.22% | 0.80 s |

Both withheld all four controls, covering a blank page, unrelated questions,
an unissued all-original pattern and two combined copies. Timings are local
Windows CPU observations excluding initialization. Word error rate divides
word insertions, deletions and substitutions by reference word count after
E16 normalization. Across 20 marked inputs TrOCR recovered 399 of 400
choices. The mobile reader recovered 366. Neither flagged an uncertain
line on the marked inputs despite transcription errors.

## Harder material and limits

Re-reading the two saved E16 mock collages with TrOCR gave 0/20 choices
on each. It flagged 11/14 and 12/14 lines as uncertain. These are composites
of many writers' word crops. They differ from a single writer copying an exam.

Re-scoring the 30 saved E16 TrOCR transcripts with today's quiz matcher
gave 21 pages with no readable choices, six with one, and three with two.
All were below the 15-choice minimum. Feeding exact reference text as a
positive control identified all 30. That control measures the matcher with
perfect input. It does not measure the effort or success of human correction.

The archived 172-page GNHK public handwriting evaluation yielded 58.8%
word recall for TrOCR and 40.9% for mobile, weighted by reference word
count. TrOCR had higher recall on 137 pages. Median character error was
32.6% vs 30.4%. These figures were recalculated from saved per-page scores.
No new human, camera or printer trial was conducted.

Keep transcript review enabled. The immediate issue on the composite
examples is lost wording evidence. Lowering the match threshold would
leave that problem unresolved. No change to E18 or question wording was made.

## Reproduce from the repository root

~~~powershell
.venv/Scripts/python.exe -X utf8 -m eval.e19_handwriting_check C:/Windows/Fonts/Inkfree.ttf C:/Windows/Fonts/segoesc.ttf
wsl -d Ubuntu-24.04 -- bash scripts/env.sh python -m eval.e19_case /mnt/c/Windows/Fonts/Inkfree.ttf
~~~

The paired test writes outputs/e19/trials.jsonl. The API test writes
outputs/e19/case.json. Both require the optional model to be installed.
The earlier public-dataset rows live in outputs/e16 and outputs/e16_mobile.
The exercise backend is used only as a test fixture. The removed Teacher
demo tab was left untouched.
