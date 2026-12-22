"""Build the Review 1 slide deck: docs/review-1/CreditPro - Review 1.pptx

Run from the repository root: python3 docs/review-1/build_deck.py   (needs python-pptx)
Uses only real results, real screenshots (synthetic data) and the generated design diagrams.
"""

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "design" / "img"
SHOTS = ROOT / "docs" / "evidence"
OUT = ROOT / "docs" / "review-1" / "CreditPro - Review 1.pptx"

FOREST = RGBColor(0x1F, 0x5C, 0x3F)
DEEP = RGBColor(0x14, 0x33, 0x25)
MOSS = RGBColor(0xDD, 0xEB, 0xE1)
AMBER = RGBColor(0xE0, 0xA4, 0x3A)
INK = RGBColor(0x1F, 0x2A, 0x24)
MUTED = RGBColor(0x5B, 0x6B, 0x63)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE = RGBColor(0xF4, 0xF8, 0xF5)
HEAD, BODY = "Cambria", "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5


def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def text(slide, x, y, w, h, runs, size=16, color=INK, font=BODY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, italic=False):
    """runs: str or list of paragraphs; a paragraph is str or (str, dict)."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, 0)
    paras = runs if isinstance(runs, list) else [runs]
    for i, p in enumerate(paras):
        opts = {}
        if isinstance(p, tuple):
            p, opts = p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = opts.get("align", align)
        para.space_after = Pt(opts.get("after", 6))
        r = para.add_run()
        r.text = p
        r.font.size = Pt(opts.get("size", size))
        r.font.bold = opts.get("bold", bold)
        r.font.italic = opts.get("italic", italic)
        r.font.name = opts.get("font", font)
        r.font.color.rgb = opts.get("color", color)
    return tb


def bullets(slide, x, y, w, h, items, size=16, color=INK):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, 0)
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(Emu(Inches(0.25))))
        pPr.set("indent", str(-Emu(Inches(0.25))))
        bu = pPr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar", {"char": "•"})
        pPr.append(bu)
        r = p.add_run()
        r.text = it
        r.font.size, r.font.name, r.font.color.rgb = Pt(size), BODY, color
    return tb


def card(slide, x, y, w, h, fill=PALE, line=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = 0.06
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def badge(slide, x, y, label, fill=FOREST, color=WHITE, d=0.55, size=16):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    tf = s.text_frame
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, 0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(size), True, HEAD, color
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return s


def picture(slide, path, x, y, max_w, max_h, border=True):
    with Image.open(path) as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    px, py = x + (max_w - w) / 2, y + (max_h - h) / 2
    pic = slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(w), Inches(h))
    if border:
        pic.line.color.rgb = RGBColor(0xC9, 0xD6, 0xCE)
        pic.line.width = Pt(0.75)
    return pic


def title(slide, t, sub=None):
    text(slide, 0.6, 0.4, 12.1, 0.8, t, size=34, font=HEAD, bold=True, color=DEEP)
    if sub:
        text(slide, 0.6, 1.15, 12.1, 0.5, sub, size=16, color=MUTED)


def footer(slide, n, dark=False):
    c = RGBColor(0xA9, 0xC4, 0xB3) if dark else MUTED
    text(slide, 0.6, 7.0, 9, 0.3, "CreditPro · Review 1 · Sprint 1 · synthetic data only", size=10, color=c)
    text(slide, 11.9, 7.0, 0.8, 0.3, str(n), size=10, color=c, align=PP_ALIGN.RIGHT)


def new(dark=False, notes=""):
    s = prs.slides.add_slide(BLANK)
    bg(s, DEEP if dark else WHITE)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


n = 0


def nxt():
    global n
    n += 1
    return n


# 1 Title -------------------------------------------------------------------------------------------
s = new(True, "Introduce the team and the one-line idea. CreditPro is not a lender and gives no credit score.")
nxt()
badge(s, 0.8, 1.0, "₹", fill=AMBER, color=DEEP, d=0.9, size=30)
text(s, 0.8, 2.2, 11.5, 1.2, "CreditPro", size=60, font=HEAD, bold=True, color=WHITE)
text(s, 0.8, 3.4, 11.5, 1.0, "A consent-first, explainable financial profile for Indian farmers and startups with thin credit files",
     size=24, color=RGBColor(0xDD, 0xEB, 0xE1))
text(s, 0.8, 4.8, 11.5, 1.2, ["Review 1 · End of Sprint 1 · Product-oriented project (TRL)",
                               "Team: [TO COMPLETE: names and register numbers]   ·   Guide: [TO COMPLETE]"],
     size=16, color=RGBColor(0xA9, 0xC4, 0xB3))
footer(s, n, dark=True)

# 2 Problem ------------------------------------------------------------------------------------------
s = new(notes="Explain the gap: real economic activity exists but is not in a form a lender can trust. "
              "Do not quote statistics unless the team adds sourced figures.")
title(s, "The problem: real activity, no credit file", "Farmers and early-stage startups earn and spend regularly, yet have little formal history")
cards = [("Seasonal and informal", "Farm income arrives by crop cycle, not by month. Records are often paper or cash."),
         ("Opaque alternatives", "Alternative scores can be hard to explain and may treat missing data as risk."),
         ("No trusted format", "Borrowers lack a structured, verified way to show what they actually do.")]
for i, (h, b) in enumerate(cards):
    x = 0.6 + i * 4.1
    card(s, x, 2.1, 3.8, 3.9)
    badge(s, x + 0.35, 2.45, str(i + 1))
    text(s, x + 0.35, 3.25, 3.1, 0.6, h, size=20, font=HEAD, bold=True, color=DEEP)
    text(s, x + 0.35, 3.95, 3.1, 1.9, b, size=16, color=INK)
text(s, 0.6, 6.25, 12, 0.5, "SDG 8, target 8.10: expand access to banking and financial services for all.",
     size=14, italic=True, color=FOREST)
footer(s, n := nxt())

# 2b Base paper ----------------------------------------------------------------------------------------
s = new(notes="Say clearly: the base paper is published work by others; our article is our own unpublished draft. "
              "We share its users and its use of several evidence types, but we do not predict, so accuracy cannot be compared. They use the upload of a document photo as a signal; we have a person verify the document.")
title(s, "Base paper and research gap", "Simumba, Okami, Kodaka and Kohtake, Symmetry, vol. 13, no. 4, 575, 2021, doi: 10.3390/sym13040575")
card(s, 0.6, 1.95, 5.9, 3.3, fill=PALE)
text(s, 0.95, 2.15, 5.2, 0.6, "Base paper", size=22, font=HEAD, bold=True, color=DEEP)
bullets(s, 0.95, 2.8, 5.2, 2.3, ["Farmers in rural Cambodia; 288 loans with known outcomes", "Mobile, satellite and public map data",
                                 "Seven trained models; mean accuracy up 18 points over mobile data alone"], size=16)
card(s, 6.8, 1.95, 5.9, 3.3, fill=MOSS)
text(s, 7.15, 2.15, 5.2, 0.6, "CreditPro", size=22, font=HEAD, bold=True, color=DEEP)
bullets(s, 7.15, 2.8, 5.2, 2.3, ["Farmers and startups in India", "Adds consent, human verification and audit",
                                 "Published rules, no prediction and no credit score"], size=16)
text(s, 0.6, 5.55, 12.1, 1.2, "Gap: the papers we reviewed focus on prediction. We focus on the earlier step: verified, explained evidence "
                              "where missing data is not treated as risk.", size=18, bold=True, color=FOREST)
footer(s, n := nxt())

# 3 Solution & objectives ----------------------------------------------------------------------------
s = new(notes="Walk through the five objectives and which ones Sprint 1 achieved.")
title(s, "What CreditPro does", "Evidence in, human verification, transparent rule-based picture out – never a credit score")
flow = ["Consent", "Profile", "Evidence +\ndocuments", "Admin\nverification", "Explained\nassessment"]
for i, f in enumerate(flow):
    x = 0.6 + i * 2.5
    c = card(s, x, 1.95, 2.1, 1.1, fill=MOSS)
    text(s, x, 1.95, 2.1, 1.1, f, size=16, bold=True, color=DEEP, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < len(flow) - 1:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.15), Inches(2.35), Inches(0.3), Inches(0.3))
        a.fill.solid(); a.fill.fore_color.rgb = AMBER; a.line.fill.background()
objs = [("Two segments, ≥ 15 evidence categories", "Done: 18 categories"),
        ("All documents encrypted; all decisions and downloads audited", "Done, tested"),
        ("Explained assessment with snapshots on every changed decision", "Done"),
        ("Every module covered by automated tests", "Done: 90/90 pass"),
        ("Usability and rule calibration with real users or experts", "Planned: Sprint 2–3")]
for i, (o, st) in enumerate(objs):
    y = 3.45 + i * 0.66
    badge(s, 0.6, y, str(i + 1), d=0.45, size=13, fill=FOREST if i < 4 else AMBER)
    text(s, 1.25, y + 0.05, 7.8, 0.45, o, size=16)
    text(s, 9.3, y + 0.05, 3.4, 0.45, st, size=16, bold=True, color=FOREST if i < 4 else RGBColor(0x9A, 0x6A, 0x12))
footer(s, n := nxt())

# 4 Architecture choice ------------------------------------------------------------------------------
s = new(notes="Rubric PO3 3.6.1: alternatives compared against criteria. The deciding factor is the atomic decision "
              "transaction: entry status, review, audit and snapshot commit together.")
title(s, "Architecture choice: modular monolith", "Compared against microservices, event-driven and serverless")
rows = [("Option", "Why / why not for CreditPro"),
        ("Microservices", "Decision + audit + snapshot must be atomic → sagas/outbox; too heavy for a small team"),
        ("Event-driven", "Needs a broker and eventual consistency; audit must commit with the action"),
        ("Serverless", "Private encrypted files, pooled DB connections, long-lived keys are awkward"),
        ("Modular monolith ✔", "One transaction boundary, simple to run and test; modules can be extracted later")]
tbl = s.shapes.add_table(len(rows), 2, Inches(0.6), Inches(1.9), Inches(12.1), Inches(3.6)).table
tbl.columns[0].width, tbl.columns[1].width = Inches(3.0), Inches(9.1)
for r, (a, b) in enumerate(rows):
    for c, v in enumerate((a, b)):
        cell = tbl.cell(r, c)
        cell.text = v
        p = cell.text_frame.paragraphs[0]
        p.runs[0].font.size = Pt(16)
        p.runs[0].font.name = BODY
        p.runs[0].font.bold = r == 0 or (c == 0 and r == 4)
        p.runs[0].font.color.rgb = WHITE if r == 0 else INK
        cell.fill.solid()
        cell.fill.fore_color.rgb = FOREST if r == 0 else (MOSS if r == 4 else WHITE)
text(s, 0.6, 5.85, 12.1, 0.8, "Criteria: transactional integrity · borrower data isolation · team size · cost · ease of demonstration",
     size=15, italic=True, color=MUTED)
footer(s, n := nxt())

# 5 HLD ----------------------------------------------------------------------------------------------
s = new(notes="Layers and modules. Each module owns its tables and exposes a service layer.")
title(s, "High-level design", "React SPA → FastAPI modular monolith (6 modules) → PostgreSQL + private encrypted file store")
picture(s, IMG / "component-diagram.png", 0.6, 1.75, 12.1, 5.1, border=False)
footer(s, n := nxt())

# 6 Data -------------------------------------------------------------------------------------------
s = new(notes="Nine tables. Point out the unique review per entry, the rejection CHECK and the append-only audit trigger.")
title(s, "Data model", "PostgreSQL 15 · 7 Alembic migrations, each tested with upgrade → downgrade → upgrade")
picture(s, IMG / "er-diagram.png", 0.6, 1.75, 8.4, 5.1, border=False)
bullets(s, 9.3, 2.0, 3.5, 4.8, ["One final review per entry (unique)", "Reject needs reason + note (DB CHECK)",
                                 "Audit log: trigger blocks UPDATE/DELETE", "Snapshots never updated, de-duplicated by hash",
                                 "Category details in versioned JSONB"], size=15)
footer(s, n := nxt())

# 7 LLD ----------------------------------------------------------------------------------------------
s = new(notes="Low-level design of the most important transaction.")
title(s, "Low-level design: the verification decision")
picture(s, IMG / "sequence-verification.png", 0.6, 1.3, 7.6, 5.5, border=False)
bullets(s, 8.5, 1.6, 4.3, 5.2, ["Row lock: two admins cannot decide at once", "Already decided → 409; consent withdrawn → 403",
                                 "Basis frozen: document-supported or self-declared", "Note is not copied into the audit log",
                                 "One commit: review + status + audit + snapshot"], size=15)
footer(s, n := nxt())

# 8 Assessment -----------------------------------------------------------------------------------------
s = new(notes="Two separate outputs, never combined. Missing data lowers confidence only. Thresholds are uncalibrated.")
title(s, "Rule-based assessment (rules-v1.0, pre-ML)", "Two separate outputs – never combined into one number")
for i, (h, items) in enumerate([
    ("Profile Confidence", ["How complete, verified, document-supported and recent the evidence is",
                            "6 parts: completeness 10, coverage 30, verification 20, documents 15, freshness 15, continuity 10",
                            "Bands: LOW < 40 ≤ MEDIUM < 70 ≤ HIGH"]),
    ("Financial Activity", ["Verified entries only: money in, money out, net surplus",
                            "Startups monthly; farmers against their own crop cycles",
                            "Invoices and summaries never counted as income"])]):
    x = 0.6 + i * 6.2
    card(s, x, 1.95, 5.9, 3.6, fill=PALE)
    text(s, x + 0.35, 2.2, 5.2, 0.6, h, size=22, font=HEAD, bold=True, color=DEEP)
    bullets(s, x + 0.35, 2.9, 5.2, 2.6, items, size=15)
card(s, 0.6, 5.8, 12.1, 0.95, fill=MOSS)
text(s, 0.9, 5.8, 11.6, 0.95, "Repayment: UNAVAILABLE for first-time borrowers, or descriptive OBSERVED. Missing information is "
                              "never treated as negative behaviour.", size=16, color=DEEP, anchor=MSO_ANCHOR.MIDDLE)
footer(s, n := nxt())

# 9 Security ---------------------------------------------------------------------------------------
s = new(notes="Security and privacy by design. Mention honestly what is not done yet: KMS, virus scanning, shared rate limiter.")
title(s, "Security and privacy by design")
items = [("Accounts", "Argon2id · HttpOnly JWT cookie · CSRF · login throttling"),
         ("Access", "Roles + ownership checks: another borrower's entry returns 404"),
         ("Consent", "No processing without core consent; withdrawal pauses, keeps history"),
         ("Documents", "Type by signature · ≤ 5 MB · Fernet encryption at rest · audited download"),
         ("Audit", "Append-only, enforced by a PostgreSQL trigger"),
         ("Not yet", "KMS, virus scanning, shared rate limiter, HTTPS deployment")]
for i, (h, b) in enumerate(items):
    col, row = i % 3, i // 3
    x, y = 0.6 + col * 4.1, 1.6 + row * 2.6
    card(s, x, y, 3.8, 2.3, fill=PALE if h != "Not yet" else RGBColor(0xFB, 0xF1, 0xDD))
    text(s, x + 0.3, y + 0.25, 3.2, 0.5, h, size=20, font=HEAD, bold=True, color=DEEP)
    text(s, x + 0.3, y + 0.85, 3.2, 1.4, b, size=15)
footer(s, n := nxt())

# 10–12 Demo screenshots -------------------------------------------------------------------------------
for t, sub, shots, note in [
    ("Demo: borrower journey", "Genuine screenshots from the running app, synthetic accounts",
     [("11-add-evidence-form.jpg", "Evidence form generated from the category registry"),
      ("14-rejected-entry-with-resubmission.jpg", "Rejected entry with reason and linked resubmission")],
     "Live demo first; these are the fallback."),
    ("Demo: administrator", "Review queue, decision with reasons, borrower audit trail",
     [("23-admin-evidence-review.jpg", "Evidence review with documents and decision"),
      ("28-admin-borrower-audit-activity.jpg", "Borrower audit trail (append-only)")],
     "Show reject with reason, then verify."),
    ("Demo: assessment", "Separate outputs, seasonal chart, explanations",
     [("16-assessment-farmer-breakdown-and-seasonal-chart.jpg", "Farmer: breakdown and crop-cycle chart"),
      ("20-assessment-startup-monthly.jpg", "Startup: monthly money in and out")],
     "Point at the disclaimer and the table view of the chart.")]:
    s = new(notes=note)
    title(s, t, sub)
    for i, (f, cap) in enumerate(shots):
        x = 0.6 + i * 6.2
        picture(s, SHOTS / f, x, 1.85, 5.9, 4.4)
        text(s, x, 6.35, 5.9, 0.4, cap, size=12, color=MUTED, align=PP_ALIGN.CENTER)
    footer(s, n := nxt())

# 13 Testing -----------------------------------------------------------------------------------------
s = new(notes="Run pytest live if time allows. Mention the bug found during screenshot capture and its retest.")
title(s, "Testing and results", "Actual results, 21 Dec 2026")
for i, (num, lab) in enumerate([("90 / 90", "automated backend tests pass"), ("31", "functional test cases with actual results"),
                                ("4", "defects found in browser checks, all fixed and retested")]):
    x = 0.6 + i * 4.1
    card(s, x, 1.85, 3.8, 2.3, fill=MOSS)
    text(s, x, 2.0, 3.8, 1.2, num, size=54, font=HEAD, bold=True, color=FOREST, align=PP_ALIGN.CENTER)
    text(s, x + 0.3, 3.3, 3.2, 0.8, lab, size=15, color=INK, align=PP_ALIGN.CENTER)
bullets(s, 0.6, 4.55, 12.1, 2.3, [
    "Unit: 24 assessment-engine tests (thresholds, crop cycles, nothing pending counts, first-time borrower)",
    "API: auth/RBAC, consent, evidence, documents, verification, audit, snapshots; tests run only on creditpro_test",
    "End to end: register → consent → submit → upload → reject → resubmit → verify → assessment over HTTP",
    "Gap: no automated frontend tests yet – first item of the Sprint 2 backlog"], size=15)
footer(s, n := nxt())

# 13b Experiments --------------------------------------------------------------------------------------
s = new(notes="All data is synthetic and there are no repayment outcomes, so we claim no accuracy. The weakness is a real "
              "finding: verification and document support are ratios, so one good entry earns full marks. "
              "Carbon figures are CodeCarbon estimates from CPU load.")
title(s, "Preliminary experiments", "1,000 synthetic profiles on the real rules engine – rule behaviour only, not accuracy")
picture(s, ROOT / "docs" / "research" / "confidence-ladder.png", 0.6, 1.85, 6.2, 4.6, border=False)
bullets(s, 7.2, 1.95, 5.5, 4.6, [
    "Five intended rule properties held in all 1,000 cases",
    "Monthly rule called 867 of 1,000 synthetic farmers irregular; the crop-cycle rule called 92 irregular",
    "Weakness found: one verified entry already reaches MEDIUM, two reach HIGH",
    "Shifting both thresholds by 5 points changes 13–15% of bands, so calibrate thresholds first",
    "Carbon test log: about 0.06 g CO2e per test-suite run (estimate)"], size=16)
footer(s, n := nxt())

# 14 Retrospective -----------------------------------------------------------------------------------
s = new(notes="This is a draft from the development log. The team must agree it.")
title(s, "Sprint 1 retrospective (draft for team agreement)")
cols = [("Went well", ["Vertical slices: API + UI + tests", "Security built in from day one", "Outputs kept separate end to end"]),
        ("Went poorly", ["All commits by one member", "Rules needed recalibration", "No daily scrum record kept"]),
        ("Ideas", ["Playwright smoke tests", "Expert calibration session", "Whole modules per member"]),
        ("Actions", ["Record Sprint 2 owners", "Set up MS Planner board", "Guide review of rule limits"])]
for i, (h, its) in enumerate(cols):
    x = 0.6 + i * 3.08
    card(s, x, 1.6, 2.85, 4.0, fill=PALE)
    text(s, x + 0.25, 1.85, 2.4, 0.5, h, size=20, font=HEAD, bold=True, color=DEEP)
    bullets(s, x + 0.25, 2.55, 2.4, 2.9, its, size=15)
footer(s, n := nxt())

# 15 TRL -------------------------------------------------------------------------------------------
s = new(notes="Declare TRL 3 and say clearly what is not claimed.")
title(s, "Readiness: TRL 3 – proof of concept")
card(s, 0.6, 1.6, 5.6, 3.9, fill=MOSS)
text(s, 0.95, 1.85, 5.0, 0.6, "Evidence", size=22, font=HEAD, bold=True, color=DEEP)
bullets(s, 0.95, 2.55, 5.0, 2.8, ["Critical functions implemented end to end", "90/90 tests; 31 test cases with actual results",
                                   "Live demo + 29 genuine screenshots", "Architecture, HLD, LLD, functional spec"], size=15)
card(s, 6.5, 1.6, 6.2, 3.9, fill=PALE)
text(s, 6.85, 1.85, 5.6, 0.6, "Not claimed", size=22, font=HEAD, bold=True, color=DEEP)
bullets(s, 6.85, 2.55, 5.6, 2.8, ["Prediction of repayment or creditworthiness", "Calibrated thresholds (they are assumptions)",
                                   "Any ML model or model results", "Real users, real data or lender use",
                                   "Production deployment or certification"], size=15)
text(s, 0.6, 5.85, 12.1, 0.8, "Why not TRL 4 yet: no usability sessions, no expert calibration of the rules, no frontend tests, "
                              "no deployment.", size=16, italic=True, color=MUTED)
footer(s, n := nxt())

# 16 Next --------------------------------------------------------------------------------------------
s = new(True, "Close with Sprint 2 plan and the open items the team must resolve.")
text(s, 0.8, 0.6, 11.7, 0.9, "Sprint 2 and open items", size=36, font=HEAD, bold=True, color=WHITE)
left = ["Frontend and end-to-end tests", "Rule calibration with guide and experts", "Usability sessions (with consent)",
        "Mobile layout and regional languages", "Hardening: shared rate limiter, virus scan, KMS"]
right = ["Record each member's contribution and Sprint 2 module owners",
         "Read the base paper; add team, guide and indexing to the validation form",
         "Keep daily scrum notes in MS Planner / OneNote"]
text(s, 0.8, 1.8, 5.8, 0.5, "Planned", size=20, font=HEAD, bold=True, color=AMBER)
bullets(s, 0.8, 2.45, 5.8, 4.2, left, size=16, color=WHITE)
text(s, 7.0, 1.8, 5.6, 0.5, "Team to resolve before grading", size=20, font=HEAD, bold=True, color=AMBER)
bullets(s, 7.0, 2.45, 5.6, 4.2, right, size=16, color=WHITE)
footer(s, n := nxt(), dark=True)

prs.save(OUT)
print(OUT, len(prs.slides), "slides")
