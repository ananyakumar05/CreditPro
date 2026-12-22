"""Build the Review 1 packet from the SRM templates and the project's real results.

Run from the repository root:  python3 docs/review-1/build_review_packet.py
Needs: python-docx, openpyxl. Reads the faculty templates from "review 1/" (kept out of Git) and writes:
  docs/testing/test-cases.md
  docs/review-1/Functional Test Cases - CreditPro.xlsx
  docs/review-1/Sprint Retrospective - CreditPro.xlsx
  docs/review-1/Architecture Document - CreditPro.docx
  docs/review-1/Functional Document - CreditPro.docx
  docs/review-1/Major Project Validation Form - CreditPro (draft).docx
  docs/review-1/Project Handbook - CreditPro (draft).docx

Nothing here invents people, attendance, signatures, references or results. Fields that only the team or the
guide can fill are written as "[TO COMPLETE: ...]".
"""

from __future__ import annotations

import copy
import re
from pathlib import Path

import docx
import openpyxl
from references import REFS
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "review 1"
OUT = ROOT / "docs" / "review-1"
IMG = ROOT / "docs" / "design" / "img"
SHOTS = ROOT / "docs" / "evidence"
TODO = "[TO COMPLETE: {}]"

RUN_INFO = {
    "automated": "pytest, 21 Dec 2026: 90 passed, 0 failed (Python 3.13.5, PostgreSQL 15.18, database creditpro_test)",
    "manual": "Browser runs on 20–21 Dec 2026, local dev servers, synthetic accounts only",
}

