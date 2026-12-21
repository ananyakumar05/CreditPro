"""Render the CreditPro design diagrams to PNG (docs/design/img/).

Run: python3 docs/design/render_diagrams.py   (needs matplotlib)
The structure mirrors the Mermaid source in diagrams.md.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).parent / "img"
OUT.mkdir(exist_ok=True)

INK = "#1f2a24"
MUTED = "#5b6b63"
GREEN = "#1f5c3f"
FILL = "#eef5f0"
FILL2 = "#fff7e6"
FILL3 = "#eef2fb"
LINE = "#6b7c73"


def canvas(w, h, title):
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    ax.set_xlim(0, w * 10)
    ax.set_ylim(0, h * 10)
    ax.axis("off")
    ax.text(5, h * 10 - 4, title, fontsize=14, weight="bold", color=INK, va="top")
    return fig, ax


def box(ax, x, y, w, h, text, fill=FILL, edge=GREEN, size=8.5, weight="normal", align="center", radius=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
                                fc=fill, ec=edge, lw=1.2))
    if align == "center":
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=INK, weight=weight,
                wrap=True)
    else:
        ax.text(x + 1.2, y + h - 1.2, text, ha="left", va="top", fontsize=size, color=INK, family="monospace")
    return (x, y, w, h)


def table(ax, x, y, w, name, fields, fill=FILL):
    row = 2.6
    h = row * (len(fields) + 1) + 0.6
    ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0,rounding_size=0.8", fc="white",
                                ec=GREEN, lw=1.2))
    ax.add_patch(FancyBboxPatch((x, y - row - 0.3), w, row + 0.3, boxstyle="round,pad=0,rounding_size=0.8",
                                fc=GREEN, ec=GREEN))
    ax.text(x + w / 2, y - row / 2 - 0.15, name, ha="center", va="center", fontsize=8.5, color="white",
            weight="bold")
    for i, f in enumerate(fields):
        ax.text(x + 1, y - row * (i + 1.5) - 0.3, f, fontsize=6.8, color=INK, va="center", family="monospace")
    return (x, y - h, w, h)


def center(b):
    x, y, w, h = b
    return x + w / 2, y + h / 2


def edge_point(b, toward):
    """Point on the border of box b in the direction of point `toward`."""
    cx, cy = center(b)
    tx, ty = toward
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    x, y, w, h = b
    sx = (w / 2) / abs(dx) if dx else float("inf")
    sy = (h / 2) / abs(dy) if dy else float("inf")
    s = min(sx, sy)
    return cx + dx * s, cy + dy * s


def arrow(ax, a, b, label="", dashed=False, both=False, color=LINE, size=7, rad=0.0, head=True):
    ca = center(a) if len(a) == 4 else a
    cb = center(b) if len(b) == 4 else b
    p1 = edge_point(a, cb) if len(a) == 4 else a
    p2 = edge_point(b, ca) if len(b) == 4 else b
    style = "<|-|>" if both else ("-|>" if head else "-")
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=10, color=color, lw=1.1,
                                 linestyle="--" if dashed else "-", connectionstyle=f"arc3,rad={rad}"))
    if label:
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ax.text(mx, my, label, fontsize=size, color=MUTED, ha="center", va="center",
                bbox=dict(fc="white", ec="none", pad=0.6))


def legend(ax, x, y, items):
    ax.text(x, y, "Legend: " + "   ".join(items), fontsize=7, color=MUTED)


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- ER diagram
def er():
    fig, ax = canvas(16, 11, "CreditPro – ER diagram (implemented schema, Alembic head e2c7a4486b9e)")
    roles = table(ax, 3, 100, 22, "roles", ["PK id uuid", "UK name"])
    users = table(ax, 3, 86, 26, "users", ["PK id uuid", "FK role_id", "UK email", "full_name", "password_hash",
                                           "is_active", "is_synthetic"])
    consent = table(ax, 3, 55, 26, "consent_records", ["PK id uuid", "FK user_id", "consent_type", "granted",
                                                       "policy_version", "granted_at", "revoked_at"])
    prof = table(ax, 40, 100, 28, "borrower_profiles", ["PK id uuid", "FK user_id (UK)", "segment", "entity_name",
                                                         "state, district", "primary_activity", "years_active",
                                                         "segment_details jsonb"])
    evid = table(ax, 40, 70, 30, "evidence_records", ["PK id uuid", "FK borrower_profile_id", "category, flow_role",
                                                       "period_start/end", "amount numeric", "details jsonb",
                                                       "status", "FK resubmission_of_id (UK)"])
    docs = table(ax, 40, 36, 30, "evidence_documents", ["PK id uuid", "FK evidence_id", "content_type",
                                                         "size_bytes <= 5 MB", "sha256", "UK storage_key",
                                                         "encryption_scheme"])
    rev = table(ax, 82, 70, 30, "evidence_reviews", ["PK id uuid", "FK evidence_id (UK)", "FK reviewer_user_id",
                                                      "decision", "reason_code, note", "evidence_basis",
                                                      "document_count_at_review"])
    snap = table(ax, 82, 104, 34, "assessment_snapshots", ["PK id uuid", "FK borrower_profile_id",
                                                            "calculation_version", "profile_confidence_band",
                                                            "profile_confidence_breakdown", "financial_activity",
                                                            "repayment_status, repayment", "result_hash",
                                                            "FK trigger_review_id"])
    audit = table(ax, 124, 70, 30, "audit_logs (append-only)", ["PK id uuid", "action", "actor_user_id (no FK)",
                                                                 "actor_role", "entity_type, entity_id",
                                                                 "subject_user_id (no FK)", "details jsonb",
                                                                 "occurred_at"])
    arrow(ax, roles, users, "1 : N", head=False)
    arrow(ax, users, consent, "1 : N", head=False)
    arrow(ax, users, prof, "1 : 0..1", head=False)
    arrow(ax, prof, evid, "1 : N", head=False)
    arrow(ax, evid, docs, "1 : 0..3", head=False)
    arrow(ax, evid, rev, "1 : 0..1", head=False)
    arrow(ax, prof, snap, "1 : N", head=False)
    arrow(ax, rev, snap, "0..1 : N", head=False, dashed=True)
    ax.text(124, 38, "audit_logs: no foreign keys so history\nsurvives account deletion; a trigger\nrejects UPDATE and DELETE.",
            fontsize=7.5, color=MUTED)
    ax.text(72, 46, "self-link: a resubmission points\nonce to the rejected original", fontsize=7.5, color=MUTED)
    legend(ax, 3, 3, ["PK primary key", "FK foreign key", "UK unique", "line = relationship with cardinality",
                      "dashed = optional trigger link"])
    save(fig, "er-diagram.png")


# ---------------------------------------------------------------- use cases
def use_case():
    fig, ax = canvas(15, 10, "CreditPro – Use case diagram")
    sysb = (32, 6, 86, 86)
    ax.add_patch(FancyBboxPatch(sysb[:2], sysb[2], sysb[3], boxstyle="round,pad=0,rounding_size=2", fc="#fbfdfb",
                                ec=GREEN, lw=1.4))
    ax.text(34, 89, "CreditPro system boundary", fontsize=9, color=GREEN, weight="bold")

    def actor(x, y, name):
        ax.add_patch(plt.Circle((x, y + 6), 1.8, fc="white", ec=INK, lw=1.2))
        ax.plot([x, x], [y + 4.2, y - 1], color=INK, lw=1.2)
        ax.plot([x - 3, x + 3], [y + 2.5, y + 2.5], color=INK, lw=1.2)
        ax.plot([x, x - 2.5], [y - 1, y - 5], color=INK, lw=1.2)
        ax.plot([x, x + 2.5], [y - 1, y - 5], color=INK, lw=1.2)
        ax.text(x, y - 8, name, ha="center", fontsize=8.5, weight="bold", color=INK)
        return (x - 3, y - 5, 6, 13)

    borrower = actor(12, 55, "Borrower\n(Farmer / Startup)")
    admin = actor(138, 62, "Administrator")
    system = actor(138, 20, "System")

    def uc(x, y, text, fill=FILL):
        ax.add_patch(Ellipse((x, y), 30, 7, fc=fill, ec=GREEN, lw=1.1))
        ax.text(x, y, text, ha="center", va="center", fontsize=7.5, color=INK)
        return (x - 15, y - 3.5, 30, 7)

    b_ucs = ["Register / log in", "Give or withdraw consent", "Complete farmer / startup profile",
             "Submit evidence entry", "Upload supporting documents", "Edit / withdraw pending entry",
             "Resubmit rejected entry", "View assessment and history", "View progress and next steps"]
    a_ucs = ["Log in", "Review queue", "Search borrowers, view detail", "View audit trail",
             "Provision another admin", "Verify or reject evidence"]
    b_boxes = [uc(52, 84 - i * 9, t) for i, t in enumerate(b_ucs)]
    a_boxes = [uc(98, 84 - i * 9, t, FILL3) for i, t in enumerate(a_ucs)]
    s1 = uc(98, 26, "Compute assessment snapshot", FILL2)
    s2 = uc(98, 15, "Record audit event", FILL2)
    for b in b_boxes:
        arrow(ax, borrower, b, head=False, color="#9aa8a0")
    for b in a_boxes:
        arrow(ax, admin, b, head=False, color="#9aa8a0")
    arrow(ax, system, s1, head=False, color="#9aa8a0")
    arrow(ax, system, s2, head=False, color="#9aa8a0")
    arrow(ax, a_boxes[5], s1, "«include»", dashed=True)
    legend(ax, 3, 1, ["ellipse = use case", "line = actor participates", "dashed «include» = always performed as part of"])
    save(fig, "use-case-diagram.png")


# ---------------------------------------------------------------- components
def component():
    fig, ax = canvas(17, 9, "CreditPro – Component diagram (modular monolith)")
    spa = box(ax, 3, 66, 30, 10, "React SPA\nborrower + admin routes", FILL3, weight="bold")
    ax.add_patch(FancyBboxPatch((44, 10), 100, 74, boxstyle="round,pad=0,rounding_size=2", fc="#fbfdfb", ec=GREEN,
                                lw=1.4))
    ax.text(46, 81, "FastAPI application", fontsize=9, color=GREEN, weight="bold")
    r = box(ax, 48, 64, 92, 10, "Routers + dependencies: JWT cookie, CSRF, RBAC, consent gate", weight="bold")
    mods = {}
    for i, (k, t) in enumerate([("auth", "auth\naccounts,\nconsent"), ("bor", "borrowers\nprofiles"),
                                ("evi", "evidence\nregistry,\nentries"), ("ver", "verification\nreview,\ndecide"),
                                ("asm", "assessment\nengine,\nsnapshots")]):
        mods[k] = box(ax, 48 + i * 18.8, 40, 16.5, 14, t, size=7.8)
    aud = box(ax, 50, 16, 40, 10, "audit\nappend-only log", FILL2)
    store = box(ax, 104, 16, 34, 10, "encrypted_store\nMultiFernet", FILL2)
    db = box(ax, 150, 50, 18, 12, "PostgreSQL 15\n9 tables", FILL3, weight="bold")
    fs = box(ax, 150, 15, 18, 12, "Private upload\ndir *.enc (0600)", FILL3, weight="bold", size=7.8)
    arrow(ax, spa, r, "/api/v1 JSON\n+ cookies")
    for k in mods:
        arrow(ax, r, mods[k])
    arrow(ax, mods["evi"], store)
    arrow(ax, store, fs)
    arrow(ax, mods["ver"], mods["asm"])
    for k in ("auth", "evi", "ver", "asm"):
        arrow(ax, mods[k], aud, dashed=True)
    ax.add_patch(FancyArrowPatch((144, 50), (150, 55), arrowstyle="-|>", mutation_scale=10, color=LINE))
    ax.text(145, 44, "all modules\nvia SQLAlchemy", fontsize=7, color=MUTED)
    legend(ax, 3, 3, ["solid = call / data flow (verification → assessment writes the snapshot)",
                      "dashed = writes audit event", "blue = client / infrastructure", "amber = shared services"])
    save(fig, "component-diagram.png")


# ---------------------------------------------------------------- sequence
def sequence(name, title, parts, msgs, h=10):
    fig, ax = canvas(15, h, title)
    xs = {}
    top = h * 10 - 12
    for i, p in enumerate(parts):
        x = 12 + i * (126 / (len(parts) - 1))
        xs[p] = x
        box(ax, x - 11, top - 6, 22, 6, p, FILL3, size=8, weight="bold")
        ax.plot([x, x], [top - 6, 4], color="#b5c0ba", lw=1, linestyle="--")
    y = top - 11
    step = (top - 14) / len(msgs)
    for a, b, text, kind in msgs:
        if a == b:
            ax.annotate("", xy=(xs[a] + 0.5, y - 2.4), xytext=(xs[a] + 0.5, y),
                        arrowprops=dict(arrowstyle="-|>", connectionstyle="bar,fraction=-0.6", color=LINE))
            ax.text(xs[a] + 5, y - 1.2, text, fontsize=7, color=INK, va="center")
        else:
            ax.add_patch(FancyArrowPatch((xs[a], y), (xs[b], y), arrowstyle="-|>", mutation_scale=9,
                                         color=GREEN if kind == "req" else LINE,
                                         linestyle="--" if kind in ("ret", "audit") else "-"))
            ax.text((xs[a] + xs[b]) / 2, y + 1.2, text, fontsize=7, color=INK, ha="center")
        y -= step
    legend(ax, 3, 0.5, ["solid = request", "dashed = response / audit write", "self-arrow = internal step"])
    save(fig, name)


def sequences():
    sequence("sequence-registration.png", "Sequence 1 – Registration, consent and onboarding",
             ["Borrower", "React SPA", "FastAPI", "PostgreSQL"],
             [("Borrower", "React SPA", "fill registration form", "req"),
              ("React SPA", "FastAPI", "POST /auth/register", "req"),
              ("FastAPI", "PostgreSQL", "insert user (Argon2id) + USER_REGISTERED", "req"),
              ("FastAPI", "React SPA", "201 + HttpOnly JWT + CSRF cookies", "ret"),
              ("Borrower", "React SPA", "accept core consent", "req"),
              ("React SPA", "FastAPI", "POST /consent (X-CSRF-Token)", "req"),
              ("FastAPI", "PostgreSQL", "insert consent + CONSENT_GRANTED", "req"),
              ("Borrower", "React SPA", "choose Farmer, fill profile", "req"),
              ("React SPA", "FastAPI", "POST /borrowers/onboarding/farmer", "req"),
              ("FastAPI", "PostgreSQL", "insert profile + PROFILE_CREATED", "req"),
              ("FastAPI", "React SPA", "201 profile → dashboard", "ret")])
    sequence("sequence-evidence-upload.png", "Sequence 2 – Evidence submission with an encrypted document",
             ["Borrower", "React SPA", "FastAPI", "Encrypted store", "PostgreSQL"],
             [("React SPA", "FastAPI", "GET /evidence/categories", "req"),
              ("FastAPI", "React SPA", "categories + generated field specs", "ret"),
              ("Borrower", "React SPA", "fill form", "req"),
              ("React SPA", "FastAPI", "POST /evidence", "req"),
              ("FastAPI", "FastAPI", "validate details (Pydantic per category)", "self"),
              ("FastAPI", "PostgreSQL", "insert entry PENDING + EVIDENCE_SUBMITTED", "req"),
              ("Borrower", "React SPA", "attach PDF", "req"),
              ("React SPA", "FastAPI", "POST /evidence/{id}/documents", "req"),
              ("FastAPI", "FastAPI", "size, magic bytes, SHA-256", "self"),
              ("FastAPI", "Encrypted store", "Fernet encrypt, atomic write", "req"),
              ("FastAPI", "PostgreSQL", "insert document + DOCUMENT_UPLOADED", "req"),
              ("FastAPI", "React SPA", "201 document metadata", "ret")])
    sequence("sequence-verification.png", "Sequence 3 – Verification decision and assessment snapshot (one transaction)",
             ["Administrator", "React SPA", "FastAPI", "Assessment engine", "PostgreSQL"],
             [("Administrator", "React SPA", "open review queue, select entry", "req"),
              ("React SPA", "FastAPI", "GET /admin/evidence/{id}", "req"),
              ("Administrator", "React SPA", "Verify (optional note)", "req"),
              ("React SPA", "FastAPI", "POST /admin/evidence/{id}/verify", "req"),
              ("FastAPI", "PostgreSQL", "SELECT … FOR UPDATE", "req"),
              ("FastAPI", "PostgreSQL", "check PENDING + borrower consent", "req"),
              ("FastAPI", "PostgreSQL", "insert review, status VERIFIED", "req"),
              ("FastAPI", "PostgreSQL", "audit EVIDENCE_VERIFIED", "audit"),
              ("FastAPI", "Assessment engine", "assess(profile, evidence, today)", "req"),
              ("Assessment engine", "FastAPI", "Confidence + Financial Activity + Repayment", "ret"),
              ("FastAPI", "PostgreSQL", "snapshot if hash changed + audit", "audit"),
              ("FastAPI", "PostgreSQL", "COMMIT (all or nothing)", "req"),
              ("FastAPI", "React SPA", "200 decision", "ret")])


# ---------------------------------------------------------------- DFD
def dfd():
    fig, ax = canvas(16, 11.5, "CreditPro – Data flow diagram, level 1")
    ax.text(5, 106, "Level 0: Borrower ⇄ CreditPro ⇄ Administrator (profile, evidence, decisions in; status, assessment, audit out)",
            fontsize=8, color=MUTED)

    def proc(x, y, t):
        ax.add_patch(plt.Circle((x, y), 7, fc=FILL, ec=GREEN, lw=1.3))
        ax.text(x, y, t, ha="center", va="center", fontsize=7.3, color=INK)
        return (x - 7, y - 7, 14, 14)

    def store(x, y, t):
        ax.plot([x, x + 26], [y + 3, y + 3], color=INK, lw=1.1)
        ax.plot([x, x + 26], [y - 3, y - 3], color=INK, lw=1.1)
        ax.plot([x, x], [y - 3, y + 3], color=INK, lw=1.1)
        ax.text(x + 1.5, y, t, va="center", fontsize=7.3, color=INK)
        return (x, y - 3, 26, 6)

    B = box(ax, 3, 55, 18, 9, "Borrower", FILL3, weight="bold")
    A = box(ax, 140, 55, 18, 9, "Administrator", FILL3, weight="bold")
    p1 = proc(36, 90, "1\nAuthenticate\n& consent")
    p2 = proc(36, 60, "2\nManage\nprofile")
    p3 = proc(36, 26, "3\nSubmit evidence\n& documents")
    p4 = proc(104, 30, "4\nVerify /\nreject")
    p5 = proc(104, 78, "5\nAssess")
    d1 = store(52, 90, "D1 users, consent")
    d2 = store(52, 60, "D2 borrower_profiles")
    d3 = store(56, 34, "D3 evidence_records")
    d4 = store(56, 16, "D4 encrypted files")
    d5 = store(126, 14, "D5 evidence_reviews")
    d6 = store(126, 94, "D6 snapshots")
    d7 = store(126, 40, "D7 audit_logs")
    arrow(ax, B, p1, "credentials, consent")
    arrow(ax, B, p2, "profile")
    arrow(ax, B, p3, "entries, files")
    arrow(ax, p1, d1, both=True)
    arrow(ax, p2, d2, both=True)
    arrow(ax, p3, d3)
    arrow(ax, p3, d4)
    arrow(ax, d3, p4)
    arrow(ax, d4, p4, "decrypted view")
    arrow(ax, A, p4, "decision, reason")
    arrow(ax, p4, d5)
    arrow(ax, p4, p5, "trigger")
    arrow(ax, d2, p5, "profile")
    arrow(ax, d3, p5, "verified only")
    arrow(ax, p5, d6)
    arrow(ax, (97, 80), (12, 64.2), "assessment, explanations", rad=0.32)
    arrow(ax, d7, A, "audit trail")
    arrow(ax, p4, d7, dashed=True, color="#c2a35a")
    arrow(ax, p5, d7, dashed=True, color="#c2a35a")
    ax.text(126, 31, "Processes 1–3 also write D7\n(dashed links omitted for clarity)", fontsize=7, color=MUTED)
    legend(ax, 3, 2, ["circle = process", "open box = data store", "rectangle = external entity",
                      "dashed = audit write"])
    save(fig, "dfd-level-1.png")


# ---------------------------------------------------------------- deployment
def deployment():
    fig, ax = canvas(16, 8.5, "CreditPro – Deployment diagram")
    ax.add_patch(FancyBboxPatch((3, 8), 72, 66, boxstyle="round,pad=0,rounding_size=2", fc="#fbfdfb", ec=GREEN, lw=1.4))
    ax.text(5, 71, "Current: developer laptop (verified 21 Dec 2026)", fontsize=8.5, color=GREEN, weight="bold")
    br = box(ax, 7, 54, 22, 9, "Browser", FILL3)
    vite = box(ax, 40, 54, 30, 9, "Vite dev server :5173\nproxy /api → :8000")
    uv = box(ax, 40, 34, 30, 9, "Uvicorn + FastAPI :8000")
    pg = box(ax, 7, 14, 28, 10, "PostgreSQL 15\ncreditpro_dev / _test", FILL3)
    up = box(ax, 42, 14, 30, 10, "backend/private_uploads\n*.enc", FILL3)
    env = box(ax, 7, 34, 26, 9, "backend/.env (git-ignored)\nJWT secret, Fernet keys", FILL2, size=7.3)
    arrow(ax, br, vite, "HTTP")
    arrow(ax, vite, uv)
    arrow(ax, uv, pg, "SQL")
    arrow(ax, uv, up)
    arrow(ax, env, uv, dashed=True)

    ax.add_patch(FancyBboxPatch((82, 8), 76, 66, boxstyle="round,pad=0,rounding_size=2", fc="#fbfbfd", ec="#7a8aa8",
                                lw=1.4, linestyle="--"))
    ax.text(84, 71, "Target (not deployed yet)", fontsize=8.5, color="#4a5a78", weight="bold")
    cdn = box(ax, 86, 54, 28, 9, "Static hosting\nbuilt SPA", FILL3)
    rp = box(ax, 124, 54, 30, 9, "HTTPS reverse proxy\n(COOKIE_SECURE=true)", FILL3)
    app = box(ax, 124, 34, 30, 9, "FastAPI containers")
    mpg = box(ax, 86, 14, 30, 10, "Managed PostgreSQL\nnon-owner app role", FILL3)
    obj = box(ax, 124, 14, 30, 10, "Encrypted object\nstorage", FILL3)
    kms = box(ax, 86, 34, 28, 9, "Secrets manager / KMS", FILL2)
    arrow(ax, cdn, rp)
    arrow(ax, rp, app)
    arrow(ax, app, mpg)
    arrow(ax, app, obj)
    arrow(ax, kms, app, dashed=True)
    legend(ax, 3, 2, ["solid box = verified environment", "dashed box = planned, not built",
                      "dashed arrow = secrets injected at start"])
    save(fig, "deployment-diagram.png")


# ---------------------------------------------------------------- architecture overview
def architecture():
    fig, ax = canvas(16, 8, "CreditPro – High-level architecture")
    layers = [("Presentation", "React 19 + TypeScript + Vite + Tailwind + shadcn/ui · borrower and admin SPAs", FILL3),
              ("API", "FastAPI routers · Pydantic v2 · JWT cookie · CSRF · RBAC · consent gate · rate limit", FILL),
              ("Domain services", "auth · borrowers · evidence · verification · assessment (rules-v1.0, pure) · audit", FILL),
              ("Persistence", "SQLAlchemy 2 · Alembic (7 revisions) · PostgreSQL 15 · append-only audit trigger", FILL3),
              ("Private storage", "Fernet-encrypted files · random keys · 0600 · audited download", FILL2)]
    y = 62
    prev = None
    for name, text, fill in layers:
        b = box(ax, 30, y, 120, 9, text, fill, size=8.5)
        ax.text(27, y + 4.5, name, ha="right", va="center", fontsize=9, weight="bold", color=GREEN)
        if prev:
            arrow(ax, prev, b)
        prev = b
        y -= 14
    legend(ax, 3, 2, ["each band = layer", "arrow = calls downward only"])
    save(fig, "architecture-overview.png")


if __name__ == "__main__":
    er()
    use_case()
    component()
    sequences()
    dfd()
    deployment()
    architecture()
    print("written:", sorted(p.name for p in OUT.glob("*.png")))
