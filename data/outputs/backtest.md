# Back-test of the weights

Sample: 231 in-band companies with positive EBITDA; 15 were bought in 2023-2026, 7 of them by private equity (direct or through a backed platform).

| Weighting | AUC, all deals | AUC, private equity | 90% range (private equity) |
|---|---|---|---|
| v3.1 (previous: no growth) | 0.52 | 0.56 | 0.36-0.76 |
| v4 (adopted) | 0.58 | 0.66 | 0.45-0.86 |
| growth-heavy (test) | 0.62 | 0.70 | 0.48-0.89 |
| equal (test) | 0.59 | 0.66 | 0.44-0.87 |

| Criterion on its own | AUC, all deals | AUC, private equity |
|---|---|---|
| revenue visibility | 0.37 | 0.38 |
| growth | 0.68 | 0.76 |
| strategy fit | 0.54 | 0.55 |
| size fit | 0.48 | 0.53 |
| margin quality | 0.60 | 0.63 |
| balance sheet | 0.57 | 0.57 |

## Infrastructure test (method v4.1): extra inputs, not adopted

Labels from rules only (business type plus contract terms found in the accounts text), so every company is treated alike.

| Test | AUC, all deals | AUC, private equity | 90% range (private equity) |
|---|---|---|---|
| revenue_type on its own | 0.41 | 0.46 | 0.37-0.59 |
| contract_length on its own | 0.51 | 0.47 | 0.31-0.62 |
| v4 + revenue type (10 pts) | 0.56 | 0.64 | 0.43-0.84 |
| v4 + contract length (10 pts) | 0.58 | 0.65 | 0.45-0.85 |
| v4 + both (10 pts each) | 0.56 | 0.63 | 0.43-0.83 |

Best combination: v4 + contract length (10 pts) at 0.65 against v4 at 0.66. It does not clearly beat v4, so no weight change is proposed. With 7 private equity deals the 90% ranges overlap heavily; keep the labels as information only.

AUC is the chance a bought company scores above one that was not: 0.5 is chance, 1.0 is perfect.
Caveats: few deals, so the ranges are wide; some accounts are from after the deal; trade buyers buy for their own reasons.