# --------------------------------------------------------------------------------------------- test cases
# (id, feature, test case, steps, expected, actual, status, more information / evidence)
TEST_CASES = [
    ("TC01", "F1 Registration", "Valid borrower registration",
     "Open /register. Enter full name, a new email and a strong password. Submit.",
     "Account created as BORROWER; HttpOnly session cookie set; user taken to consent capture.",
     "Account created and consent page shown. Cookie is HttpOnly (automated check).",
     "Pass", "Screens 02, 03. Automated: test_borrower_registration_sets_httponly_cookie_and_never_exposes_hash."),
    ("TC02", "F1 Login", "Valid login and session",
     "Open /login. Enter a registered email and password. Click Sign in.",
     "User signed in and routed by role (borrower dashboard or admin overview).",
     "Synthetic admin and borrowers signed in and were routed correctly.",
     "Pass", "Screen 01. Automated: test_login_logout_me_and_csrf_protection."),
    ("TC03", "F1 Login", "Login throttling after repeated failures",
     "Submit a wrong password 5 times for one account, then the correct password.",
     "6th attempt is refused with HTTP 429 and Retry-After; counter resets after a success.",
     "429 returned on the 6th attempt even with the correct password; success clears the counter.",
     "Pass", "Automated: test_login_is_throttled_after_repeated_failures, test_successful_login_clears_failure_counter."),
    ("TC04", "F1 Security", "Admin role cannot be self-assigned",
     "POST /api/v1/auth/register with a role field set to ADMIN.",
     "Account is created as BORROWER only.",
     "Role stayed BORROWER.", "Pass", "Automated: test_public_registration_cannot_self_assign_admin_role."),
    ("TC05", "F2 Consent", "Core consent required before profile",
     "After registering, try to open onboarding before accepting core consent; then accept it.",
     "Onboarding blocked until consent; optional sharing can be declined without penalty.",
     "Consent page shown first; profile creation worked only after consent.",
     "Pass", "Screens 03, 04. Automated: test_consent_policy_and_withdrawal_blocks_inactive_usage."),
    ("TC06", "F3 Profiles", "Farmer onboarding",
     "Choose Farmer. Fill farm name, district, crops, seasons, landholding, irrigation. Submit.",
     "Farmer profile created; dashboard shown with next steps.",
     "Profile created and dashboard shown.", "Pass", "Screens 05, 07. Automated: test_farmer_onboarding_and_profile_update."),
    ("TC07", "F3 Profiles", "Startup onboarding",
     "Choose Startup. Fill entity, sector, stage, registration type. Submit.",
     "Startup profile created.", "Profile created.", "Pass", "Screen 06. Automated: test_startup_onboarding."),
    ("TC08", "F3 Profiles", "Edit profile with segment locked",
     "Open Profile. Change years active. Save.",
     "Change saved; segment cannot be changed; audit records field names only.",
     "Years active changed 1 → 2 and saved; segment shown as locked.",
     "Pass", "Screen 18. Automated: test_profile_create_and_update_audit_field_names_not_values."),
    ("TC09", "F4 Evidence", "Categories are segment-specific",
     "As a farmer, open Add evidence. Repeat as a startup.",
     "Farmer sees farm categories (crop cycle, produce sale…); startup sees business ones (invoice, payroll…).",
     "Each segment saw only its own categories plus shared ones.",
     "Pass", "Screen 10. Automated: test_categories_are_segment_specific_with_field_specs."),
    ("TC10", "F4 Evidence", "Submit a structured entry",
     "Pick a category. Fill the generated form (period, amount, category fields). Submit.",
     "Entry saved as Pending; audit EVIDENCE_SUBMITTED.", "Entry saved as Pending and listed in history.",
     "Pass", "Screens 09, 11. Automated: test_create_and_read_evidence_with_audit."),
    ("TC11", "F4 Evidence", "Validation of details and periods",
     "Submit with period end before start, a negative amount, or a missing required field.",
     "HTTP 422 with field-level messages; nothing saved.", "422 returned with field messages.",
     "Pass", "Automated: test_category_and_details_validation, test_period_rules."),
    ("TC12", "F4 Security", "Borrowers cannot access each other's evidence",
     "As borrower B, request borrower A's entry ID (read, edit, withdraw, upload).",
     "HTTP 404 for every request; no data leaked.", "404 for every request.",
     "Pass", "Automated: test_borrowers_cannot_see_or_change_each_others_evidence."),
    ("TC13", "F5 Documents", "Upload supporting documents (encrypted)",
     "On a pending entry, attach a PDF, a PNG and a JPG.",
     "Files accepted; stored encrypted with random names; entry marked document-supported.",
     "Files accepted; on disk they are Fernet tokens with random names, not the original bytes.",
     "Pass", "Screen 13. Automated: test_upload_pdf_png_jpg_marks_entry_document_supported, test_files_are_encrypted_at_rest_with_random_names."),
    ("TC14", "F5 Documents", "Reject unsafe or oversized uploads",
     "Upload a .pdf that is really text, an empty file, a 6 MB file and a 4th document.",
     "422 for wrong type/empty, 413 for > 5 MB, 409 for the 4th file.", "All refused with the expected codes.",
     "Pass", "Automated: test_upload_validation_rules, test_per_entry_limit_and_duplicates."),
    ("TC15", "F5 Documents", "Download is owner/admin only and audited",
     "Download as owner, as admin, as another borrower.",
     "Owner and admin receive the file (nosniff, no-store); other borrower gets 404; downloads audited.",
     "As expected.", "Pass", "Automated: test_download_is_owner_or_admin_only_and_audited."),
    ("TC16", "F7 Verification", "Review queue",
     "Sign in as admin. Open Review queue. Filter by segment.",
     "Only pending entries, oldest first, with filters.", "Queue showed pending entries oldest first.",
     "Pass", "Screen 22. Automated: test_queue_is_pending_only_oldest_first_with_filters."),
    ("TC17", "F7 Verification", "Reject requires reason and note",
     "Open a pending entry. Click Reject. Try to confirm without a reason or note; then add both.",
     "Blocked without reason and note; with both, entry becomes Rejected and the borrower sees why.",
     "Form required both; rejection recorded and shown to the borrower.",
     "Pass", "Screens 14, 24. Automated: test_reject_requires_reason_and_note."),
    ("TC18", "F7 Verification", "Verify decision recorded",
     "Open the pending entry 'Tractor rental for land preparation'. Click Verify, add a note, confirm.",
     "Entry Verified; decision card shows note, basis (self-declared) and reviewer; snapshot written.",
     "Entry verified on 21 Dec 2026; decision card shows the note, 'self-declared at review' and the admin.",
     "Pass", "Screen 29. Automated: test_verify_and_reject_lock_entries_and_record_reviews."),
    ("TC19", "F7 Verification", "Decision form resets after cancel",
     "Open Reject, type a note, Cancel, then open Verify.",
     "Verify note field is empty.",
     "First run (20 Dec): FAIL, the reject note carried into the verify form. Fixed (openDecision resets note and reason). Retest: note empty.",
     "Pass (after fix)", "Bug found during screenshot capture; one synthetic entry kept the carried-over note (disclosed in docs/evidence/README.md)."),
    ("TC20", "F7 Verification", "No double decisions",
     "Verify an entry, then try to verify or reject it again.",
     "HTTP 409; decisions are final.", "409 returned.", "Pass",
     "Automated: test_verify_and_reject_lock_entries_and_record_reviews."),
    ("TC21", "F2/F7 Consent", "Decisions paused when borrower withdraws consent",
     "Borrower withdraws core consent. Admin tries to verify one of their entries and to open a document.",
     "HTTP 403 'Review paused'; borrower's records still visible; borrower sees restrictions banner.",
     "403 returned; banner shown to borrower.", "Pass",
     "Screen 19. Automated: test_decisions_paused_when_borrower_consent_withdrawn, test_admin_review_download_paused_when_consent_withdrawn."),
    ("TC22", "F6 History", "Resubmit a rejected entry once",
     "Open a rejected entry. Click Resubmit corrected copy. Submit. Try to resubmit the original again.",
     "New pending entry linked to the original; second resubmission refused.",
     "Link shown both ways; second attempt refused.", "Pass",
     "Screen 14. Automated: test_resubmission_links_original_once."),
    ("TC23", "F9 Assessment", "First-time borrower is unavailable, not negative",
     "New borrower with no verified evidence opens Assessment.",
     "Financial Activity 'insufficient verified evidence', repayment 'unavailable', no deficit shown.",
     "Shown as unavailable; money in shown as '—'.", "Pass",
     "Screen 07. Automated: test_first_time_borrower_is_unavailable_not_negative, test_live_assessment_for_new_borrower_is_honest."),
    ("TC24", "F9 Assessment", "Farmer assessment uses own crop cycles",
     "Synthetic farmer with verified crop cycles and produce sales opens Assessment.",
     "Seasonal chart; regularity judged against own crop cycles; confidence breakdown shown separately.",
     "Seasonal chart and breakdown shown; HIGH confidence (94 points) with explanations.", "Pass",
     "Screens 15–17, 27. Automated: test_farmer_crop_cycles_take_precedence_over_calendar_seasons."),
    ("TC25", "F9 Assessment", "Startup assessment monthly; invoices not income",
     "Synthetic startup opens Assessment after an invoice is verified.",
     "Monthly chart; money in unchanged by the invoice; obligations shown with an affordability caveat.",
     "Money in stayed ₹40,000 after the invoice was verified; monthly chart shown.", "Pass",
     "Screen 20. Automated: test_invoices_and_summaries_are_never_added_to_income."),
    ("TC26", "F9 Assessment", "Pending entries never change finances",
     "Submit an entry and open Assessment before it is verified.",
     "Progress counts it as pending; money figures unchanged.", "As expected.", "Pass",
     "Automated: test_pending_evidence_shows_in_progress_but_not_in_finances."),
    ("TC27", "F9 Assessment", "Snapshots on decisions, de-duplicated",
     "Verify two entries; verify one that does not change the result.",
     "A snapshot per changed result; no duplicate when unchanged; saved snapshots reproduce exactly.",
     "As expected; snapshot list visible to borrower and admin.", "Pass",
     "Automated: test_verification_decisions_create_deduplicated_snapshots."),
    ("TC28", "F8 Admin", "Borrower search and detail",
     "Admin opens Borrowers, searches, opens a borrower; switches tabs.",
     "List with counts and consent state; detail tabs Profile & consent, Evidence, Assessment, Activity.",
     "All tabs rendered for the synthetic farmer.", "Pass",
     "Screens 25–28. Automated: test_borrower_list_search_filters_and_detail."),
    ("TC29", "F8 Audit", "Audit trail is append-only",
     "Try to UPDATE or DELETE an audit row in PostgreSQL; read the trail as admin and as borrower.",
     "Database refuses changes; admin can read; borrower gets 403.", "Trigger refused changes; access as expected.",
     "Pass", "Screen 28. Automated: test_audit_rows_cannot_be_updated_or_deleted, test_audit_log_endpoint_is_admin_only_filtered_and_paginated."),
    ("TC30", "F11 Demo data", "Synthetic seed is labelled and idempotent",
     "Run python -m app.db.seed_demo twice.",
     "Second run creates nothing; all names carry [SYNTHETIC]; users flagged is_synthetic.",
     "Second run created nothing; labels and flags present.", "Pass",
     "Automated: test_demo_seed_is_synthetic_idempotent_and_realistic."),
    ("TC31", "End to end", "Full borrower and admin journey over HTTP",
     "Register → consent → onboard → submit → upload → reject → resubmit → verify → assessment.",
     "Every step succeeds; final assessment reflects only the verified entry.", "Passed.", "Pass",
     "Automated: test_full_borrower_and_admin_journey_over_http."),
]

