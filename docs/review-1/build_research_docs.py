"""Build the research and planning documents for Review 1.

Run from the repository root:  python3 docs/review-1/build_research_docs.py
Reads docs/research/results.json, docs/sustainability/emissions.csv and the markdown files in this folder.
Bibliographic details were checked against Crossref on 22 Dec 2026. Names, attendance and signatures stay blank.
"""

from __future__ import annotations

import csv
import json
import re
import statistics
from datetime import date, timedelta

import docx
import matplotlib
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from build_review_packet import OUT, ROOT, TODO, add_rich, bullets, md_block_to_doc, new_doc, para, table
from references import REFS

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES = json.loads((ROOT / "docs/research/results.json").read_text())
CARBON = list(csv.DictReader((ROOT / "docs/sustainability/emissions.csv").open()))
CHART = ROOT / "docs/research/confidence-ladder.png"
ARCH = ROOT / "docs/research/article-architecture.png"


def tidy_tables(d, auto_width=False):
    """Keep rows whole across pages, repeat header rows and optionally size columns by content."""
    for t in d.tables:
        for i, row in enumerate(t.rows):
            pr = row._tr.get_or_add_trPr()
            if pr.find(qn("w:cantSplit")) is None:
                pr.append(OxmlElement("w:cantSplit"))
            if i == 0:
                pr.append(OxmlElement("w:tblHeader"))
        if auto_width:
            cols = [[c.text for c in col.cells] for col in t.columns]
            need = [max(max(len(w) for x in c for w in (x.split() or [""])) * 0.21 + 0.5, 1.2) for c in cols]
            want = [max(min(sum(map(len, c)) / len(c), 90), 4) for c in cols]
            spare = max(16 - sum(need), 0)
            t.autofit = False
            for i, col in enumerate(t.columns):
                w = Cm(need[i] + spare * want[i] / sum(want))
                col.width = w
                for c in col.cells:
                    c.width = w


def add_ref(p, ref, size=None):
    """Reference text with the venue (marked _like this_) in italics."""
    for i, part in enumerate(ref.split("_")):
        add_rich(p, part, italic=i % 2 == 1, size=size)


def heading_block(d, title, subtitle):
    d.add_heading(title, level=1)
    para(d, subtitle)
    para(d, "Project: CreditPro · 21CSP401L / 21CSP402L Major Project · Review 1 · Product-oriented (TRL)", size=10)
    para(d, "Team and guide: " + TODO.format("names, register numbers, guide"), size=10)


def md_doc(source, target, title, subtitle):
    text = (OUT / source).read_text(encoding="utf-8")
    text = re.sub(r"\[([^\]]+)\]\((?!TO)[^)]+\)", r"\1", text)
    text = re.sub(r"^> ?", "", text, flags=re.M)
    parts = re.split(r"^## ", text, flags=re.M)
    d = new_doc()
    heading_block(d, title, subtitle)
    md_block_to_doc(d, parts[0].split("\n", 1)[1])
    for p in parts[1:]:
        h, body = p.split("\n", 1)
        d.add_heading(h.replace("**", "").strip(), level=1)
        md_block_to_doc(d, body)
    tidy_tables(d, auto_width=True)
    d.save(OUT / target)


