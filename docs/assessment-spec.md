# Creditworthiness Assessment Specification

> **Status:** Specification derived from [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md). Scoring logic is not yet implemented.

## 1. Core Principles

1. **Not a Lender:** CreditPro builds an alternative creditworthiness profile; it does not approve loans or guarantee loan approval.
2. **Transparent Rule-Based Engine (MVP):** Every score or indicator must map directly to explicit, inspectable rules and human-readable explanations.
3. **Separate Profile Confidence from Financial Assessment:**
   - **Profile Confidence:** Reflects completeness, recency, consistency, and administrator verification status of submitted evidence.
   - **Financial Assessment:** Reflects observed financial capacity and activity (e.g., inflows, operating/input costs, surplus stability) based on verified evidence.
4. **Missing Evidence Is Not Negative Financial Behaviour:**
   - Absent or unsubmitted evidence reduces **profile confidence**, not financial integrity.
   - Missing evidence must never automatically be treated as missed repayment or financial risk.
5. **First-Time Borrowers:**
   - When no repayment history exists, repayment behaviour must be marked **`unavailable`** (neutral/not evaluated), never penalized as negative.
6. **Honesty & Validation:**
   - No rule-based formula may be presented as scientifically or statistically validated without empirical data and formal evaluation.
   - Any simulated/demo data used during development or reviews must be clearly labeled as simulated.

## 2. Segment Extensibility

The assessment module will separate shared cross-segment rules (verification rate, recency, consistency) from segment-specific evidence adapters (`Farmer` seasonal cycles vs. `Startup` recurring revenue/operating expenses) so additional segments can be added cleanly later.