AUTOMATED_SUMMARY = [
    ("test_auth_and_rbac.py", 9), ("test_consent_and_onboarding.py", 4), ("test_database_models.py", 7),
    ("test_audit_log.py", 8), ("test_evidence.py", 11), ("test_documents.py", 11), ("test_verification.py", 7),
    ("test_assessment_engine.py", 24), ("test_assessment_api.py", 5), ("test_seed_and_journey.py", 2),
    ("test_health.py", 2),
]


def write_test_cases_md() -> None:
    lines = [
        "# CreditPro: Functional Test Cases and Results",
        "",
        f"- **Automated:** {RUN_INFO['automated']}.",
        f"- **Manual (browser):** {RUN_INFO['manual']}. Screen numbers refer to `docs/evidence/`.",
        "- Generated by `docs/review-1/build_review_packet.py`; the same rows are in "
        "`docs/review-1/Functional Test Cases - CreditPro.xlsx`.",
        "",
        "## 1. Functional test cases",
        "",
        "| ID | Feature | Test case | Steps | Expected | Actual | Status | Evidence |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in TEST_CASES:
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in row) + " |")
    lines += ["", "## 2. Automated test suite (backend)", "", "| File | Tests | Result |", "|---|---|---|"]
    for f, n in AUTOMATED_SUMMARY:
        lines.append(f"| `{f}` | {n} | all passed |")
    lines += [f"| **Total** | **{sum(n for _, n in AUTOMATED_SUMMARY)}** | **90 passed, 0 failed** |", "",
              "Frontend: `npx tsc -b` and `npm run build` pass. There are no automated frontend UI tests yet "
              "(listed as a Sprint 2 backlog item).", "",
              "## 3. Defects found during testing", "",
              "| ID | Found | Description | Fix | Retest |", "|---|---|---|---|---|",
              "| D1 | 20 Dec 2026, browser | Reject note carried into the verify form after Cancel | `openDecision` resets note and reason | Pass |",
              "| D2 | 20 Dec 2026, browser | Freshness gave full points to a single verified entry (startup scored MEDIUM 58) | Freshness scored over all 4 areas (now 47, still MEDIUM; thin profiles remain a known calibration limit) + regression test | Pass |",
              "| D3 | 20 Dec 2026, browser | Category card badges squeezed long titles | Short labels, no-wrap badges | Pass |",
              "| D4 | 20 Dec 2026, browser | No way to restore consent after withdrawal | Restore button on dashboard | Pass |",
              ""]
    (ROOT / "docs" / "testing").mkdir(exist_ok=True)
    (ROOT / "docs" / "testing" / "test-cases.md").write_text("\n".join(lines), encoding="utf-8")


def build_test_case_xlsx() -> None:
    wb = openpyxl.load_workbook(TEMPLATES / "Project Documents" / "Functional Test case Template (6).xlsx")
    ws = wb.active
    # Template: title in E3, headers in row 4 (B..H), two example rows 5-6.
    style_row = 5
    styles = {c: copy.copy(ws.cell(style_row, c)._style) for c in range(2, 10)}
    for r in range(5, ws.max_row + 1):
        for c in range(2, 10):
            ws.cell(r, c).value = None
    ws.cell(3, 4).value = "Functional Test Cases – CreditPro (Sprint 1 MVP)"
    ws.cell(4, 9).value = "Test ID"
    ws.cell(4, 9)._style = copy.copy(ws.cell(4, 8)._style)
    for i, (tid, feat, case, steps, exp, act, status, info) in enumerate(TEST_CASES):
        r = 5 + i
        for c, v in zip(range(2, 10), [feat, case, steps, exp, act, status, info, tid]):
            ws.cell(r, c).value = v
            ws.cell(r, c)._style = copy.copy(styles.get(c, styles[8]))
        ws.row_dimensions[r].height = 90
    foot = 6 + len(TEST_CASES)
    ws.cell(foot, 2).value = f"Automated: {RUN_INFO['automated']}. Manual: {RUN_INFO['manual']}."
    ws.column_dimensions["I"].width = 10
    wb.save(OUT / "Functional Test Cases - CreditPro.xlsx")


RETRO = {
    "well": [
        "All Sprint 1 modules (M0–M6) were delivered as complete vertical slices: API, UI and tests together.",
        "Every module ended with automated tests, a migration round trip and a browser check before merging.",
        "Security was built in from the start: CSRF, RBAC, consent gate, encrypted documents, append-only audit.",
        "Profile Confidence and Financial Activity stayed separate in the database, API and UI as agreed.",
    ],
    "poorly": [
        "All commits so far were authored by one developer (Git author ananyakumar05); the planned split of modules with the second developer did not happen and has to be resolved before Review 1 grading.",
        "Two assessment rules needed recalibration after browser checks (freshness, money out), showing the thresholds are still assumptions.",
        "A UI bug (reject note carried into verify) was only found while capturing screenshots, because there are no frontend tests.",
        "Daily scrum notes and an MS Planner board were not kept during the sprint.",
    ],
    "ideas": [
        "Add frontend component and end-to-end tests (e.g. Playwright) for the decision forms.",
        "Hold calibration sessions with the guide or domain experts on thresholds and season boundaries.",
        "Keep the daily scrum record in OneNote/MS Planner from day one of Sprint 2.",
        "Give each member ownership of whole modules in Sprint 2 so contributions are individually demonstrable.",
    ],
    "actions": [
        "Team: agree and record Sprint 2 module owners in the implementation plan before work starts.",
        "Set up the MS Planner board with the Sprint 2 backlog (items in docs/review-1/01-product-backlog.md).",
        "Add a Playwright smoke test for login → submit → verify before new UI work.",
        "Book a guide review of docs/assessment-spec.md section 7 (limitations) and record the decisions.",
    ],
}


