# Creditworthiness Assessment Specification (as implemented: rules-v1.0)

> **Status:** Implemented in `backend/app/modules/assessment/` (engine: `engine.py`, configuration:
> `rules_config.py`). Experimental, rule-based and **not statistically validated**. It is **not a credit score**,
> and CreditPro is not a lender. There is no machine-learning component (pre-ML phase).

## 1. Principles (enforced in code and tests)

1. **Two separate outputs.** Profile Confidence and Financial Activity are separate database columns, separate
   API objects and separate UI cards. They are never combined into a single number.
2. **Missing evidence is not negative.** It lowers Profile Confidence only, and every explanation says so.
3. **No repayment history means `UNAVAILABLE`, not negative.**
4. **Only VERIFIED evidence counts financially.** Pending, rejected and withdrawn entries never change
   financial figures.
5. **No double counting.** Invoices (`ACTIVITY`) and bank or GST summaries (`SUMMARY`) are never added to
   income or spending. Only `CUSTOMER_PAYMENT` and other `CASH_INFLOW` entries count as money in.
6. **Bill consistency does not prove affordability.** Obligations are shown with that caveat.
7. **Farmer seasonality.** Farm income is judged by crop cycle and season, not month by month.
8. **Reproducibility.** Every result records `calculation_version`, a SHA-256 hash of the rules configuration
   and the evidence it used.

## 2. Window

The last 365 days up to the calculation date. An entry counts if its period overlaps the window. An amount
spanning several days is spread evenly by day, and only the share inside the window is counted.

## 3. Profile Confidence (bands: LOW < 40 ≤ MEDIUM < 70 ≤ HIGH)

The 0–100 points are an internal breakdown shown for transparency only. They are not a credit score.

| Component | Max | Rule |
|---|---|---|
| Profile completeness | 10 | share of 6 profile fields present (entity, state, district, activity/sector, years active, segment details) |
| Evidence coverage | 30 | 7.5 for each of 4 areas (Income, Costs, Activity, Recurring obligations and repayments) with ≥ 1 verified entry |
| Verification | 20 | verified ÷ (verified + pending + rejected) in the window; withdrawn entries ignored |
| Document support | 15 | over verified entries: document-supported = 1, self-declared = 0.5 (basis frozen at review) |
| Freshness | 15 | share of the **4 areas** whose latest verified entry meets its category's freshness rule (scored over all areas so sparse evidence is not over-rewarded) |
| Continuity | 10 | Farmers: distinct agricultural seasons with verified evidence ÷ 3. Startups: distinct months with verified evidence ÷ 12 |

### Freshness rules (`rules_config.py`, configurable per category and segment)

- **`MAX_AGE_DAYS`:** the entry must end within N days. Startup recurring evidence uses **90 days**: customer
  payments, operating expenses, payroll, recurring bills, utilities, loan repayments and bank summaries.
- **`SEASONAL`** (crop cycles, input purchases, farm operating costs, produce sales, and farmer loan
  repayments): the entry must end on or after the start of the *previous* season.
  - The seasons come from the farmer's own verified crop cycles where recent ones exist. This is
    clarification 2: actual crop cycles take precedence.
  - Otherwise the default calendar seasons apply: Kharif Jun–Oct, Rabi Nov–Mar, Zaid Mar–Jun.
  - Regional variation is a documented assumption.

## 4. Financial Activity (verified only; no band, no score)

- **Money in:** the sum of verified `CASH_INFLOW` entries.
- **Money out:** `CASH_OUTFLOW` + `OBLIGATION` + `REPAYMENT`, each reported separately as well. This is a
  refinement of the plan, which counted only `CASH_OUTFLOW`: including bills and repayments makes the surplus
  more realistic.
- **Net surplus:** money in − money out.
- **No verified money in:** the status is `INSUFFICIENT_VERIFIED_EVIDENCE`, and money in and surplus are shown
  as "—", not ₹0 or a deficit.
- **Regularity:**
  - **Startups (monthly):** measured from the first verified income month. With fewer than 3 months the label
    is `INSUFFICIENT_DATA`. Otherwise it is `REGULAR` if income arrived in ≥ 75% of months and the coefficient
    of variation is ≤ 0.5, `VARIABLE` if income arrived in ≥ 50% of months, and `IRREGULAR` below that.
  - **Farmers (seasonal):** the share of completed crop cycles (harvested or partial loss) followed by
    verified farm income within the cycle or 120 days after it. All cycles matched is `REGULAR`; ≥ 50% is
    `VARIABLE`; less is `IRREGULAR`; no completed cycles is `INSUFFICIENT_DATA`. Crop failures are not counted
    against regularity, and harvest-concentrated income is explicitly not penalised.
- **Series:** a monthly money in/out series, plus a seasonal series for farmers.
- **Obligations:** entry count, months observed and total paid, with the affordability caveat.

## 5. Repayment

- No verified `LOAN_REPAYMENT` entries: `UNAVAILABLE`, explained as not negative.
- Otherwise `OBSERVED`: a count of payments made on or before the due date and after it. This is descriptive
  only; no penalty score is applied.

## 6. Snapshots

- When an administrator's decision changes the result, a snapshot is written in the same transaction as the
  decision (`assessment_snapshots`).
- It stores the calculation version, configuration hash, window, both outputs (separate columns), repayment,
  explanations, the evidence references and the triggering review.
- A SHA-256 of the substantive result (excluding the calculation date) prevents duplicates when nothing changed.
- The live view always recomputes. It can differ from the last snapshot because time passing affects freshness.
- While core consent is withdrawn, no live assessment is produced (403 for the borrower; `live: null` for
  admins), but snapshots remain visible.

## 7. Known limitations

- The thresholds and weights are design assumptions. They have **not been calibrated** against outcome data.
  For example, a single verified, document-supported income entry with a complete profile can reach the
  MEDIUM band because the quality components (verification, document support) are ratios.
- The season boundaries are national approximations.
- Verification decisions are evidence-quality labels, not credit outcomes. A future, separately consented ML
  phase would need a defined target variable, suitable real data, validation and fairness evaluation.
  `users.is_synthetic` excludes demo data from any such dataset.
