# Layered marks | Implementation and results
> **17 December 2026 · Work in progress.** Read [the current handoff](../HANDOFF.md)
> and [classroom notes](CLASSROOM.md) before using this earlier release guide.
> The new multi-centre wording rule requires full agreement on readable
> choices. Electron and handwriting UI integration is unfinished.

The spacing method covers photographs in English and Hindi. A second, optional
layer encodes a centre through the wording of questions. Generate pairs locally
for English or Hindi, or provide your own pairs. No external language service
receives the paper.

See [advanced watermarking](ADVANCED.md) for version 4, offline assessment,
photo recovery and interleaving checks. The E9–E11 results below describe
the earlier integration. E11 intentionally exercises the single-edit generator.

## Try a case

1. Start the app as described in the README. Download an English or Hindi paper
   and centre list on Prepare copies. Select **Spacing + automatic grammar**,
   then **Review wording**. The original file needs no alternatives.
2. Review the original and alternative versions together. Confirm only after
   checking the answer key, meaning, difficulty, marks, timing and accessibility.
   Clear a question's checkbox to exclude it. Confirm the remaining set once.
   Enter a new, high-entropy secret, save it privately and generate the PDFs.
3. Keep the ZIP private. Give each centre only the corresponding PDF. The
   original and layout stay in the local case directory.
4. In Trace a leak select the case, enter its secret and paste transcribed or OCR text.
   You can also add JPEG or PNG photos. A single page
   may have too few readable pairs for wording alone. Try again with only two questions.
   The short transcript should produce no lead.

New distribution PDFs are 600 dpi page images. They have no selectable text
or embedded word coordinates. Retyping or OCR can retain the chosen wording.
The review panel counts selected choices by their starting page. It recalculates
when you exclude a question. Meeting the minimum does not guarantee detection.
The page must still contain enough distinct, intact, unambiguous readings.

Submit up to ten images and up to ten text fragments from one copy. The
authenticated API accepts repeated photo and text multipart fields. Only
investigators can analyse and read results. Only preparers can preview wording
and issue papers. The result contains per-channel evidence, file and text
hashes, the operator threshold and an ID for history and report retrieval.
Pasted evidence is never saved as text. Avoid putting private text in the
report note, which is stored. Images with a spacing match can have overlays.

## Automatic grammar

See [the original questions and generated alternatives](GRAMMAR_EXAMPLES.md)
for a side-by-side review of both mock papers and the skipped items.

For example, the rule for two coordinated tasks converts “Name three insects
and give two examples of their habitats. [4]” to “Name three insects. Give two
examples of their habitats. [4]”. Other rules move a word limit to the front
or change a Hindi connector after an imperative. Each edit is deterministic.
The rules avoid free-form paraphrases and skip detected quotations, language
exercises, negation, options and some mathematical expressions. These filters
are incomplete. A shared condition can still change scope. Review before use.

The generator preserves the original list, checks numbers and bracketed marks,
limits word-count changes to at most four words and at most a third of the source
length, and drops changes with different line counts or insufficient distinctive
context. Normal layout and code-distance checks still run during issuance.
The automatic mode drafts from the original questions even when the uploaded
JSON contains alternatives. Choose supplied wording to use those instead.

Both API endpoints accept multipart `automatic=true`. Inspect returns
`pairs`, `skipped`, and coverage information even below the minimum.
Prepare regenerates deterministically. The browser sends `approved_pairs` as
an ordered JSON subset of the exact inspected pairs. Changed entries fail
validation. Omitting that field in a direct API call selects all eligible
pairs. The private saved case contains the selected readings and
`grammar_version=1`. Investigations use the saved readings even after rule
changes. Previously issued cases retain their original text matching rules.

## Supplied wording

Start with [layered.json](../data/mock_papers/layered.json). Keep the usual
questions array and add an alternatives array of equal length. Each entry
is a complete second version of the corresponding question or null to leave
that question alone. For example, a prompt asking students to describe a
process could instead ask how it works and request the same explanation.
Keep quoted passages and evaluated language intact. Use spacing only if
the same wording is required for everyone.

* Each pair must preserve numbers and bracketed marks as detected by a basic
  pattern check. This cannot catch every change to quantities or meaning.
* Each reading needs at least two distinct four-word sequences unique to that
  reading in the paper. Sequences can overlap. Both readings must occupy the
  same page and line numbers with the installed fonts. Adjust or omit failing
  pairs. Keep fonts and the rendering environment stable between runs.
* With 8 centres the theoretical minimum is 14 readable choices. With 200 it
  is 19 and with 5,000 it is 24. These are best-case counts with no errors.
  Leave headroom for missing, conflicting or incorrectly recognized phrases.
  The sample has 40 pairs across three pages. One page may be too short on
  its own, especially for large centre lists.
* The app checks for close codes before issuing files. A failed check needs
  more independent pairs. Avoid repeated key trials to force a marginal case.

## Decision rule

GitHub v2 spacing cases and v3/v4 layered cases use a random 16-byte salt
with scrypt. The key drives the existing spacing signs and a separate HMAC
domain for each centre's binary choices. The service writes neither the
case key nor a password verifier for new cases. The local 32-character
legacy cases still use their original derivation and verifier. Never reuse
example secrets for real material.

Preparation renders a reference for each chosen combination before adding the
spacing offsets. At investigation time OCR selects visible variants without
using the candidate list. An unrecognized variant defaults to the original for
layout reconstruction and contributes no wording vote. OCR errors can therefore
reduce the spacing signal too. The reference must be rendered in a matching
environment. Spacing-only cases use their saved master.

