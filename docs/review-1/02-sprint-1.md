# CreditPro: Sprint 1 Backlog and Work Record

**Sprint goal:** a working end-to-end MVP: accounts and consent → profile → evidence with encrypted documents →
admin verification → rule-based assessment with history, all tested and demonstrable with synthetic data.

**Sprint dates:** [TO COMPLETE: official Sprint 1 start and end dates]. Development recorded in Git ran
18–21 Dec 2026.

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
| M6 | Synthetic seed; end-to-end journey test; screenshots | `2bffead` + M7 commit | 20–21 Dec | ananyakumar05 | 2 |
| M7 | Documentation and Review 1 packet | M7 commit | 21 Dec | ananyakumar05 | – |

Detailed notes per module: [`docs/dev-notes/DEVELOPMENT_LOG.md`](../dev-notes/DEVELOPMENT_LOG.md).

## 2. Individual contributions

The rubric grades each student individually on their own contribution. The record below is what Git shows; it
must not be edited to show work someone did not do.

| Member | Work shown in Git | Can explain and demo |
|---|---|---|
| [TO COMPLETE: name, reg. no.] (Git author `ananyakumar05`) | All commits, M0–M7 | [TO COMPLETE] |
| Pronoy [TO COMPLETE: surname, reg. no.] | No commits recorded. The implementation plan originally assigned M3–M6 to this member; at the team's request these were reassigned on 20 Dec 2026 | [TO COMPLETE: agree and record this member's actual Sprint 1 contribution (e.g. requirements, testing, review) and Sprint 2 module ownership] |
| [TO COMPLETE: third member, if any] | – | – |

## 3. Daily scrum record

No daily scrum notes were kept during the sprint. The table is left for the team to fill **only** from real
meetings; do not back-fill entries that did not happen.

| Date | Present | Done since last | Next | Blockers |
|---|---|---|---|---|
| [TO COMPLETE] | | | | |

## 4. Review 1 presentation plan (20 minutes)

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