# ------------------------------------------------------------------------------------------ base papers
def build_base_paper():
    d = new_doc()
    heading_block(d, "Base Paper Analysis", "Published research that CreditPro builds on, and how our own article differs")
    para(d, "**How these were checked:** title, authors, venue, year and DOI were confirmed in Crossref on 22 Dec 2026. "
            "The recommended base paper was read in full text. The other papers are summarised from their published "
            "abstracts or titles only, so read them before relying on them.")
    d.add_heading("1. Base paper and our article are different things", level=1)
    table(d, ["", "Base paper", "Our initial research article"], [
        ["What it is", "A genuine paper already published by other researchers", "Our own unpublished draft about CreditPro"],
        ["Purpose", "Gives the research foundation and the gap we address", "Reports our problem, method, system and preliminary results"],
        ["Results in it", "Belong to its authors; we cite them", "Only what we ran on our own prototype"],
        ["File", "This document (find the paper through its DOI)", "`Initial Research Article - CreditPro (IEEE draft).docx`"]], widths=[2.8, 6.4, 6.8])
    d.add_heading("2. Recommended base paper", level=1)
    add_ref(d.add_paragraph(), REFS["simumba2021"])
    para(d, "**Free to read (CC BY 4.0):** https://www.mdpi.com/2073-8994/13/4/575")
    para(d, "**What it did:** combined mobile application, satellite and public geospatial data to score farmers in rural Cambodia "
            "who lack financial history. It used one-year loans from 2018 to 2019 (245 repaid, 43 defaulted) and trained seven "
            "types of model on four data combinations.")
    para(d, "**What it found:** using all three sources performed significantly better than mobile data alone. Mean accuracy improved by 18 percentage points "
            "and mean F1 by 0.149. Random forest on all three sources reached 0.881 accuracy on held-out data. The authors warn "
            "that the held-out sample was small and ask for repeated validation on larger data.")
    para(d, "**Why it fits CreditPro:**")
    bullets(d, ["Same users: smallholder farmers without the financial history that scoring normally needs.",
                "Same belief: several kinds of alternative evidence say more than one.",
                "It asks for borrower permission, privacy, data security and fair choice of variables. CreditPro builds consent, "
                "encryption and audit into the system.",
                "It notes that missing data is a common problem for this group. CreditPro makes missing data an explicit, "
                "non-negative status.",
                "It notes that simpler models are easier for stakeholders to understand. CreditPro uses published rules."])
    table(d, ["Aspect", "Base paper", "CreditPro"], [
        ["Users", "Smallholder farmers (rural Cambodia)", "Farmers and early-stage startups (India)"],
        ["Data", "Mobile application, satellite and public map data", "18 structured evidence categories entered by the borrower"],
        ["Documents", "Whether a photo of an ID or land document was uploaded is a model input", "A person checks the document itself; it is stored encrypted"],
        ["Method", "Seven trained models, including logistic regression and random forest", "Deterministic published rules; no ML"],
        ["Output", "Good or bad borrower classification", "Profile Confidence and Financial Activity, kept separate; no credit decision"],
        ["Missing data", "Filled in with mean values", "Shown as unavailable, never as negative"],
        ["Evaluation", "Accuracy, AUC and F1 on real loan outcomes", "Rule-behaviour checks on synthetic data; no accuracy claim"]], widths=[2.4, 6.4, 7.2])
    para(d, "**Limits to state openly:** we do not reproduce or outperform the base paper. It has real loan outcomes and predicts; "
            "CreditPro has neither, so the two cannot be compared on accuracy. CreditPro does not use satellite or map data; that "
            "is a possible future extension. The base paper was tested on farmers only. Its authors say the approach could suit other borrowers if other variables are collected; it does not test startups.")
    d.add_heading("3. Other suitable base papers", level=1)
    table(d, ["Paper", "Relevance", "Why it is not the first choice"], [
        [REFS["bjorkegren"], "Mobile phone behaviour predicts repayment for people with thin or no financial history", "Uses call records and a telecom lender; no farmers or verified evidence"],
        [REFS["simumba2018"], "Same research group; derives alternative scoring factors from stakeholder requirements for farmers", "Behind a paywall, so the team could not read it in full"],
        [REFS["oskarsdottir"], "Shows alternative data can add value to credit scoring", "Relies on call networks and bank data"],
        [REFS["berg"], "Simple digital-footprint variables match the information content of bureau scores", "Online shoppers, not farmers or startups"]], widths=[7.2, 5, 3.8], size=9)
    d.add_heading("4. Supporting papers for the design choices", level=1)
    table(d, ["Paper", "Used for"], [
        [REFS["bucker"], "Transparency and auditability as requirements in credit scoring"],
        [REFS["rudin"], "Preferring interpretable models for high-stakes decisions"],
        [REFS["kozodoi"], "Fairness measures needed before any later ML phase"],
        [REFS["dimaggio"], "Evidence that alternative data helps thin-file borrowers"],
        [REFS["dastile"], "Survey of the predictive approaches CreditPro deliberately does not use yet"]], widths=[10, 6], size=9)
    d.add_heading("5. Research gap", level=1)
    bullets(d, ["The reviewed studies mainly ask whether alternative data improves **prediction**. They pay less attention, in their "
                "abstracts, to how a borrower's evidence is verified and explained before any model is used.",
                "Data completeness and financial behaviour are easily mixed in one score, so missing data can look like risk.",
                "Farm income follows crop cycles, while month-by-month regularity rules suit salaried or business income."])
    para(d, "This gap rests on the ten papers listed here, not on a full systematic review. The team should widen the survey "
            "(Review 0 expects 15 to 20 papers for research projects) and confirm the gap with the guide.")
    d.add_heading("6. Before the review", level=1)
    bullets(d, ["Every member reads the base paper (PDF supplied with this packet; 17 pages).",
                "Confirm the choice with the guide.",
                "Look up each paper's indexing (Scopus / SCI) and impact factor; these were not checked."])
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                if "_" in c.text:
                    ref = c.text
                    c.text = ""
                    add_ref(c.paragraphs[0], ref, size=9)
    tidy_tables(d)
    d.save(OUT / "Base Paper Analysis - CreditPro.docx")


