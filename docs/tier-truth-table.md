# Tier truth-table coverage

The scoring rubric maps every combination of half-point ratings in the 1–5
scale (impact, urgency, effort) to exactly one tier. The full-table test in
`backend/tests/test_scorer.py` runs all 9 × 9 × 9 = 729 combinations against the
confirmed rubric.

## Coverage summary (default confirmed v1 rubric)

| Tier | Label | Combinations |
|---|---|---:|
| P1 | Critical / Fast-Track | 28 |
| P2 | Quick Wins | 195 |
| P3 | Strategic / Planned | 36 |
| P4 | Backlog | 117 |
| DEFER | Defer | 179 |
| DROP | Drop / Reject | 174 |
| **Total** | | **729** |

All 729 combinations currently resolve with `basis: "rule"`.

## Invariants checked by the test

- Every combination returns a valid tier, matching label, required action and
  rationale.
- Fixed impact/urgency: increasing effort never increases the score.
- All six tiers are reachable under the default rubric.
- Replacing the mid-range thresholds still maps every combination to a tier;
  the catch-all falls back to `DROP` rather than leaving a combination
  unclassified.

## Boundary reminders

- High = 4.5–5.0; low = 1.0 to less than 2.0.
- Process-map rows take precedence: low impact + high effort → DROP; P1 score
  rule; high impact + low effort → P2; high impact + high effort → P3; low
  impact + low urgency → P4.
- Mid-range policy order: score ≥ 3.0 → P2 (effort < 4.5) or P3; score 2.25 to
  less than 3.0 → P4 Backlog; score 1.5 to less than 2.25 → DEFER; otherwise
  DROP.
