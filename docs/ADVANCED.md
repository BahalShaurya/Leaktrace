# Advanced watermarking | 17 December 2026
> **17 December 2026 · Classroom and desktop upgrade.** The handwriting reader and Windows desktop window are wired in and tested on
> synthetic data (the teacher demo tab was removed on 18 December). Plain-language summary: [DEMO_GUIDE.md](DEMO_GUIDE.md). Engineering
> notes: [CLASSROOM.md](CLASSROOM.md) and [the handoff](../HANDOFF.md).

The app can now make two independently keyed wording choices inside a single
question. It checks proposed edits offline, attempts photo restoration before
centre scoring and screens for mixed copies. A match remains a lead about
a copy. It cannot establish responsibility.

## Using the automatic layer

On **Prepare copies**, choose **Spacing + automatic wording** and review the
versions. Edit A, edit B and both edits can appear alongside the original.
A question with one safe edit has only one alternative. Excluding a question
removes every edit on that question and resets approval. The coverage count
uses the remaining choices. The count for a page uses the question's starting
page. It is a best case for an intact page.

| Bundled mock paper | Questions changed out of 40 | Two choices | Total wording choices |
| --- | ---: | ---: | ---: |
| English | 25 | 8 | 33 |
| Hindi | 26 | 9 | 35 |

Keep protected wording unchanged. Forcing 40 rewrites can affect answer keys,
difficulty and layout. Numbers in this table depend on the paper, installed
fonts and rendering stack. The spacing layer also covers unchanged questions.

### Example from English Q16

- Original asks “Explain the role of the heart in the human circulatory system and describe the path that blood follows through its four chambers. [5]”
- A splits the two commands into sentences.
- B replaces “Explain” with “Give an explanation of”.
- Both edits combine the new opening with the sentence break.

The [example tables](GRAMMAR_EXAMPLES.md#additional-readings) list all 17 dual edits.
The app screens every proposed combination. It compares digits and marks,
operators, quantity words, negations, conditions, required operations and
the order of content terms after normalizing known instruction forms.
Reading load uses word count and the count of words at least eight characters
long. The limits are a change of at most four words and one third of the
original length, and at most two long words. These are conservative editing
rules, with no psychometric validation. They do not model the time to solve
an item or the difficulty of the concepts. Hindi character counts are
especially approximate. A change to a qualifier could still alter an answer.
A teacher must check all versions against the marking scheme.

Flagged automatic edits are dropped. Supplied pairs receive review warnings.
The existing number and mark constraints still apply to supplied pairs.
The browser asks for approval. A direct API call without approved_pairs
selects all eligible items as in the earlier build.

### Compatibility and evidence

- The inspect response retains choices as a count of questions. Use slots
  for the number of independent choices. Each pair has slots, optional extra
  readings and an assessment for each alternative. Submit the unchanged
  objects for selected questions. Generation checks them against a fresh draft.
- New automatic cases use metadata version 4. The private paper retains
  grammar_version 1 for Hindi rendering and adds extra_readings for the
  second edit alone and both edits together. Supplied pairs use v3.
  Cases without extra_readings use the previous phrase index.
- Original choice indices stay unchanged. A second choice uses the high bit
  of the question index in the existing HMAC input. Each phrase must identify
  one choice independent of the other edit. A phrase specific to one of four
  versions cannot vote. A contradiction erases only the affected choice.
  Layout checks include every combination before issuance.
- Each new case keeps a private paper.json and copies.zip. A proposed lead
  triggers a reconstruction of the most populated page of the named copy.
  The decoded image dimensions and PyMuPDF image digest must match the
  archived page. This checks consistency with the issued pattern. It is
  neither a signature over the archive nor proof that the uploaded material
  came from that centre. The check cannot prevent a chance lead under the
  correct key. The server does not store a new key verifier.
- Keep fonts, renderer and private files together. A changed renderer,
  missing archive or a different secret may suppress a valid lead. The
  check covers newly issued cases with check_issued enabled. Older cases
  keep their previous behaviour, including the chance of a wrong-key lead.
  Never distribute the ZIP or the private case directory to a centre.

## E12 · Simulated photo recovery

The decoder looks for a negative peak in the real cepstrum between 6 and
24 pixels on a central crop. It tries a regularized inverse of the estimated
line blur in overlapping tiles. If no clear motion is detected and alignment
is weak, it tries sharpening. OCR matches to the master, then OCR word count,
choose the image before scoring. The expanded OCR input is capped near 22
million pixels. Each photo records which processing was used.

Run `python -m eval.e12_recovery`. The paired comparison uses the same
English spacing-only page after 600 dpi conversion, eight centres, a 1.5x
OCR pass with rotation fallback, 1600 px page width, perspective, noise
and JPEG quality 82. The comparison disables enhancement on the baseline.
It does not reproduce the earlier E7 protocol. The detector was developed
with the same simulator and some of the same seeds.

| Simulated input | Correct leads before | Correct leads after |
| --- | ---: | ---: |
| Motion of 15 px | 1/5 | 5/5 |
| Motion of 7, 11 or 19 px | 1/3 | 3/3 |
| No motion, including one defocused view | 2/2 | 2/2 |

Both unmarked controls were rejected before and after. The two unmarked controls
are too few to estimate a false-positive rate. Nonlinear motion, extreme
compression and severely cropped images can still defeat recovery.

## E13 · Interleaved transcripts

The wording screen tests whether a pair or triple can collectively account
for every observed choice with at least two exclusive contributions per
member. For k contributors, N centres and n choices, the unrelated-code
coverage bound is `2 × C(N,k) × (1 - 2^-k)^n`. The screen runs only for
bounds at most 0.05. It charges both sizes and all combinations, even when
search is limited to the 200 closest codes for pairs or 50 for triples.
This heuristic can veto a result. It never awards a lead or names contributors.
The 0.05 screen is separate from the server threshold for accepting a match.

A wording lead also needs at least 90% agreement on readable choices.
Independent fragment winners that disagree can block attribution. Duplicate
input cannot create extra votes. The existing section and contradiction
checks, channel conflict rules, preflight and probability thresholds remain.

Run `python -m eval.e13_advanced`. The 1,300 saved trials include 1,200
transcripts across the two mock papers with eight centres and 100 additional
synthetic 120-choice codes. The first 50 seeds informed the 90% rule after
a three-copy mix gave a lead with 5 of 33 choices disagreeing. The table uses
only the other 50 seeds per language. These keys are fresh, the papers and
mixing schedules are the same. Ratios refer to questions, including unchanged
ones. Each simulated mixture uses entire questions from different copies.

| Fresh trials across both languages | Explicit mixture warning | Other abstention | Single lead |
| --- | ---: | ---: | ---: |
| Intact marked transcripts | 0 | 0 | 100 correct |
| Unissued wording patterns | 0 | 100 | 0 |
| Alternating two copies | 100 | 0 | 0 |
| Every fourth question from another copy | 99 | 0 | 1 |
| Every tenth question from another copy | 62 | 0 | 38 |
| Three copies in rotation | 22 | 78 | 0 |

An explicit warning means some combination fits the evidence. The number of
actual contributors may differ. With longer synthetic three-way mixes all
50 fresh trials triggered the screen. A short paper may carry too little
information to distinguish the third contributor. Substituting identical
readings leaves no evidence of a swap. Very small substitutions can still
yield a lead for the dominant copy. The result screen and report flag
disagreements. Review the original fragments separately.

These trials use mock data only. No physical prints, cameras or student
difficulty tests were involved. Future evaluation should use unseen topics,
more languages, nonuniform motion and independently varied roster sizes.