# --------------------------------------------------------------------------------------------- article
def chart():
    rows = RES["ladder"]
    fig, ax = plt.subplots(figsize=(3.5, 2.5), dpi=300)
    plt.rcParams["font.family"] = "Times New Roman"
    ys = range(len(rows))
    vals = [r["document_supported"] for r in rows]
    ax.barh(ys, vals, height=0.55, color="#2a6f97")
    for y, r in zip(ys, rows):
        ax.text(r["document_supported"] + 1.5, y, f"{r['document_supported']} ({r['band']})", va="center", fontsize=7.5, family="Times New Roman",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
    for x in (40, 70):
        ax.axvline(x, color="#777777", lw=0.7, ls="--", zorder=0)
    ax.set_yticks(list(ys), [r["step"] for r in rows], fontsize=8, family="Times New Roman")
    ax.set_xticks([0, 40, 70, 100], ["0", "40", "70", "100"], fontsize=8, family="Times New Roman")
    ax.set_xlim(0, 122)
    ax.invert_yaxis()
    ax.set_xlabel("Profile Confidence points", fontsize=8, family="Times New Roman")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(CHART)
    plt.close(fig)
    layers = [("Client", "React and TypeScript: borrower and admin screens"),
              ("API", "FastAPI: session, CSRF, role and consent checks"),
              ("Services", "Evidence, verification, assessment, audit"),
              ("Storage", "PostgreSQL and encrypted document files")]
    fig, ax = plt.subplots(figsize=(3.5, 2.3), dpi=300)
    for i, (h, b) in enumerate(layers):
        y = 3 - i
        ax.add_patch(plt.Rectangle((0, y), 10, 0.68, facecolor="#eef4f8", edgecolor="#2a6f97", lw=0.8))
        ax.text(5, y + 0.47, h, ha="center", va="center", fontsize=8.5, weight="bold", family="Times New Roman")
        ax.text(5, y + 0.19, b, ha="center", va="center", fontsize=8, family="Times New Roman")
        if i < 3:
            ax.annotate("", (5, y - 0.31), (5, y), arrowprops={"arrowstyle": "->", "lw": 0.8})
    ax.set_xlim(-0.1, 10.1)
    ax.set_ylim(-0.05, 3.75)
    ax.axis("off")
    fig.tight_layout(pad=0.2)
    fig.savefig(ARCH)
    plt.close(fig)


def columns(section, n):
    cols = section._sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        section._sectPr.append(cols)
    cols.set(qn("w:num"), str(n))
    cols.set(qn("w:space"), "360")


def build_article():
    chart()
    order = ["simumba2021", "simumba2018", "simumba2017", "bjorkegren", "oskarsdottir", "berg", "dimaggio", "bucker", "rudin", "kozodoi", "dastile"]
    num = {k: i for i, k in enumerate(order, 1)}
    r, pc, sens = RES["regularity"], RES["property_checks"], RES["band_change_percent"]
    lad = {x["step"]: x for x in RES["ladder"]}
    n = RES["n"]
    assert all(v == n for v in pc.values()), "a property check failed; rewrite the results text"
    band_w = [v for k, v in sens.items() if "weight x" in k]
    mean_wh = statistics.fmean(float(x["energy_consumed"]) for x in CARBON) * 1000
    mean_g = statistics.fmean(float(x["emissions"]) for x in CARBON) * 1000

    def c(t):
        return re.sub(r"\{(\w+)\}", lambda m: f"[{num[m.group(1)]}]", t)

    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Times New Roman", Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    st.paragraph_format.space_after = Pt(0)
    s0 = d.sections[0]
    s0.page_width, s0.page_height = Cm(21), Cm(29.7)
    s0.top_margin, s0.bottom_margin, s0.left_margin, s0.right_margin = Cm(1.9), Cm(2.5), Cm(1.6), Cm(1.6)

    def centered(t, size, **k):
        p = d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_rich(p, t, size=size, **k)
        p.paragraph_format.space_after = Pt(6)
        return p

    centered("CreditPro: A Consent-First, Rule-Based Evidence Profile for Farmers and Startups with Thin Credit Files", 22)
    centered(TODO.format("author names, department, SRM Institute of Science and Technology, city, email"), 10)
    centered("Initial draft for Review 1. Not submitted or peer reviewed.", 9, italic=True)
    columns(d.add_section(WD_SECTION.CONTINUOUS), 2)

    def body(t, size=10, indent=True):
        p = d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if indent:
            p.paragraph_format.first_line_indent = Cm(0.5)
        add_rich(p, c(t), size=size)
        p.paragraph_format.space_after = Pt(3)

    def h1(t):
        p = d.add_heading(level=1)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q = p.add_run(t)
        q.font.name, q.font.size, q.font.bold, q.font.small_caps = "Times New Roman", Pt(10), False, True
        q.font.color.rgb = docx.shared.RGBColor(0, 0, 0)
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(8), Pt(4)

    def h2(t):
        p = d.add_heading(level=2)
        q = p.add_run(t)
        q.font.name, q.font.size, q.font.bold, q.font.italic = "Times New Roman", Pt(10), False, True
        q.font.color.rgb = docx.shared.RGBColor(0, 0, 0)
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(6), Pt(3)

    def cap(t, center=True, before=0):
        p = d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(before)
        add_rich(p, t, size=8)
        p.paragraph_format.space_after = Pt(4)
        return p

    def pic(path, caption):
        p = d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=Cm(8.5))
        cap(caption, center=False)

    def tab(caption, header, rows, widths):
        cap(caption, before=6).paragraph_format.keep_with_next = True
        t = table(d, header, rows, widths=widths, size=8)
        for row in t.rows:
            trPr = row._tr.get_or_add_trPr()
            trPr.append(OxmlElement("w:cantSplit"))

    body("**Abstract—Farmers and early-stage startups may earn regularly yet have little formal credit history. Existing work on "
         "alternative data concentrates on predicting repayment. This paper addresses an earlier step: turning a borrower's own "
         "records into verified, explainable evidence. We present CreditPro, a consent-first web prototype in which borrowers "
         "submit structured evidence with encrypted documents, administrators verify each entry, and a deterministic rules engine "
         "reports Profile Confidence and Financial Activity as two separate outputs. Missing information is reported as "
         f"unavailable, never as negative behaviour. On {n:,} synthetic profiles, five intended rule properties held in every case. On "
         f"synthetic farm income, a month-by-month rule labelled {r['monthly']['IRREGULAR'] / n:.1%} of cases irregular, against "
         f"{r['crop_cycle']['IRREGULAR'] / n:.1%} for a crop-cycle rule. The experiments also exposed a weakness: one "
         "verified entry can lift a profile to the medium band. No real borrower data or repayment outcomes were used, so no "
         "predictive accuracy is claimed.**", size=9, indent=False)
    body("**Index Terms—alternative data, thin-file borrowers, financial inclusion, explainability, rule-based systems, consent, smallholder farmers**", size=9, indent=False)

    h1("I. Introduction")
    body("Lenders usually rely on formal credit history. People without one are hard to assess even when they earn and pay "
         "regularly. Smallholder farmers are a clear example: prior work reports that they struggle to obtain loans because the "
         "financial history needed for scoring is missing {simumba2021}–{simumba2017}. New businesses face a similar problem.")
    body("Alternative data offers one response, and several studies report that it carries useful information "
         "{bjorkegren}–{dimaggio}. These studies generally begin once data has been collected and ask how well it predicts "
         "repayment. We ask what should happen before that: how can a borrower's evidence be collected with consent, checked, and "
         "explained without treating gaps as bad behaviour?")
    body("The contributions of this draft are: (1) an evidence model with 18 categories for farmers and startups; (2) a rules "
         "engine that keeps evidence quality apart from financial activity; (3) a working prototype with human verification, "
         "encrypted documents and an append-only audit trail; and (4) preliminary checks of how the rules behave, including where "
         "they fail to behave as we would like. CreditPro is not a lender and does not produce a credit score.")

    h1("II. Related Work")
    h2("A. Base paper")
    body("Our base paper is Simumba et al. {simumba2021}, who combine mobile application, satellite and public geospatial data to score "
         "farmers in rural Cambodia. They train seven types of model on loans with known outcomes (245 repaid, 43 defaulted). Using all three sources "
         "raised mean accuracy by 18 percentage points over mobile data alone, although the authors note that their held-out sample was small.")
    body("We share their users and their view that several kinds of evidence are better than one. They also call for borrower "
         "permission, data security and fair variable selection, which we treat as system requirements. We differ in three ways. They use the "
         "upload of a document photo as a model input, while we have a person verify the document. They fill missing values with means, while we "
         "report them as unavailable. They predict repayment, while we stop before prediction.")
    h2("B. Alternative data")
    body("The same group earlier used reports from a farming application {simumba2017} and derived scoring factors from stakeholder "
         "requirements {simumba2018}. Björkegren and Grissen show that mobile phone "
         "behaviour predicts repayment, including for people with no financial history {bjorkegren}. Óskarsdóttir et al. report gains from "
         "call networks {oskarsdottir}. Berg et al. find that simple digital-footprint variables match the information content of bureau "
         "scores {berg}. Di Maggio and Ratnadiwakara find benefits for thin-file borrowers on a U.S. platform {dimaggio}.")
    h2("C. Transparency and fairness")
    body("Bücker et al. treat transparency and auditability as requirements for credit scoring {bucker}. Rudin argues that inherently "
         "interpretable models should be preferred for high-stakes decisions {rudin}. Kozodoi et al. compare fairness measures and "
         "the trade-off with profit {kozodoi}. Dastile et al. survey statistical and machine learning methods for scoring {dastile}.")
    h2("D. Gap")
    body("Within this limited set of papers, the main question is prediction. Three practical matters receive less "
         "attention: verifying evidence with a human before use, separating missing data from poor behaviour, and judging farm "
         "income by crop cycle. This is not a systematic review, and a wider survey is still required.")

    h1("III. Proposed Methodology")
    h2("A. Evidence and verification")
    body("A borrower must give core consent before a profile can be created. Each evidence entry belongs to one of 18 categories, with "
         "fields validated for that category, and has a cash role such as inflow, outflow, obligation, repayment, activity or "
         "summary. An administrator verifies or rejects each entry once. A rejection needs a reason, and the borrower may send one "
         "linked correction. Only verified entries affect the financial figures.")
    h2("B. Profile Confidence")
    body("Profile Confidence describes the evidence, not the borrower. It adds six components over a 365-day window (Table I). Bands "
         "are low (below 40), medium (40–69) and high (70 or more). Weights and thresholds are design assumptions and have not been calibrated.")
    tab("TABLE I. PROFILE CONFIDENCE COMPONENTS", ["Component", "Max", "Basis"], [
        ["Completeness", "10", "Share of six profile fields filled"], ["Coverage", "30", "Verified evidence in four areas"],
        ["Verification", "20", "Verified share of submitted entries"], ["Documents", "15", "Self-declared entries count half"],
        ["Freshness", "15", "Areas with recent evidence"], ["Continuity", "10", "Seasons (farmer) or months (startup)"]], [2.3, 1.1, 5.1])
    h2("C. Financial Activity")
    body("Financial Activity reports money in, money out and net surplus from verified entries. Invoices and bank or tax summaries are "
         "never added to income, which avoids double counting. If there is no verified income, no surplus is shown.")
    body("Regularity depends on the segment. For startups, income is regular if it arrives in at least 75% of months and its "
         "coefficient of variation is at most 0.5. For farmers, the engine checks whether verified farm income follows each completed "
         "crop cycle, during it or within 120 days. Recorded crop failures are not counted against the farmer.")
    h2("D. Missing information")
    body("A borrower with no loan history receives the repayment status unavailable, with a note that this is not negative. Missing "
         "areas reduce Profile Confidence only.")

    h1("IV. System Architecture and Implementation")
    pic(ARCH, "Fig. 1. CreditPro architecture. Arrows show calls from each layer to the one below.")
    body("CreditPro is a modular monolith (Fig. 1). A React and TypeScript client calls a FastAPI service backed by PostgreSQL. We chose one "
         "deployable service so that a decision, its audit record and any new assessment snapshot are saved in a single "
         "transaction.")
    body("Passwords are hashed with Argon2id. Sessions use an HttpOnly cookie with CSRF protection. Access is checked by role and by "
         "ownership. Documents are checked by file signature and encrypted before storage. A database trigger blocks changes to audit "
         "rows. Each snapshot stores the rule version and a hash of the rule settings, so a result can be traced to the rules that produced it.")
    body("The prototype runs locally. It has no managed key service, virus scanning or shared rate limiter yet.")

    h1("V. Preliminary Results")
    h2("A. Setup")
    body(f"All experiments call the prototype's own engine (rules-v1.0) with a fixed seed. Profiles and evidence are synthetic and "
         f"randomly generated. The sample has {n:,} profiles, half farmers and half startups, with 0 to 12 entries each. There are no repayment outcomes, so "
         "accuracy, AUC and default rates cannot be measured.")
    h2("B. Software tests")
    body("The backend suite of 90 automated tests passed on 22 December 2026. A set of 31 functional test cases was also run and passed. The client "
         "has no automated tests yet.")
    h2("C. Rule properties")
    tab(f"TABLE II. PROPERTY CHECKS ON {n:,} SYNTHETIC PROFILES", ["Property", "Held"], [
        ["Same input gives the same result", f"{pc['repeat_run_identical']:,}"],
        ["Unverified entries leave financial figures unchanged", f"{pc['unverified_entries_leave_financials_unchanged']:,}"],
        ["Invoices and summaries leave totals unchanged", f"{pc['invoices_and_summaries_leave_totals_unchanged']:,}"],
        ["No repayment entries gives status unavailable", f"{pc['no_repayment_history_is_unavailable']:,}"],
        ["No income gives no surplus figure", f"{pc['no_income_gives_no_surplus_figure']:,}"]], [6.9, 1.6])
    body("All five properties held in every case (Table II). This shows that the implementation follows its specification. It does not show that the "
         "specification is a good measure of creditworthiness.")
    h2("D. Crop-cycle and monthly regularity")
    body(f"We generated {n:,} synthetic farmers with one or two harvested crop cycles, where each harvest had an 85% chance of a recorded sale. "
         "The same income was then judged by both rules (Table III).")
    labels = ["REGULAR", "VARIABLE", "IRREGULAR", "INSUFFICIENT_DATA"]
    tab("TABLE III. SAME FARM INCOME UNDER TWO RULES", ["Label", "Crop-cycle", "Monthly"],
        [[x.replace("_", " ").capitalize(), str(r["crop_cycle"].get(x, 0)), str(r["monthly"].get(x, 0))] for x in labels], [3.7, 2.4, 2.4])
    body(f"The monthly rule called no farmer regular and {r['monthly']['IRREGULAR']} irregular. The crop-cycle rule called "
         f"{r['crop_cycle']['REGULAR']} regular. This partly follows from how the data was generated, since sales were placed after harvests. It "
         "illustrates the mismatch between monthly rules and seasonal income; it does not show which label is correct for real farmers.")
    h2("E. Growth of Profile Confidence")
    pic(CHART, "Fig. 2. Profile Confidence for one synthetic farmer as document-supported, verified entries are added. Dashed lines mark the band limits.")
    body(f"Fig. 2 adds one verified entry at a time. A complete profile alone scores {lad['Profile only']['document_supported']}. A single crop-cycle entry "
         f"raises it to {lad['+ crop cycle']['document_supported']}, already in the medium band, and a second entry reaches "
         f"{lad['+ produce sale']['document_supported']}, in the high band. This is too generous. Verification and document support are ratios, so one good entry "
         "earns full marks. A minimum number of entries per band is a likely correction.")
    h2("F. Sensitivity")
    body(f"Moving both thresholds by 5 points changed the band of {min(sens['thresholds -5 points'], sens['thresholds +5 points'])}% to "
         f"{max(sens['thresholds -5 points'], sens['thresholds +5 points'])}% of profiles; moving them by 10 points changed "
         f"{min(sens['thresholds -10 points'], sens['thresholds +10 points'])}% to {max(sens['thresholds -10 points'], sens['thresholds +10 points'])}%. Changing any one "
         f"weight by 20% changed {min(band_w)}% to {max(band_w)}%. In this sample the bands depend more on the thresholds than on any single weight, so "
         "thresholds should be calibrated first.")
    h2("G. Energy use")
    body(f"CodeCarbon estimated an average of {mean_wh:.3f} Wh and {mean_g:.3f} g CO2e for one run of the test suite, over {len(CARBON)} runs on an Apple M2 "
         "laptop using the grid factor for India. CPU power was estimated from load, not measured, and other running programs were included.")

    h1("VI. Limitations and Ethics")
    body("The study uses synthetic data only. The rules are uncalibrated, and no borrower, lender or domain expert has evaluated them. Season "
         "boundaries are national approximations. Human verification can itself be mistaken or biased. The system handles sensitive "
         "data, so any pilot needs informed consent, security review and ethical approval.")

    h1("VII. Conclusion and Future Work")
    body("CreditPro shows that evidence from thin-file borrowers can be collected, verified and explained while keeping missing data separate "
         "from poor behaviour. The rules behave as specified, but the preliminary results show that confidence rises too quickly with "
         "very little evidence. Next steps are to correct this, calibrate thresholds with experts, and study usability with real "
         "users. Machine learning would be considered only with consented, labelled data and a fairness evaluation.")

    h1("Acknowledgment")
    body(TODO.format("guide and department. Also disclose the use of AI tools in writing and coding, as IEEE policy requires"))
    h1("References")
    for k in order:
        p = d.add_paragraph()
        p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(0.6), Cm(-0.6)
        p.paragraph_format.space_after = Pt(2)
        add_ref(p, f"[{num[k]}] {REFS[k]}", size=8)
    d.save(OUT / "Initial Research Article - CreditPro (IEEE draft).docx")


