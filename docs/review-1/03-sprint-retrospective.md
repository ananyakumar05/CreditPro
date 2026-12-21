# CreditPro: Sprint 1 Retrospective (draft)

Drafted from the development log and Git history. **The team must discuss, edit and agree it in a real
retrospective meeting**; until then it is a draft, not a record of that meeting. The same content is in
`Sprint Retrospective - CreditPro.xlsx` (SRM template).

| What went well | What went poorly | Ideas | Actions |
|---|---|---|---|
| All Sprint 1 modules (M0–M6) delivered as vertical slices: API, UI and tests together | All commits were authored by one developer; the planned module split with the second member did not happen | Frontend component and Playwright end-to-end tests for decision forms | Agree and record Sprint 2 module owners before work starts |
| Each module ended with tests, a migration round trip and a browser check | Two assessment rules needed recalibration after browser checks (freshness, money out) | Calibration session with the guide / domain experts | Book a guide review of `assessment-spec.md` §7 and record decisions |
| Security built in from the start (CSRF, RBAC, consent gate, encryption, audit) | A UI bug (reject note carried into verify) was only found during screenshots | Keep daily scrum in OneNote / MS Planner from day one | Set up the MS Planner board with the Sprint 2 backlog |
| Profile Confidence and Financial Activity kept separate end to end | No daily scrum notes or Planner board during the sprint | Give each member whole modules so contributions are demonstrable | Add a Playwright smoke test before new UI work |
