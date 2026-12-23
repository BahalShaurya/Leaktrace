# Handwriting and usability priorities

> **Status, 22 December 2026.** Built: rewritten-question matching and question order as a mark
> ([details](REWRITTEN_COPIES.md)), page rotation, progress and stop, blur warning, second reading of unclear lines
> with both readings offered, theme switch, key check, reasons for a disabled button. Tested and rejected: enlarging or
> sharpening unclear lines for the quick reader (37.7% to 38.6% of words, 24 pages worse). Still open: photo beside
> each line, moving the quiz's wording choices, multiple-choice option order, dashboard, history filters, password
> change, Hindi handwriting, installer.

## Priority 1 · Recognise rewritten questions and diversify watermarks

First, test whether a local comparison of question meanings can flag a
possible exam leak after paraphrasing. Show the related questions for
review and keep source attribution separate. See the [rewrite
experiment](#when-someone-rewrites-a-leaked-paper). Only surviving
centre-specific evidence may identify an issued copy.

In parallel, evaluate independent marks that can survive grammar changes.
Start with approved question, subquestion and multiple-choice option
orders, preserving dependencies and answer keys. Later, test equivalent
numbers and scenarios with teacher review for difficulty and correctness.
Compare rewrites, reordering, crops and mixes on mock papers, including
unrelated controls. A rewrite can still remove all distinguishing evidence.
Keep these experiments out of live decisions until validated and approved.

Review of branch `upgrade/handwriting-followups` at 2677723 on 18 December
2026. These are proposed changes. The app and scoring rules are unchanged.

## What to measure

Aim for at least 80% of reference words correctly aligned before manual edits,
with 90% as a stretch target. Report word error rate separately so extra
invented words are counted. Compare the same pages before and after guidance.
Track correct, missing and wrong wording choices, correct centre matches,
false leads, inconclusive cases, review time and how many edits were needed.

The [E20 regular exam](PAPER_GUIDED_OCR.md) used a computer font. It had
7.53% word error and recovered 31/33 choices. Its results do not establish
accuracy on a person's handwriting.

### Diagnostic on the ten difficult E20 mock pages

| Input | Exact words aligned out of 1,230 | Instruction words aligned out of 200 | Readable choices out of 200 | Copies traced |
| --- | ---: | ---: | ---: | ---: |
| Original reader | 478 (38.9%) | 60 | 1 | 0/10 |
| Current guidance | 624 (50.7%) | 72 | 6 | 0/10 |
| Perfect text with Name/List removed | 1,130 (91.9%) | 100 | 100 | 0/10 |
| Perfect text with both instructions removed | 1,030 (83.7%) | 0 | 0 | 0/10 |

For the first two rows replay `outputs/e20/0.json` through `9.json` with
`PaperGuide(*exercise()).review(rows)`. Compare raw_lines and lines with
`questions(CENTRES[i])`. Lowercase and extract [a-z0-9]+ tokens. Use
minimum word edit distance, preferring more exact matches on ties. Count
matched Name/List and give/state tokens. Run `trace` on each transcript.
The last two rows are controlled deletions from known text, without OCR.
This quiz requires at least 15 of 20 choices per copy. An isolated verb
does not establish a choice without enough surrounding phrase evidence.

## Handwriting and usability work after priority 1

1. **Give reviewers the photo beside each problem line.** Preserve line
   coordinates during detection. Show a zoomable crop, the current text
   and changed words. Provide Keep, Accept, Edit, Unreadable and Undo.
   Jump to the next uncertain line. Hide the centre until analysis.
   Keep review images in the current session. Use a stacked view on phones.
2. **Improve the same crops automatically.** Check for blur, tilt and
   cut-off lines before reading. Retry uncertain regions at higher resolution
   with different contrast and padding, including nearby context. Align
   partial lines to shared question words. Compare the two readers, retain
   contradictory evidence and never supply a missing instruction from the
   master. Flag disagreements for review. Show progress per page and retry
   just the failed page without discarding corrections to other pages.
3. **Test before training.** Hold out fresh synthetic examples with new
   layouts, blur, shadows and handwriting styles. Keep the ten E20 pages
   for development. Include blank, unrelated, mixed and unissued controls.
   Count any lost or flipped readable choice as a regression to investigate.
   Check false leads separately. If crops still fail, benchmark a local
   model tuned on additional synthetic lines against unchanged readers.
   Keep decision thresholds and watermark placement fixed.
4. **Simplify the rest of the app.** Guide preparation through upload,
   centre entry, wording review and export. Explain that 33 choices across
   25 questions means 33 wording decisions, with some questions carrying
   two. Allow pasting centre names. Show what blocks the next step.
   On results, explain which evidence survived and what more is needed.
   Keep technical statistics expandable. Add exam and date filters to history.
   Keep the convenience login confined to demos and offer password setup
   before shared use.

The handwriting goal is reliable automatic reading plus a short review of the
uncertain parts. Report automatic and human-reviewed performance separately.
No new human, phone or printer trials are included.

## Backlog for later development

These proposals include the additional ideas from the usability discussion.
Keep all experiments free, local and synthetic until the owner changes scope.

1. **Photo review and recognition.** Add rotate, crop, zoom, pan and a
   quality check for blur, skew, shadows, contrast, noise and missing edges.
   Link each suspect word to its image region and let the reviewer retry
   that region. Use text labels and icons alongside green for clear,
   amber for uncertain and red for conflicting. Keep the raw reading,
   individual corrections and Undo. Show page progress and estimated time.
2. **Accuracy and speed.** Compare preprocessing and recognition passes,
   align split questions, and retry uncertain instruction words with their
   neighbours. Test local fine-tuning on synthetic exam lines if needed.
   Proposed goals are 80–90% aligned words, at least 95% correct recognition
   of watermark words, and zero wrong centre leads in evaluation. Measure
   complete wording choices separately. Record latency, missed matches and
   controls alongside these goals. None is a production guarantee.
3. **Dashboard and preparation.** Show exam and copy counts, investigations,
   recent activity, local model availability and shortcuts for each role.
   Add first-use guidance, validation and a step-by-step flow for upload,
   centres, watermark review, generation and download. Preview changes
   and coverage by question and page. Support light and dark themes.
4. **Investigation and reports.** Replace “Fragment 1” with “Leaked question
   text 1” and “Add fragment” with “Add more text”. Explain that exact
   excerpts from the same copy may be combined and are optional with
   photos. Allow drag-and-drop page reordering. Show how many choices
   survived, agreed or conflicted, why a result was withheld and what
   could help. Expand question-level evidence on demand, with technical
   details and a downloadable report. Make history searchable and filterable.
5. **Robustness.** Evaluate paraphrases, repeated wording, small substitutions,
   conflicting instructions and mixtures of centres. Compare the existing
   vetoes against new approaches offline. Do not change the live thresholds
   or reposition the quiz's wording choices without owner approval.
6. **Deployment.** Add password setup for shared use, Hindi handwriting,
   a one-click Windows installer with dependency checks, and desktop
   performance tests. Recheck the web and desktop workflows after each phase.

## When someone rewrites a leaked paper

The original print photo may retain spacing evidence. A handwritten
rewrite loses that spacing. If the shared rewrite could have come from
any centre, the rewrite alone cannot distinguish the source. A copy match
also cannot establish who shared it.

On 18 December 2026 at 2677723, a text-only diagnostic used the fixed
ten-question classroom exercise with ten centres. Each original question
had two choices. The matcher required 15 intact choices. For each copy,
replace the first N questions with the same neutral paraphrases below,
join the text and call `common.classroom.trace`. This isolates wording
loss with perfect transcription. It does not measure OCR or generalise
to every exam.

| First N rewritten | Readable choices per copy | Correct centres | Inconclusive | Wrong centres |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 20 | 10 | 0 | 0 |
| 1 | 18 | 10 | 0 | 0 |
| 2 | 16 | 10 | 0 | 0 |
| 3 | 14 | 0 | 10 | 0 |
| 5 | 10 | 0 | 10 | 0 |
| 10 | 0 | 0 | 10 | 0 |

In a separate control, switching only the first Name/List instruction
to its other approved reading left 20 readable choices but caused a
disagreement on every copy. All ten results were inconclusive.

<details>
<summary>Exact synthetic paraphrases for replay</summary>

1. Identify a pair of clean energy sources. What is a benefit of each?
2. Identify a pair of plant parts. What function does each perform?
3. Which two planets are close to the Sun? Write a fact about each.
4. Identify a pair of natural water sources. How can each be used?
5. Which two metals are used in buildings? Write one property for each.
6. Identify two human organs. What is one role of each?
7. Identify two common means of transport. How is each advantageous?
8. Which two animals inhabit deserts? Describe an adaptation for each.
9. Identify two crops cultivated in India. How is each crop used?
10. Describe two methods of reducing waste. Include an example for each.

</details>

### Proposed results for a rewrite

- **Exam content**. Compare the meaning of questions against the selected
  paper locally, with similar-topic unrelated papers as negative controls.
  Show matched questions and changes to numbers, conditions or negations
  for review. A resemblance is neither authentication nor proof of a leak.
- **Source copy**. Only intact, independently observed marks may support
  a centre. Never count reconstructed phrases or semantic similarity as
  watermark votes. Request the original print photo or further exact
  excerpts from the same copy when evidence is insufficient.
- **Exam validity**. Avoid labelling an exam invalid, genuine, safe or
  compromised from a failed trace. Leave any response to the exam authority.
