# Review 1 packet (9 January 2027)

Everything here is generated from the real project state on 21–22 Dec 2026. Fields only people can fill are marked
`[TO COMPLETE: …]`. Nothing has been filled on anyone's behalf.

| File | What it is |
|---|---|
| `01-product-backlog.md` | Product backlog: Sprint 1 done, Sprint 2+ proposed (copy into MS Planner) |
| `02-sprint-1.md` | Sprint backlog as delivered, individual contributions, remaining tasks, talk plan |
| `03-sprint-retrospective.md` | Retrospective draft for the team to agree |
| `04-trl-declaration.md` | TRL 3 declaration with evidence and exclusions |
| `05-demo-script.md` | Live demo steps and fallback |
| `06-submission-checklist.md` | What is ready and what is still open |
| `Architecture Document - CreditPro.docx` | SRM Architecture Document (HLD, LLD, all diagrams, database, data exchange) |
| `Functional Document - CreditPro.docx` | SRM Functional Document |
| `Functional Test Cases - CreditPro.xlsx` | SRM test-case template filled with 31 cases and actual results |
| `Sprint Retrospective - CreditPro.xlsx` | SRM retrospective template (draft) |
| `Major Project Validation Form - CreditPro (draft).docx` | Validation form: project sections filled; team, references, signatures open |
| `Project Handbook - CreditPro (draft).docx` | Handbook: description and work record filled; people and meetings open |
| `Base Paper Analysis - CreditPro.docx` | Recommended published base paper, alternatives, gap |
| `Initial Research Article - CreditPro (IEEE draft).docx` | Our own unpublished draft with preliminary results |
| `Product Backlog - CreditPro.docx`, `Sprint 1 Backlog and Plan - CreditPro.docx`, `TRL Declaration - CreditPro.docx` | Word versions of 01, 02 and 04 |
| `Daily Scrum Record - CreditPro (to fill).docx` | Blank record from 23 Dec; real meetings only |
| `Carbon Measurement Test Log - CreditPro.docx` | CodeCarbon log from 22 Dec |
| `CreditPro - Review 1.pptx` | 18-slide, 20-minute deck with speaker notes |

## Rebuilding

```bash
python3 docs/design/render_diagrams.py
```

```bash
python3 docs/review-1/build_review_packet.py
```

```bash
python3 docs/review-1/build_research_docs.py
```

```bash
python3 docs/review-1/build_deck.py
```

The packet script reads the faculty templates from `review 1/`, which is kept out of Git.

**Note:** `review 1/deliverables/` holds an older draft packet written before evidence, verification and
assessment existed. It is out of date; use this folder instead.