The wording decoder normalizes Unicode, case and punctuation, omits standalone
numbers and counts distinct matching four-word sequences. At least two sequences
must support a version. In automatic mode a single unique four-word window can
instead be confirmed by its exact five-word extension, for example when only
the last verb changes. If both readings qualify the choice is ignored. Each
choice contributes at most one vote, even if copied many times. At least two
readings of each kind must be present to avoid treating the all-original or
all-alternative source as an issued copy.

For m matches across n observed choices and N centres, the reference statistic is
`min(1, N × sum(comb(n, k) for k=m..n) / 2**n)`. This uses a fair independent
wrong-code model. A lead also requires a gap of at least three votes over the
runner-up, no second significant match and no conflicting long exact section
when the winner has mismatches. The section check is a heuristic over visible
questions in source order. It can miss interleaved or uneven mixtures.

The advanced build also requires at least 90% wording agreement for a wording
lead. It screens for interleaved copies and conflicting fragment winners.
Newly issued cases check proposed leads against an archived page.

The operator sets the family threshold (default 0.001). Spacing-only cases
use the upstream decision. For layered cases each channel receives half of
the threshold, even when only a transcript is supplied. The displayed overall
value on acceptance is twice the smaller passing p-value, capped at one.
The spacing test uses the upstream dynamic program over paired signs, with
conservative grid rounding. Wording uses a binomial tail. These are model-based
statistics. They do not measure guilt or real-world error rates.

All images use a shared OCR-derived reference. Grouping occurs before centre
scoring. Repeated phrases count once. The decoder never joins the last words of
one fragment to the first words of another. A choice showing both versions
is erased. Two such contradictions veto attribution. If significant channel
winners disagree or the photo decoder flags incompatible images, the layered
decision abstains. Word-only leads do not get a spacing overlay. The shared
reference assumes one copy. Test suspicious mixtures as separate cases too.

## Measurements on 2026-12-17 at the earlier integration checkpoint

E9 used 200 candidate centres, 100 trials per scenario per seed, seeds 20261031
and 20261032, and a different public test key per seed. Each run sampled the
first 100 centres in order. The mixed cases join two different centres at
question 20. The first seed informed the conflict check. Both seeds informed the
final review. These are controlled simulations on one paper.

| Transcript scenario | Correct leads | Withheld | Other leads |
| --- | ---: | ---: | ---: |
| Verbatim | 200 | 0 | 0 |
| Punctuation removed, uppercase and reflow | 200 | 0 | 0 |
| Questions shuffled | 200 | 0 | 0 |
| Random 24 questions | 200 | 0 | 0 |
| Three choices reversed | 199 | 1 | 0 |
| Random 10 questions | 0 | 200 | 0 |
| Half from each of two centres | — | 200 | 0 |
| All-original source | — | 200 | 0 |
| Code outside the issued set | — | 200 | 0 |

E10 took page two, eight candidate centres, two seeds and two source centres.
The simulated capture uses width 1800, perspective 0.2, blur 0.8, noise 2,
JPEG quality 85 and rotation of 0 or 5 degrees. Each image had 18 readable
choices. The spacing-removed condition renders the same choices without offsets. All three variants went through the upstream image-only export before simulation.

| Simulated photo | Spacing | Wording | Decision |
| --- | --- | --- | --- |
| Layered PDF | 2/2 matches | 2/2 matches | 2/2 correct |
| Spacing removed | 0/2 matches | 2/2 matches | 2/2 correct |
| Unmarked source | 0/2 matches | 0/2 matches | 2/2 withheld |

Run `python -m eval.e9_wording` and `python -m eval.e10_layered` from the
repository root. Raw rows go to ignored outputs/e9 and outputs/e10 directories.
The existing report covers earlier experiments only.

## E11 private rendering check on the two bundled papers

Run `python -m eval.e11_automatic`. With the local test fonts, 25 of 40
English questions and 26 of 40 Hindi questions had usable pairs. The remaining
questions retained their original wording and spacing protection. For each
language PyMuPDF text extraction recovered the correct centre from all eight
marked PDFs and gave no lead on the unmarked control. See
`outputs/e11/trials.jsonl`. This small test measures text recovery only.
It provides no evidence of equivalent difficulty or physical print performance.

E11 uses private intermediate PDFs before image conversion. For automatic
Hindi cases, that intermediate includes each painted word as Unicode
ActualText so readers can copy shaped glyphs and word boundaries. This relies
on the pinned WeasyPrint text stream format. The exporter checks coordinates
and word counts before adding labels. A reader that ignores ActualText may
still produce corrupted Hindi. Recheck this when upgrading the renderer.

## Limits and next experiments

A wholesale rewrite, translation, very short extract or coordinated comparison of
multiple copies can defeat attribution. Neither the six synthetic images nor the
transcript trials establish reliability on physical prints, real OCR pipelines
or previously unseen papers. The next meaningful evidence is a blind study on
held-out papers, printers and phones with unmarked controls. Include human
paraphrases, rescaling, skew, mixed sources, per-language results, and a review
of any changes to difficulty before considering real assessments.

Use the app on localhost with mock papers. Current accounts have role-level
access, so investigators can see one another's results. Case data, annotated
images and reports persist on disk. There is no per-case sharing policy or
automatic expiry. Plan for encryption, access boundaries, retention and
independent calibration before any deployment. The old archive endpoint
blocks legacy ZIPs containing the unmarked original. Authorised preparers
can still download the original separately, which is logged.