def build_retro_xlsx() -> None:
    wb = openpyxl.load_workbook(TEMPLATES / "Project Documents" / "Sprint Retrospective (2) (1).xlsx")
    ws = wb.active
    ws.cell(2, 3).value = "Sprint Retrospective – CreditPro, Sprint 1 (draft for team confirmation)"
    base = copy.copy(ws.cell(5, 2)._style)
    for r in range(5, ws.max_row + 1):
        for c in range(2, 7):
            ws.cell(r, c).value = None
    for i, key in enumerate(["well", "poorly", "ideas", "actions"]):
        for j, text in enumerate(RETRO[key]):
            cell = ws.cell(5 + j, 2 + i)
            cell.value = text
            cell._style = copy.copy(base)
    for j in range(4):
        ws.row_dimensions[5 + j].height = 75
    ws.cell(5, 6).value = "Draft"
    ws.cell(10, 2).value = ("Drafted from the development log and commit history. The team must review, edit and agree it "
                            "in the retrospective meeting; it is not a record of that meeting.")
    wb.save(OUT / "Sprint Retrospective - CreditPro.xlsx")


# --------------------------------------------------------------------------------------------- docx helpers
GREEN = RGBColor(0x1F, 0x5C, 0x3F)


def new_doc():
    d = docx.Document()
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(s, side, Cm(2.54))
    st = d.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    for name, size in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)):
        h = d.styles[name]
        h.font.name = "Calibri"
        h.font.size = Pt(size)
        h.font.bold = True
        h.font.color.rgb = GREEN
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)
        h.paragraph_format.keep_with_next = True
    return d


def para(d, text, bold=False, italic=False, size=None, style=None):
    p = d.add_paragraph(style=style)
    add_rich(p, text, bold=bold, italic=italic, size=size)
    return p