# --------------------------------------------------------------------------------------------- others
def build_scrum():
    d = new_doc()
    heading_block(d, "Daily Scrum Record – Sprint 1", "Sprint 1: 18 December 2026 to 8 January 2027")
    para(d, "**18 to 22 December:** no daily scrum notes were kept. The work done is recorded in Git and in the Sprint 1 document. These "
            "days are not back-filled.")
    para(d, "**From 23 December:** fill one row per member after each real stand-up. If a meeting did not happen, write “No meeting”. "
            "Copy the entries to OneNote or MS Planner, which the faculty sheet asks for.")
    day, rows = date(2026, 12, 23), []
    while day <= date(2027, 1, 8):
        if day.weekday() < 5:
            rows += [[day.strftime("%a %d %b %Y"), "", "", "", ""]] * 2
        day += timedelta(days=1)
    table(d, ["Date", "Member", "Done since last meeting", "Next", "Blockers"], rows, widths=[2.8, 2.6, 4.4, 3.8, 2.8])
    d.add_heading("Weekly supervisor meetings", level=1)
    table(d, ["Date", "Discussed", "Guide's advice", "Guide's signature"], [["", "", "", ""]] * 3, widths=[2.8, 5, 5, 3.4])
    tidy_tables(d)
    d.save(OUT / "Daily Scrum Record - CreditPro (to fill).docx")


