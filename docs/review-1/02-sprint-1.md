# CreditPro: Sprint 1 Backlog and Work Record

**Sprint goal:** a working end-to-end MVP: accounts and consent → profile → evidence with encrypted documents →
admin verification → rule-based assessment with history, all tested and demonstrable with synthetic data.

**Sprint dates:** 18 December 2026 to 8 January 2027. Development recorded in Git so far ran 18–21 Dec 2026.

## 1. Sprint backlog (as delivered)

| Module | Scope | Commit | Date | Git author | Tests added |
|---|---|---|---|---|---|
| Foundation | Project skeleton; PostgreSQL models and migrations | `8276699`, `29fc3ad` | 18 Dec | ananyakumar05 | database model tests |
| M0 | Auth, consent, onboarding fixes; proxy; rate limiting; restore consent | `e5ed45c` | 20 Dec | ananyakumar05 | auth, consent, onboarding |
| M1 | Append-only audit log; synthetic flag | `192bc8f` | 20 Dec | ananyakumar05 | 8 |
| M2 | Evidence registry, API, borrower evidence UI | `4286cc3` | 20 Dec | ananyakumar05 | 11 |
| M3 | Encrypted document upload/download | `c0e6827` | 20 Dec | ananyakumar05 | 11 |
| M4 | Verification workflow; admin screens; resubmission | `530118a` | 20 Dec | ananyakumar05 | 7 |
| M5 | Rule-based assessment; snapshots; progress; profile edit | `a7fcbea` | 20 Dec | ananyakumar05 | 29 |
| M6 | Synthetic seed; end-to-end journey test; screenshots | `2bffead`, `306b5e0` | 20–21 Dec | ananyakumar05 | 2 |
| M7 | Documentation and Review 1 packet | `306b5e0` | 21 Dec | ananyakumar05 | – |
| Research | Base paper study, rule experiments, article draft, carbon test log | not in the commits above | 22 Dec | – | – |

Detailed notes per module: [`docs/dev-notes/DEVELOPMENT_LOG.md`](../dev-notes/DEVELOPMENT_LOG.md).

## 2. Remaining Sprint 1 tasks (23 Dec – 8 Jan)

| Task | Owner | Due | Status |
|---|---|---|---|
| Read the base paper in full and confirm it with the guide | | | To do |
| Create the MS Planner board from the product backlog | | | To do |
| Hold daily stand-ups and record them | | | To do |
| Review and correct the initial research article | | | To do |
| Decide the fix for confidence rising too fast on one entry | | | To do |
| Agree the retrospective as a team | | | To do |
| Complete and sign the validation form and handbook | | | To do |
| Rehearse the demo and the 20-minute presentation | | | To do |

## 3. Individual contributions

The rubric grades each student individually on their own contribution. The record below is what Git shows; it
must not be edited to show work someone did not do.

| Member | Work shown in Git | Can explain and demo |
|---|---|---|
| [TO COMPLETE: name, reg. no.] (Git author `ananyakumar05`) | All commits, M0–M7 | [TO COMPLETE] |
| Pronoy [TO COMPLETE: surname, reg. no.] | No commits recorded. The implementation plan originally assigned M3–M6 to this member; at the team's request these were reassigned on 20 Dec 2026 | [TO COMPLETE: agree and record this member's actual Sprint 1 contribution (e.g. requirements, testing, review) and Sprint 2 module ownership] |
| [TO COMPLETE: third member, if any] | – | – |

## 4. Daily scrum record

No daily scrum notes were kept from 18 to 22 December. From 23 December, use
`Daily Scrum Record - CreditPro (to fill).docx` and fill it **only** from real meetings.

## 5. Review 1 presentation plan (20 minutes)

| Min | Segment | Presenter |
|---|---|---|
| 0–2 | Problem, users, vision (SDG 8.10) | [TO COMPLETE] |
| 2–5 | Architecture: modular monolith vs alternatives; HLD | [TO COMPLETE] |
| 5–7 | LLD: decision transaction, documents, assessment engine | [TO COMPLETE] |
| 7–15 | Live demo: borrower journey → admin review → assessment | [TO COMPLETE] |
| 15–17 | Tests (90 passing), test cases, defects found | [TO COMPLETE] |
| 17–18 | Retrospective, TRL 3 declaration, next sprint | [TO COMPLETE] |
| 18–20 | Questions | All |

Demo script: [05-demo-script.md](05-demo-script.md).