def add_rich(p, text, bold=False, italic=False, size=None):
    """Supports **bold** and `code` inline markers."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2])
            r.bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(9.5)
        else:
            r = p.add_run(part)
            r.bold = bold
        r.italic = italic
        if size:
            r.font.size = Pt(size)


def bullets(d, items):
    for it in items:
        add_rich(d.add_paragraph(style="List Bullet"), it)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def table(d, header, rows, widths=None, size=9.5):
    t = d.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        add_rich(c.paragraphs[0], h, bold=True, size=size)
        shade(c, "E3EFE7")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            add_rich(cells[i].paragraphs[0], str(v), size=size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    d.add_paragraph()
    return t


def figure(d, path, caption, width=16):
    d.add_picture(str(path), width=Cm(width))
    p = d.add_paragraph()
    add_rich(p, caption, italic=True, size=9)


def cover(d, title, subtitle):
    p = d.add_paragraph()
    r = p.add_run(title)
    r.bold, r.font.size, r.font.color.rgb = True, Pt(24), GREEN
    para(d, subtitle, size=12)
    para(d, "Project: CreditPro – Alternative Creditworthiness Profile Platform for Indian farmers and startups", size=11)
    para(d, "Course: 21CSP401L / 21CSP402L Major Project · Review 1 (Sprint 1) · Product-oriented (TRL)", size=11)
    para(d, "Team and guide: " + TODO.format("names, register numbers, guide"), size=11)
    para(d, "Version: 21 Dec 2026, based on commit history up to the M7 documentation commit.", size=10, italic=True)


# --------------------------------------------------------------------------------------------- architecture docx
def build_architecture_docx() -> None:
    d = new_doc()
    cover(d, "Architecture Document", "System architecture, HLD and LLD of the implemented Sprint 1 MVP")
    para(d, "Template instruction: choose one of Microservices, Event-Driven, Serverless or Monolithic and explain it, "
            "with use case, class, DFD, component, sequence and deployment diagrams. CreditPro uses a **modular "
            "monolith**; the alternatives are compared in section 1.", italic=True, size=10)

    d.add_heading("1. Application", level=1)
    para(d, "CreditPro is a web application with a React single-page client and a Python FastAPI backend organised "
            "as a modular monolith: one deployable process and one PostgreSQL database, split into six domain "
            "modules with their own models, services and routers (auth, borrowers, evidence, verification, "
            "assessment, audit).")
    figure(d, IMG / "architecture-overview.png", "Figure 1. High-level architecture (layers).")
    d.add_heading("1.1 Architecture options compared", level=2)
    table(d, ["Option", "Strengths", "Assessment for CreditPro"], [
        ["Microservices", "Independent deployment and scaling per domain",
         "Rejected for the MVP. A verification decision must update the entry, write the review, the audit row and "
         "the assessment snapshot atomically; across services this needs sagas or an outbox. Too costly for a "
         "small team."],
        ["Event-driven", "Loose coupling; natural event stream for audit",
         "Rejected for the MVP. Needs a broker and accepts eventual consistency; the audit row must commit in the same "
         "transaction as the action. Kept as a future option for notifications."],
        ["Serverless", "No servers to manage; pay per request",
         "Rejected. Private encrypted file storage, connection pooling, long-lived encryption keys and cold starts "
         "are awkward; vendor lock-in."],
        ["Monolithic (modular) – chosen", "One transaction boundary; simple to run, test and demonstrate",
         "Chosen. Module boundaries are enforced in code (service functions), so modules can be extracted later."],
    ], widths=[3.5, 4.5, 8])
    para(d, "**Decision criteria:** transactional integrity of decisions and audit, borrower data isolation, team size, "
            "cost, ease of local demonstration and testing.")
    d.add_heading("1.2 Components", level=2)
    figure(d, IMG / "component-diagram.png", "Figure 2. Component diagram.")
    table(d, ["Module", "Responsibility", "Tables"], [
        ["auth", "Registration, login (Argon2id), JWT cookie, CSRF, rate limiting, RBAC, consent, admin provisioning",
         "roles, users, consent_records"],
        ["borrowers", "Farmer and startup profiles, onboarding, profile edit", "borrower_profiles"],
        ["evidence", "18-category registry, entries, encrypted documents, resubmission",
         "evidence_records, evidence_documents"],
        ["verification", "Review queue, verify/reject, borrower search and detail", "evidence_reviews"],
        ["assessment", "Pure rules engine rules-v1.0, snapshots, progress", "assessment_snapshots"],
        ["audit", "Append-only audit log and admin reader", "audit_logs"],
    ], widths=[3, 9, 4])
    d.add_heading("1.3 Use cases", level=2)
    figure(d, IMG / "use-case-diagram.png", "Figure 3. Use case diagram.")
    d.add_heading("1.4 Sequence diagrams", level=2)
    figure(d, IMG / "sequence-registration.png", "Figure 4. Registration, consent and onboarding.")
    figure(d, IMG / "sequence-evidence-upload.png", "Figure 5. Evidence submission with an encrypted document.")
    figure(d, IMG / "sequence-verification.png", "Figure 6. Verification decision and assessment snapshot in one transaction.")
    d.add_heading("1.5 Data flow", level=2)
    figure(d, IMG / "dfd-level-1.png", "Figure 7. Data flow diagram, levels 0 and 1.")
    d.add_heading("1.6 Deployment", level=2)
    figure(d, IMG / "deployment-diagram.png", "Figure 8. Deployment: current (verified) and target (not built).")
    d.add_heading("1.7 Low-level design highlights", level=2)
    bullets(d, [
        "**Request pipeline:** JWT from the HttpOnly cookie → CSRF double-submit check (`secrets.compare_digest`) → "
        "`require_role` → `require_active_core_consent` → ownership filter (foreign IDs return 404) → service → one commit.",
        "**Evidence state machine:** PENDING → VERIFIED / REJECTED (final, by admin) or WITHDRAWN (by borrower); a "
        "rejected entry may be resubmitted once as a new linked PENDING entry.",
        "**Decision:** `SELECT … FOR UPDATE` on the entry; refuse if not pending (409) or consent withdrawn (403); "
        "insert review; set status; audit; `after_decision` stores an assessment snapshot; single commit.",
        "**Documents:** size ≤ 5 MB, type by magic bytes, SHA-256, Fernet encryption, temp file + fsync + atomic "
        "rename, 0600 permissions, random UUID storage key; audited download with integrity check and `nosniff`, "
        "`no-store`, sandbox CSP.",
        "**Assessment engine:** a pure function `assess(profile, evidence, as_of)` with versioned constants; Profile "
        "Confidence (6 components, bands LOW < 40 ≤ MEDIUM < 70 ≤ HIGH) and Financial Activity (verified money in/out, "
        "monthly or crop-cycle regularity) are separate outputs; repayment UNAVAILABLE or OBSERVED.",
        "Full LLD: `docs/design/low-level-design.md` in the repository.",
    ])
    d.add_heading("1.8 Security and privacy", level=2)
    bullets(d, [
        "Argon2id password hashing; JWT in an HttpOnly, SameSite=Lax cookie; CSRF token on every state-changing call.",
        "Login throttling: 5 failures per IP+email, 20 per IP, 15-minute window (in-memory; single process only).",
        "Consent-first: no profile or evidence without core processing consent; withdrawal pauses processing and keeps history.",
        "Encryption at rest with keys from the local environment (`DOCUMENT_ENCRYPTION_KEYS`, never committed); "
        "MultiFernet supports key rotation for new files, but existing files are not re-encrypted and there is no KMS.",
        "Append-only audit log enforced by a PostgreSQL trigger; sensitive keys rejected from audit details.",
    ])

    d.add_heading("2. Database", level=1)
    d.add_heading("2.1 ER diagram", level=2)
    figure(d, IMG / "er-diagram.png", "Figure 9. ER diagram of the implemented schema (Alembic head e2c7a4486b9e).")
    d.add_heading("2.2 Schema design", level=2)
    table(d, ["Table", "Key columns", "Integrity rules"], [
        ["users", "email (unique, lower-cased), password_hash, role_id, is_synthetic", "role delete restricted"],
        ["consent_records", "consent_type, granted, policy_version, granted_at, revoked_at", "history kept on revoke"],
        ["borrower_profiles", "user_id (unique), segment, entity_name, state, district, segment_details (JSONB)",
         "segment check; one profile per user"],
        ["evidence_records", "category, flow_role, period, amount, details (JSONB), status, resubmission_of_id",
         "status/flow-role checks; period_end ≥ start; amount ≥ 0; resubmission unique"],
        ["evidence_documents", "content_type, size_bytes, sha256, storage_key, encryption_scheme",
         "type check; 0 < size ≤ 5 MB; storage_key unique; ON DELETE RESTRICT"],
        ["evidence_reviews", "evidence_id (unique), decision, reason_code, note, evidence_basis",
         "rejection needs reason and non-blank note (CHECK)"],
        ["assessment_snapshots", "calculation_version, confidence band/points/breakdown, financial_activity, "
         "repayment, explanations, result_hash", "band and repayment checks; never updated"],
        ["audit_logs", "action, actor, subject, entity, details, occurred_at",
         "trigger rejects UPDATE/DELETE; no FKs"],
    ], widths=[3.2, 7.3, 5.5], size=9)
    para(d, "Migrations: 7 Alembic revisions; each was tested with an upgrade → downgrade → upgrade round trip on "
            "the `creditpro_test` database. Tests refuse to run against any other database.")

    d.add_heading("3. Data Exchange Contract", level=1)
    d.add_heading("3.1 Frequency of data exchanges", level=2)
    bullets(d, [
        "Synchronous request/response on each user action (no polling, no batch jobs).",
        "Assessment is computed on read; a snapshot is written on each verification decision that changes the result.",
        "No scheduled or external exchanges in the MVP.",
    ])
    d.add_heading("3.2 Data sets", level=2)
    table(d, ["Data set", "Producer", "Consumer", "Sensitivity"], [
        ["Account and consent", "Borrower", "Auth module, admin", "Personal; password stored only as Argon2id hash"],
        ["Borrower profile", "Borrower", "Admin, assessment", "Personal/business"],
        ["Evidence entries", "Borrower", "Admin, assessment", "Financial"],
        ["Documents", "Borrower", "Owner, admin (decrypted on request)", "Financial; encrypted at rest"],
        ["Reviews", "Admin", "Borrower, assessment", "Decision record"],
        ["Assessment snapshots", "System", "Borrower, admin", "Derived; explanatory only"],
        ["Audit log", "System", "Admin", "Accountability; no secrets"],
    ], widths=[3.5, 3, 4.5, 5])
    d.add_heading("3.3 Mode of exchanges", level=2)
    table(d, ["Mode", "Used for"], [
        ["REST API (JSON over HTTPS in production, same-origin /api/v1)", "All reads and writes"],
        ["Multipart upload / binary download", "Evidence documents"],
        ["File", "Encrypted document storage only (server side)"],
        ["Queue", "Not used"],
    ], widths=[8, 8])
    para(d, "The contract is the OpenAPI 3 schema generated by FastAPI (`/openapi.json`, Swagger UI at `/docs`). "
            "Errors: 401 unauthenticated, 403 role/consent/CSRF, 404 not found or not yours, 409 state conflict, "
            "413/422 upload and validation, 429 throttled, 503 storage key missing.")

    d.add_heading("4. Known limitations", level=1)
    bullets(d, [
        "Local deployment only; no HTTPS, KMS, managed database or backups yet.",
        "In-memory rate limiting; no virus scanning; upload size is checked after the request is parsed.",
        "Assessment thresholds and season boundaries are uncalibrated design assumptions.",
        "The database owner can TRUNCATE the audit table; production needs a separate non-owner role.",
    ])
    d.save(OUT / "Architecture Document - CreditPro.docx")


# --------------------------------------------------------------------------------------------- functional docx
def md_sections(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^## ", text, flags=re.M)[1:]
    return {p.split("\n", 1)[0].strip(): p.split("\n", 1)[1].strip() for p in parts}


def md_block_to_doc(d, block: str) -> None:
    block = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?!\*)", r"\1", block)  # drop single-* italics
    items: list[list] = []  # [kind, text] or ["table", rows]
    for line in block.splitlines():
        if line.startswith("|"):
            if re.match(r"^\|[-| ]+\|$", line):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if items and items[-1][0] == "table":
                items[-1][1].append(cells)
            else:
                items.append(["table", [cells]])
        elif not line.strip():
            items.append(["blank", ""])
        elif line.startswith("### "):
            items.append(["h", line[4:]])
        elif re.match(r"^\s*- ", line):
            items.append(["bullet", line.strip()[2:]])
        elif re.match(r"^\d+\. ", line):
            items.append(["num", re.sub(r"^\d+\. ", "", line)])
        elif items and items[-1][0] in ("p", "bullet", "num"):
            items[-1][1] += " " + line.strip()
        else:
            items.append(["p", line.strip()])
    for kind, val in items:
        if isinstance(val, str):
            val = re.sub(r"(?<![*\w])\*([^*]+)\*(?!\*)", r"\1", val)
        if kind == "table":
            table(d, val[0], val[1:], size=9)
        elif kind == "h":
            d.add_heading(val, level=2)
        elif kind == "bullet":
            add_rich(d.add_paragraph(style="List Bullet"), val)
        elif kind == "num":
            add_rich(d.add_paragraph(style="List Number"), val)
        elif kind == "p":
            para(d, val)


def build_functional_docx() -> None:
    d = new_doc()
    cover(d, "Functional Document", "Functional specification of the Sprint 1 MVP (all features implemented and tested)")
    sec = md_sections(ROOT / "docs" / "functional-specification.md")
    for n, (title, key) in enumerate([
        ("Introduction", "1. Introduction"), ("Product Goal", "2. Product goal"),
        ("Demography (Users, Location)", "3. Demography"), ("Business Processes", "4. Business processes"),
        ("Features", "5. Features"), ("Authorization Matrix", "6. Authorization matrix"),
        ("Assumptions", "7. Assumptions")], start=1):
        d.add_heading(f"{n}. {title}", level=1)
        body = sec[key].replace("[product backlog](review-1/01-product-backlog.md)", "product backlog") \
                       .replace("[test cases](testing/test-cases.md)", "functional test cases") \
                       .replace("[`docs/evidence/`](evidence/)", "`docs/evidence/`")
        md_block_to_doc(d, body)
        if key == "5. Features":
            d.add_heading("Screens (genuine screenshots, synthetic data)", level=2)
            for f, cap in [("11-add-evidence-form.jpg", "Evidence form generated from the category registry."),
                           ("23-admin-evidence-review.jpg", "Administrator evidence review."),
                           ("16-assessment-farmer-breakdown-and-seasonal-chart.jpg",
                            "Assessment: Profile Confidence breakdown and seasonal Financial Activity chart.")]:
                figure(d, SHOTS / f, cap, width=15)
    d.save(OUT / "Functional Document - CreditPro.docx")


# --------------------------------------------------------------------------------------------- validation form
ABSTRACT = (
    "Many farmers and early-stage startups in India have little formal credit history even though they generate "
    "regular, verifiable economic activity. CreditPro is a consent-first web platform that helps such borrowers "
    "build a transparent financial profile from recurring evidence: crop cycles, input costs, produce sales, "
    "customer payments, invoices, bills and repayments. Borrowers record structured entries in 18 segment-specific "
    "categories and attach supporting documents, which are encrypted at rest. Administrators verify or reject each "
    "entry with recorded reasons, and every sensitive action is written to an append-only audit trail. A "
    "deterministic, rule-based engine then reports two separate outputs: Profile Confidence (how complete, verified, "
    "document-supported and recent the evidence is) and Financial Activity (what verified money in and out shows, "
    "judged monthly for startups and against the farmer's own crop cycles). Missing information is treated as "
    "unavailable rather than negative, and first-time borrowers are not penalised for having no repayment history. "
    "CreditPro is not a lender and does not produce a credit score. The Sprint 1 MVP is implemented with FastAPI, "
    "PostgreSQL and React, and is covered by 90 automated tests. Future work will calibrate the rules with domain "
    "experts before any machine-learning work is considered."
)

VF_ROWS = {
    1: ABSTRACT,
    2: ("For: farmers and early-stage startups in India with thin or no formal credit files.\n"
        "Need: a way to show real, recurring economic activity in a form others can trust.\n"
        "Key benefit: a verified, explainable profile that separates evidence quality (Profile Confidence) from "
        "financial behaviour (Financial Activity) and never treats missing data as negative.\n"
        "Difference from existing solutions: credit bureau scores need prior formal credit; many alternative-data "
        "scores are opaque. CreditPro is consent-first, human-verified, fully explained, and not a lender. "
        + TODO.format("comparison with named existing products, backed by the team's literature review")),
    3: ("1. Thin-file borrowers lack a structured, verifiable way to present seasonal or informal income.\n"
        "2. Alternative scoring is often opaque and can penalise missing data as risk.\n"
        "3. Farm income is usually judged on calendar months, not the farmer's own crop cycles.\n"
        "Basis: references 1–5 (gap 1: [1], [2]; gap 2: [5] on transparency; gap 3: our own design argument, to be "
        "confirmed with the guide)."),
    4: ("\n".join(f"{i}. " + REFS[k].replace("_", "") + (" (Base paper)" if i == 1 else "") for i, k in enumerate(
        ("simumba2021", "bjorkegren", "oskarsdottir", "berg", "bucker"), start=1))
        + "\n" + TODO.format("add indexing (SCI / Scopus) and impact factor for each; read the papers before signing")),
    5: ("1. Structured, category-specific evidence with encrypted documents and human verification.\n"
        "2. Two separate, fully explained rule-based outputs; missing data = unavailable, never negative.\n"
        "3. Seasonal regularity judged against the farmer's own verified crop cycles."),
    6: ("1. Support 2 borrower segments with ≥ 15 evidence categories (achieved: 18).\n"
        "2. Encrypt 100% of uploaded documents at rest and audit 100% of decisions and downloads (achieved; tested).\n"
        "3. Produce an explained assessment for any borrower in one request, with snapshots on every changed decision (achieved).\n"
        "4. Keep automated test coverage of every module, with all tests passing (achieved: 90/90).\n"
        "5. Validate usability and rule calibration with real users or experts by Review 3 (planned)."),
    7: "See the attached high-level architecture figure and the Architecture Document.",
    8: ("1. Scrum with module-sized vertical slices (API + UI + tests).\n"
        "2. Requirements captured as user stories with acceptance criteria.\n"
        "3. Modular monolith with FastAPI, SQLAlchemy, Alembic and PostgreSQL.\n"
        "4. Category registry with versioned Pydantic schemas drives validation and forms.\n"
        "5. Security by design: Argon2id, HttpOnly JWT cookie, CSRF, RBAC, consent gate.\n"
        "6. Encrypted document storage with signature checks and audited access.\n"
        "7. Append-only audit trail enforced in the database.\n"
        "8. Pure, deterministic rules engine with versioned constants and unit tests.\n"
        "9. Synthetic, clearly labelled demo data only.\n"
        "10. Verification per module: tests, migration round trip, browser check, screenshots."),
    9: ("1. Working web application (borrower and admin) – delivered for Review 1.\n"
        "2. Rule-based assessment specification and engine (rules-v1.0).\n"
        "3. Architecture, functional and test documentation with genuine screenshots.\n"
        "4. Calibration and usability study report (planned).\n"
        "5. Publication or patent submission (plan to be agreed with the supervisor)."),
    10: ("1. Two separate outputs (Profile Confidence vs Financial Activity) instead of one opaque score.\n"
         "2. Crop-cycle-aware regularity for farmers.\n"
         "3. Consent-first design where declining optional sharing and missing history carry no penalty."),
}


def set_cell(cell, text, size=9.5):
    cell.text = ""
    lines = text.split("\n")
    p = cell.paragraphs[0]
    for k, line in enumerate(lines):
        if k:
            p = cell.add_paragraph()
        add_rich(p, line, size=size)


def build_validation_form() -> None:
    d = docx.Document(TEMPLATES / "Major Project Validation Form (1).docx")
    t0 = d.tables[0]
    set_cell(t0.rows[0].cells[1], "CreditPro: A Consent-First Alternative Creditworthiness Profile Platform for Indian "
                                  "Farmers and Startups " + TODO.format("confirm registered title"))
    set_cell(t0.rows[1].cells[1], "☑ Product-oriented (assessed on TRL)   ☐ Research-oriented (assessed on RRL)")
    set_cell(t0.rows[2].cells[1], "FinTech / financial inclusion (web application, data privacy)")
    set_cell(t0.rows[3].cells[1], t0.rows[3].cells[1].text.replace("☐ Own topic", "☑ Own topic"))
    set_cell(t0.rows[4].cells[1], t0.rows[4].cells[1].text + "\n" + TODO.format("tick"))
    for r in d.tables[1].rows:
        for c in (1, 3):
            set_cell(r.cells[c], TODO.format("name"))
    for r in d.tables[2].rows[1:]:
        for c in (1, 2, 3, 4):
            set_cell(r.cells[c], TODO.format("team"), size=8)
    t3 = d.tables[3]
    for idx, text in VF_ROWS.items():
        set_cell(t3.rows[idx].cells[2], text, size=9)
    cell = t3.rows[7].cells[2]
    cell.add_paragraph().add_run().add_picture(str(IMG / "architecture-overview.png"), width=Cm(10.5))
    t4 = d.tables[4]
    plans = [
        ("Problem, users and concept; repository skeleton and PostgreSQL foundation (done 18 Dec 2026).", "TRL 2"),
        ("Working MVP: auth, consent, profiles, evidence + encrypted documents, verification, rule-based "
         "assessment, audit, 90 tests (done 20–21 Dec 2026).", "TRL 3"),
        ("Planned: lab validation with guide/experts, rule calibration, frontend tests, usability sessions.",
         "TRL 4 (proposed)"),
        ("Planned: validation in a relevant environment (pilot only with real consent and approvals).",
         "TRL 5 (proposed)"),
    ]
    for i, (plan, lvl) in enumerate(plans, start=1):
        set_cell(t4.rows[i].cells[2], plan, size=9)
        set_cell(t4.rows[i].cells[3], t4.rows[i].cells[3].text.replace("______", lvl), size=9)
    t5 = d.tables[5]
    set_cell(t5.rows[0].cells[1], "☑ TRL 3   ☐ RRL ___   Evidence: working MVP demo; 90/90 automated tests "
                                  "(21 Dec 2026); 29 genuine screenshots (docs/evidence); test cases TC01–TC31.", size=9)
    set_cell(t5.rows[1].cells[1], "☑ TRL 5 (proposed; confirm with supervisor)   ☐ RRL ___", size=9)
    t7 = d.tables[7]
    f_rows = {
        0: ("Scrum. Sprint 1 work is recorded in the Git history (from 18 Dec 2026) and "
            "docs/dev-notes/DEVELOPMENT_LOG.md. Sprint 1: 18 Dec 2026 to 8 Jan 2027. " + TODO.format("MS Planner board link, OneNote daily scrum")),
        1: ("SDG: 8   Target: 8.10 – expand access to banking and financial services for all. CreditPro helps "
            "thin-file farmers and small businesses present verified financial evidence. Related: SDG 2 target 2.3 "
            "(access to financial services for small-scale food producers)."),
        2: ("Low compute: a single web process and database, no ML training. Carbon tool: "
            "CodeCarbon; first test log recorded 22 Dec 2026 (about 0.06 g CO2e per test-suite run, estimated). Risks: sensitive financial and "
            "personal data (mitigated by consent, encryption, RBAC, audit); risk of unfair outcomes (mitigated by "
            "treating missing data as unavailable and showing explanations); demo data is synthetic."),
        3: "1. None at present.\n2. " + TODO.format("add if any"),
        4: TODO.format("target venue with indexing or patent route, and date, agreed with supervisor"),
    }
    for i, text in f_rows.items():
        if i < len(t7.rows):
            set_cell(t7.rows[i].cells[2], text, size=9)
    d.save(OUT / "Major Project Validation Form - CreditPro (draft).docx")


def build_handbook() -> None:
    d = docx.Document(TEMPLATES / "Project Handbook.docx")
    t0 = d.tables[0]
    for c in t0.rows[0].cells[2:]:
        set_cell(c, "CreditPro: Alternative Creditworthiness Profile Platform for Indian Farmers and Startups")
    for c in t0.rows[1].cells[2:]:
        set_cell(c, "SRM IST, Kattankulathur (local development environment)")
    t2 = d.tables[2]
    texts = {
        4: ("Help farmers and early-stage startups with thin credit files build a transparent, verified and "
            "consent-based financial profile, without treating missing history as risk."),
        6: ("CreditPro is a web platform (not a lender) where borrowers record recurring financial evidence in 18 "
            "structured categories and attach encrypted supporting documents."),
        7: "Administrators verify or reject each entry with recorded reasons; all sensitive actions are audited.",
        8: ("A rule-based engine (rules-v1.0, pre-ML) reports Profile Confidence and Financial Activity separately, "
            "with explanations; repayment is 'unavailable' for first-time borrowers."),
        9: "Farmers are judged against their own crop cycles; startups monthly.",
        10: "Stack: React + TypeScript (client), FastAPI + SQLAlchemy + Alembic (server), PostgreSQL 15.",
        11: "Status at Review 1: Sprint 1 MVP complete, 90 automated tests passing, demo with synthetic data.",
        14: ("Synthetic data only; no ML; thresholds are uncalibrated assumptions; local deployment; no automated "
             "document verification; English UI; admins are trained reviewers."),
        16: ("Borrowers (farmers, startups), administrators/reviewers, project guide and panel, future partner "
             "lenders (not part of the MVP)."),
    }
    for r, text in texts.items():
        for c in t2.rows[r].cells:
            set_cell(c, text, size=9.5)
    t3 = d.tables[3]
    work = [
        ("18 Dec 2026", "18 Dec 2026", "Project skeleton; PostgreSQL foundation and models"),
        ("20 Dec 2026", "20 Dec 2026", "M0: authentication, consent and borrower onboarding (Phase 2 close-out)"),
        ("20 Dec 2026", "20 Dec 2026", "M1: append-only audit log, synthetic account flag"),
        ("20 Dec 2026", "20 Dec 2026", "M2: evidence registry, API and borrower evidence screens"),
        ("20 Dec 2026", "20 Dec 2026", "M3: encrypted document upload and download"),
        ("20 Dec 2026", "20 Dec 2026", "M4: verification workflow and admin screens"),
        ("20 Dec 2026", "20 Dec 2026", "M5: rule-based assessment, snapshots, progress, profile editing"),
        ("20 Dec 2026", "21 Dec 2026", "M6: synthetic demo seed, end-to-end test, screenshots"),
        ("21 Dec 2026", "21 Dec 2026", "M7: architecture, functional, test and Review 1 documentation"),
        ("22 Dec 2026", "22 Dec 2026", "Base paper study, preliminary rule experiments, initial article draft, carbon test log"),
    ]
    for i, (a, b, act) in enumerate(work, start=2):
        if i >= len(t3.rows):
            break
        cells = t3.rows[i].cells
        set_cell(cells[0], a, size=9)
        set_cell(cells[1], b, size=9)
        set_cell(cells[2], act, size=9)
        set_cell(cells[3], "Git author ananyakumar05 " + TODO.format("name / reg. no."), size=8.5)
        set_cell(cells[4], TODO.format("joint contributors, if any"), size=8.5)
    d.save(OUT / "Project Handbook - CreditPro (draft).docx")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    write_test_cases_md()
    build_test_case_xlsx()
    build_retro_xlsx()
    build_architecture_docx()
    build_functional_docx()
    build_validation_form()
    build_handbook()
    print("\n".join(sorted(p.name for p in OUT.iterdir() if p.suffix in {".docx", ".xlsx"})))