def build_carbon():
    d = new_doc()
    heading_block(d, "Carbon Measurement Tool Test Log", "CodeCarbon test run on the CreditPro backend test suite")
    para(d, "**Tool:** CodeCarbon " + CARBON[0]["codecarbon_version"] + ", offline mode, installed outside the application.")
    para(d, f"**Machine:** {CARBON[0]['cpu_model']}, 8 GB RAM, macOS. **Grid factor:** India (IND).")
    para(d, "**Workload:** full backend test suite (`pytest -q`, 90 tests). All 90 passed in every run.")
    table(d, ["Run", "Date and time", "Duration (s)", "Energy (Wh)", "Emissions (g CO2e)"],
          [[str(i), x["timestamp"].replace("T", " "), f"{float(x['duration']):.1f}", f"{float(x['energy_consumed']) * 1000:.4f}",
            f"{float(x['emissions']) * 1000:.4f}"] for i, x in enumerate(CARBON, 1)]
          + [["**Mean**", "", f"{statistics.fmean(float(x['duration']) for x in CARBON):.1f}",
              f"{statistics.fmean(float(x['energy_consumed']) for x in CARBON) * 1000:.4f}",
              f"{statistics.fmean(float(x['emissions']) for x in CARBON) * 1000:.4f}"]])
    d.add_heading("How to read this", level=1)
    bullets(d, ["These are **estimates**. CodeCarbon had no direct power reading on this Mac and used CPU load instead.",
                "It tracked the whole machine, so other open programs are included. This helps explain why the runs differ.",
                "It covers one test workload, not hosting or everyday use. The baseline measurement is due at Review 2.",
                "Raw log: `docs/sustainability/emissions.csv`. Script: `docs/sustainability/measure_carbon.py`."])
    d.save(OUT / "Carbon Measurement Test Log - CreditPro.docx")


if __name__ == "__main__":
    build_base_paper()
    build_article()
    build_scrum()
    build_carbon()
    md_doc("01-product-backlog.md", "Product Backlog - CreditPro.docx", "Product Backlog", "Epics, user stories and acceptance criteria")
    md_doc("02-sprint-1.md", "Sprint 1 Backlog and Plan - CreditPro.docx", "Sprint 1 Backlog and Plan", "18 December 2026 to 8 January 2027")
    md_doc("04-trl-declaration.md", "TRL Declaration - CreditPro.docx", "TRL Declaration with Evidence", "Declared level: TRL 3")
    print("built")
