# Rewritten copies: matching questions and question order

Added 22 December 2026. Simulated and hand-written test data only.

## What it does

- **Which exam?** `common/rewrite.py` compares a leaked text with the exam question by question, using shared
  meaning-bearing words. It works on running text without punctuation or numbers. The result lists the matched
  questions beside the leaked text and flags changed numbers or negations. It never points to a centre, needs the
  right exam key, and only question numbers and scores are saved, never the wording.
- **Which centre?** `common/order.py` gives every centre the questions in its own keyed order. The order survives
  rewriting. If k questions of one part are read in order, an unrelated centre agrees with chance 1/k!. The bound is
  N / (k1! k2! ...) over N centres. One clear question out of place withholds the result.
- Questions move only inside their part (`Part A`, `Part B` on a line of its own, or `"sections"` in JSON).
- The preparer downloads the answer order (`/api/prepare/<case>/order`) to mark each centre's scripts.
- Spacing, wording and order split the same error budget: 0.001 in total, whatever the number of layers.
- Photos: each centre has its own page layout, so the app ranks centres by which questions are printed next to each
  other and measures the spacing on up to 12 layouts. Every centre still pays for the whole list.

## How many questions have to stay in order

| Centres | One part | Two parts of five |
| --- | --- | --- |
| 3 to 7 | 8 | 10 (all) |
| 10 | 8 | not possible |
| 50 | 9 | not possible |
| 200 | 10 | not possible |

## Measurements

| Test | Result |
| --- | --- |
| 40 rewritten questions, one at a time | 37 right, 3 missed, 0 wrong |
| 50 joined texts of 12 rewrites | 600 of 600 found, 6 wrong extras |
| 20 terse notes, written after the matcher was finished | 20 of 20 |
| 40 questions on the same topics from no exam | 5 wrongly flagged, one at a time |
| Photos, 10 centres, 8 lines or more | 60/60, same as unshuffled copies |
| Photos, 10 centres, 4 lines | 19/20, against 18/20 for unshuffled copies |
| Photos, 200 centres, 8 lines or more | 60/60, same as unshuffled copies |
| Photos, 200 centres, 4 lines | 17/20, against 19/20 for unshuffled copies |

Photo rows repeated on 23 December with 20 photos per setting (`outputs/e23.txt`); the first run had 5. No wrong centre.

### From a rewritten paper to a centre (E25, 23 December)

200 centres, all three marks, 200 trials per row, through the app's own tracing code. Every trial has a new key and centre,
but all share the same rewrites. No wrong centre in 2,600 trials. Results: `outputs/e25.txt`.

| Leaked text | Right centre | Withheld |
| --- | ---: | ---: |
| Retyped word for word; all 40 rewritten; notes on 20 questions | 200 each | 0 |
| 24 / 16 / 12 / 10 / 8 of the 40, rewritten | 197 / 197 / 196 / 179 / 0 | 3 / 3 / 4 / 21 / 200 |
| Two neighbouring questions swapped | 33 | 167 |
| Rearranged; half of each of two copies; original order; unlisted centre | 0 | 200 each |

Random orders of 8 questions fitted a listed centre in 0.49% of 200,000 tries; the bound is 0.50%.

Run `python -m eval.e21_rewrite`, `python -m eval.e23_shuffle 20` and `python -m eval.e25_order` (the last two in WSL). One author wrote the matcher and the rewrites,
and the step for leftover sentences was designed on the first 40, so expect lower scores on other people's wording.

## Limits

- A leaker who also rearranges the questions removes this mark. So does leaking only a few questions.
- A rewrite that replaces every content word is not recognised. A local sentence-embedding model would be the next step.
- With 200 centres, a photo of only a few lines may trace a little less often than an unshuffled copy (17/20 against 19/20).
- Questions that refer to each other must not be shuffled. The review flags obvious cases only.
- Options inside multiple-choice questions are not shuffled yet.
