# E6 results - false matches and large centre lists (SIMULATION)

Accepted = family-wise p < 0.001. English and Hindi, 6 photo conditions, full pages and 12- / 6-line crops.

## Innocent photos

| photo | candidates | photos | readable and scored | accepted (false match) | 95% CI on scored |
|---|---|---|---|---|---|
| unmarked page | 200 | 2000 | 1985 | 2 | 0.03-0.37% |
| unmarked page | 5000 | 2000 | 1985 | 0 | 0.00-0.19% |
| copy of an unlisted centre | 200 | 2000 | 1992 | 1 | 0.01-0.28% |
| copy of an unlisted centre | 5000 | 2000 | 1992 | 1 | 0.01-0.28% |
| **all** | 200 | 4000 | 3977 | 3 | 0.03-0.22% |
| **all** | 5000 | 4000 | 3977 | 1 | 0.00-0.14% |

## The same photos against 25 separate lists of 200 centres

One fixed list reuses the same centres on every photo, so one unlucky centre can repeat. 25 disjoint lists average over that.

| accept below p | allowed rate | lists checked | false matches | observed rate |
|---|---|---|---|---|
| 0.05 | 0.05 | 99425 | 4555 | 0.045813 |
| 0.01 | 0.01 | 99425 | 911 | 0.009163 |
| 0.001 | 0.001 | 99425 | 78 | 0.000785 |
| 0.0001 | 0.0001 | 99425 | 5 | 0.000050 |

False matches on the fixed list by (language, page, centre): {('en', 2, 117): 1, ('en', 0, 156): 1, ('en', 1, 133): 1}

## Is the p-value honest?

Share of scored innocent photos whose p-value for one fixed, uninvolved centre falls below each level. An honest p-value gives at most the level itself.

| level | observed | expected count | observed count |
|---|---|---|---|
| 0.5 | 0.4923 | 1988 | 1958 |
| 0.1 | 0.0935 | 398 | 372 |
| 0.05 | 0.0485 | 199 | 193 |
| 0.01 | 0.0126 | 40 | 50 |

## Genuine photos

| photo | candidates | n | correct and accepted | accepted but wrong | rejected |
|---|---|---|---|---|---|
| full page | 200 | 120 | 120 (100%) | 0 | 0 |
| full page | 5000 | 120 | 120 (100%) | 0 | 0 |
| 12 lines | 200 | 120 | 119 (99%) | 0 | 1 |
| 12 lines | 5000 | 120 | 118 (98%) | 0 | 2 |
| 6 lines | 200 | 120 | 113 (94%) | 0 | 7 |
| 6 lines | 5000 | 120 | 113 (94%) | 0 | 7 |
