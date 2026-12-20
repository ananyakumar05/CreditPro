import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Download, FileText, Info, PauseCircle, XCircle } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { ApiError } from "@/api/client";
import { verificationApi } from "@/api/endpoints";
import { EvidenceBasisBadge, EvidenceStatusBadge } from "@/components/evidence/EvidenceBadges";
import { EvidenceDetailsList } from "@/components/evidence/EvidenceDetailsList";
import { ReviewOutcomeCard } from "@/components/evidence/ReviewOutcomeCard";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import type { AdminEvidenceResponse, CategorySpec, RejectionReasonOption } from "@/types/api";
import { formatINR } from "@/utils/format";

const TEXTAREA =
  "flex w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus-visible:border-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-700/30";

export function AdminEvidenceReviewPage() {
  const { id } = useParams();
  const [data, setData] = useState<AdminEvidenceResponse | null>(null);
  const [categories, setCategories] = useState<CategorySpec[]>([]);
  const [reasons, setReasons] = useState<RejectionReasonOption[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<"none" | "verify" | "reject">("none");
  const [note, setNote] = useState("");
  const [reasonCode, setReasonCode] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    try {
      setData(await verificationApi.evidence(id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load this entry.");
    }
  }, [id]);

  useEffect(() => {
    void load();
    verificationApi.categories().then(setCategories).catch(() => setCategories([]));
    verificationApi.rejectionReasons().then(setReasons).catch(() => setReasons([]));
  }, [load]);

  function openDecision(next: "none" | "verify" | "reject") {
    // Start every decision form empty so text from a cancelled form never carries over.
    setNote("");
    setReasonCode("");
    setMode(next);
  }

  async function submitDecision(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!id) return;
    setBusy(true);
    setError(null);
    try {
      const result =
        mode === "verify"
          ? await verificationApi.verify(id, note.trim() || null)
          : await verificationApi.reject(id, reasonCode, note.trim());
      setData(result);
      setMode("none");
      setNote("");
      setReasonCode("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The decision could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  const evidence = data?.evidence;
  const category = categories.find((c) => c.code === evidence?.category) ?? null;
  const isPending = evidence?.status === "PENDING";

  return (
    <AppShell title={evidence?.title ?? "Evidence review"} subtitle={evidence?.category_label}>
      <div className="mx-auto max-w-5xl space-y-5">
        <Link to="/admin/reviews" className="inline-flex items-center gap-1 text-sm text-emerald-800 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to review queue
        </Link>

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {data && evidence && (
          <div className="grid gap-5 lg:grid-cols-3">
            <div className="space-y-5 lg:col-span-2">
              {data.review_paused && isPending && (
                <Alert variant="warning">
                  <PauseCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                  <span>
                    Review paused: this borrower has withdrawn core processing consent. You cannot open their
                    documents or record a decision until consent is restored.
                  </span>
                </Alert>
              )}

              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center gap-2">
                    <EvidenceStatusBadge status={evidence.status} />
                    <EvidenceBasisBadge basis={evidence.evidence_basis} />
                    {evidence.resubmission_of_id && <Badge variant="outline">Resubmission</Badge>}
                  </div>
                </CardHeader>
                <CardContent>
                  <EvidenceDetailsList
                    record={evidence}
                    category={category}
                    renderLink={(linkId, label) => (
                      <Link to={`/admin/evidence/${linkId}`} className="text-emerald-800 hover:underline">
                        {label}
                      </Link>
                    )}
                  />
                </CardContent>
              </Card>

              {category && (
                <Alert variant="info">
                  <Info className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{category.flow_role_explanation}</span>
                </Alert>
              )}

              {evidence.invoice_payments && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Linked customer payments</CardTitle>
                    <CardDescription>{evidence.invoice_payments.note}</CardDescription>
                  </CardHeader>
                  <CardContent className="text-sm">
                    Linked: <strong>{formatINR(evidence.invoice_payments.linked_amount)}</strong> of{" "}
                    {formatINR(evidence.amount)} ({evidence.invoice_payments.coverage.replace(/_/g, " ").toLowerCase()}).
                  </CardContent>
                </Card>
              )}

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Supporting documents ({evidence.document_count})</CardTitle>
                  <CardDescription>
                    Opening a document decrypts it and is recorded in the audit trail.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {(evidence.documents ?? []).length === 0 ? (
                    <p className="text-sm text-slate-600">
                      No documents. This entry is self-declared; you may still verify it if the details are
                      credible, and it will count for less towards profile confidence.
                    </p>
                  ) : (
                    <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                      {(evidence.documents ?? []).map((doc) => (
                        <li key={doc.id} className="flex items-center justify-between gap-2 px-3 py-2.5">
                          <span className="flex min-w-0 items-center gap-2 text-sm">
                            <FileText className="h-4 w-4 shrink-0 text-slate-500" />
                            <span className="truncate">{doc.original_filename}</span>
                          </span>
                          {data.review_paused ? (
                            <Badge variant="amber">Paused</Badge>
                          ) : (
                            <Button asChild size="sm" variant="outline">
                              <a href={verificationApi.documentDownloadUrl(evidence.id, doc.id)} download>
                                <Download className="h-3.5 w-3.5" /> Open
                              </a>
                            </Button>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>

              {data.review && <ReviewOutcomeCard review={data.review} />}
              {data.original_review && (
                <ReviewOutcomeCard review={data.original_review} title="Decision on the original entry" />
              )}
            </div>

            <div className="space-y-5">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Borrower</CardTitle>
                </CardHeader>
                <CardContent className="space-y-1 text-sm">
                  <p className="font-medium text-slate-900">{data.borrower.entity_name}</p>
                  <p className="text-slate-600">
                    {data.borrower.segment === "FARMER" ? "Farmer" : "Startup"} ·{" "}
                    {[data.borrower.district, data.borrower.state].filter(Boolean).join(", ")}
                  </p>
                  <p className="text-slate-600">
                    {data.borrower.full_name} · {data.borrower.email}
                  </p>
                  <div className="flex flex-wrap gap-1 pt-1">
                    <Badge variant={data.borrower.consent_active ? "default" : "amber"}>
                      Core consent {data.borrower.consent_active ? "active" : "withdrawn"}
                    </Badge>
                    {data.borrower.is_synthetic && <Badge variant="secondary">Synthetic</Badge>}
                  </div>
                  <Link
                    to={`/admin/borrowers/${data.borrower.profile_id}`}
                    className="inline-block pt-2 text-emerald-800 hover:underline"
                  >
                    View borrower profile
                  </Link>
                </CardContent>
              </Card>

              {isPending && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Decision</CardTitle>
                    <CardDescription>
                      Decisions are final. Verify only what the details and documents support.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    {mode === "none" ? (
                      <div className="flex flex-col gap-2">
                        <Button disabled={data.review_paused} onClick={() => openDecision("verify")}>
                          <CheckCircle2 className="h-4 w-4" /> Verify
                        </Button>
                        <Button variant="destructive" disabled={data.review_paused} onClick={() => openDecision("reject")}>
                          <XCircle className="h-4 w-4" /> Reject
                        </Button>
                      </div>
                    ) : (
                      <form className="space-y-3" onSubmit={submitDecision}>
                        {mode === "reject" && (
                          <div className="space-y-1.5">
                            <Label htmlFor="reject-reason">
                              Reason<span className="text-red-600"> *</span>
                            </Label>
                            <Select
                              id="reject-reason"
                              required
                              value={reasonCode}
                              onChange={(e) => setReasonCode(e.target.value)}
                            >
                              <option value="">Select a reason…</option>
                              {reasons.map((r) => (
                                <option key={r.code} value={r.code}>
                                  {r.label}
                                </option>
                              ))}
                            </Select>
                          </div>
                        )}
                        <div className="space-y-1.5">
                          <Label htmlFor="decision-note">
                            {mode === "reject" ? (
                              <>
                                Explanation for the borrower<span className="text-red-600"> *</span>
                              </>
                            ) : (
                              "Note (optional)"
                            )}
                          </Label>
                          <textarea
                            id="decision-note"
                            className={TEXTAREA}
                            rows={4}
                            required={mode === "reject"}
                            minLength={mode === "reject" ? 5 : undefined}
                            maxLength={2000}
                            value={note}
                            onChange={(e) => setNote(e.target.value)}
                            placeholder={
                              mode === "reject"
                                ? "Explain what is wrong and how the borrower can correct it."
                                : "Optional note shown to the borrower."
                            }
                          />
                        </div>
                        <div className="flex gap-2">
                          <Button
                            type="submit"
                            variant={mode === "reject" ? "destructive" : "default"}
                            disabled={busy}
                          >
                            {busy ? "Saving…" : mode === "reject" ? "Confirm rejection" : "Confirm verification"}
                          </Button>
                          <Button type="button" variant="outline" onClick={() => openDecision("none")}>
                            Cancel
                          </Button>
                        </div>
                      </form>
                    )}
                  </CardContent>
                </Card>
              )}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
