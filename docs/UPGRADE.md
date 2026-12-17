# LeakTrace upgrade review | 17 December 2026
> **17 December 2026 · Work in progress.** Read [the current handoff](../HANDOFF.md)
> and [classroom notes](CLASSROOM.md) before using this earlier release guide.
> The new multi-centre wording rule requires full agreement on readable
> choices. Electron and handwriting UI integration is unfinished.

The subsequent local upgrade is documented in [ADVANCED.md](ADVANCED.md).
It builds on the integration recorded here. See that guide for current
coverage, remaining risks, new case dependencies and E12–E13.

## What changed on GitHub

Compared the [new main commit](https://github.com/BahalShaurya/Leaktrace/commit/c41bc1a)
with 3cc7755 and the preserved local automatic-grammar checkpoint 27aacf1.
Both remote branches pointed at c41bc1a when fetched. The GitHub version
replaced the sampled null with a dynamic program over independent signs,
added roles and a chained activity log, switched distribution to 600 dpi
image-only PDFs, combined several photos and added investigation history,
PDF reports, a print kit, Windows startup and CI. It had no wording layer.

| Finding | Integrated behaviour |
| --- | --- |
| Spacing disappears on retyping | Optional offline English and Hindi alternatives, including supplied pairs |
| Few readable pairs on a page | Live counts by page and minimum for the selected roster and server threshold |
| Partial leaks across several messages | Pool distinct readings across up to ten text fragments and ten photos |
| Repeated or contradictory text | Count a wording choice at most once. Multiple contradictions invalidate a lead |
| Changed wording affects word positions | Reconstruct one shared layout from observed readings before combining measurements |
| Two tests can increase false positives | Split the threshold between spacing and wording. Disagreement vetoes a match |
| Old archive can expose the master | Block v1 ZIP downloads. Preserve logged original access for preparers |
| New account and reporting workflow | Apply role checks to all new routes. Save text hashes, layer evidence and reports |
| Local and remote scripts shared E6–E8 labels | Retain upstream numbering and move wording experiments to E9–E11 |

## Why some settings stayed unchanged

The upstream [dense-mark trial](../outputs/e8/e8_tables.md) found 16 of 24
nominal three-line crops at 0.30 pt with dense marks and 12 of 24 with the
existing method. Under hard conditions dense 0.30 also named one wrong centre.
The current app keeps the original scheme. The [harder photo study](../outputs/e7/e7_tables.md)
found only 4 of 24 matches at 15 px motion blur. Additional poor photos
sometimes weakened results. A quality filter needs independent calibration.
The [false-match study](../outputs/e6/e6_tables.md) still found false leads.
Do not use a score as a disciplinary decision.

## Local verification

- Unmodified c41bc1a passed 67 tests. The integrated suite passed 87.
- The browser test used disposable accounts and cases on localhost. It covered
  login, highlighted alternatives, exclusion, a three-page coverage preview,
  a marked image-only ZIP, short transcript rejection, positive photo tracing,
  history and downloading the saved report. It checked desktop and phone widths.
- The layered API test joined two individually inconclusive transcripts.
  It also used two page images and checked conflicting text against a photo.
- E9 ran 1,800 simulated transcripts. E10 ran six simulated photos after
  image conversion. E11 checked 18 private pre-conversion renders. See
  [methods and results](LAYERED.md). No physical printer or phone was used.
- GitHub's E1–E8 results were inspected from the repository. They were not
  independently reproduced as part of this integration.

## Earlier priorities at the integration checkpoint

1. Run the print kit and use held-out phone photos in both languages. Measure
   rejection, correct detection and false leads separately for each channel.
2. Evaluate motion blur, uneven mixtures and paraphrases on new papers. Compare
   quality filtering to the unchanged decision rule before altering defaults.
3. Review generated wording with subject teachers. Determine whether a tested
   topic, answer constraint or difficulty changes. Exclude questionable pairs.
4. For institutional deployment, scope cases by team, enforce retention, protect
   data at rest and anchor audit digests outside the application host.
