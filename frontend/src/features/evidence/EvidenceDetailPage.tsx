import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Info, Pencil, RotateCcw, Undo2 } from "lucide-react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";

import { ApiError } from "@/api/client";
import { evidenceApi } from "@/api/endpoints";
import {
  ConsentRestrictionBanner,
  useHasCoreConsent,
} from "@/components/evidence/ConsentRestrictionBanner";
import { EvidenceDetailsList } from "@/components/evidence/EvidenceDetailsList";
import { EvidenceDocuments } from "@/components/evidence/EvidenceDocuments";
import { ReviewOutcomeCard } from "@/components/evidence/ReviewOutcomeCard";
import {
  EvidenceBasisBadge,
  EvidenceStatusBadge,
  STATUS_EXPLANATIONS,
} from "@/components/evidence/EvidenceBadges";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { CategorySpec, EvidenceResponse } from "@/types/api";
import { formatINR } from "@/utils/format";

const COVERAGE_LABELS = {
  NO_LINKED_PAYMENTS: "No linked payments yet",
  PARTLY_PAID: "Partly paid",
  FULLY_PAID: "Fully paid",
} as const;

export function EvidenceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const hasConsent = useHasCoreConsent();
  const [record, setRecord] = useState<EvidenceResponse | null>(null);
  const [category, setCategory] = useState<CategorySpec | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const justSaved = Boolean((location.state as { saved?: boolean } | null)?.saved);

  const load = useCallback(async () => {
    if (!id) return;
    try {
      const [rec, cats] = await Promise.all([evidenceApi.get(id), evidenceApi.getCategories()]);
      setRecord(rec);
      setCategory(cats.find((c) => c.code === rec.category) ?? null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load this entry.");
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleWithdraw() {
    if (!record) return;
    if (
      !window.confirm(
        "Withdraw this entry? It stays in your history but will not be reviewed or counted. This cannot be undone.",
      )
    ) {
      return;
    }
    setIsBusy(true);
    setError(null);
    try {
      setRecord(await evidenceApi.withdraw(record.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not withdraw this entry.");
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <AppShell title={record?.title ?? "Evidence entry"} subtitle={record?.category_label}>
      <div className="mx-auto max-w-4xl space-y-5">
        <Link to="/evidence" className="inline-flex items-center gap-1 text-sm text-emerald-800 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to my evidence
        </Link>

        <ConsentRestrictionBanner />

        {justSaved && record?.status === "PENDING" && (
          <Alert variant="info">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
            <span>
              Saved. This entry is now pending administrator review. You can attach supporting
              documents below.
            </span>
          </Alert>
        )}

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {record && (
          <>
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center gap-2">
                  <EvidenceStatusBadge status={record.status} />
                  <EvidenceBasisBadge basis={record.evidence_basis} />
                </div>
                <CardDescription className="pt-2">{STATUS_EXPLANATIONS[record.status]}</CardDescription>
              </CardHeader>
              <CardContent>
                <EvidenceDetailsList
                  record={record}
                  category={category}
                  renderLink={(linkId, label) => (
                    <Link to={`/evidence/${linkId}`} className="text-emerald-800 hover:underline">
                      {label}
                    </Link>
                  )}
                />
              </CardContent>
            </Card>

            {record.review && <ReviewOutcomeCard review={record.review} />}

            {record.can_resubmit && (
              <Alert variant="warning">
                <RotateCcw className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <div className="space-y-2">
                  <p>
                    You can submit a corrected version of this entry. The rejected entry stays in your history
                    and the new one links back to it. Attach documents to the new entry again.
                  </p>
                  <Button size="sm" disabled={!hasConsent} onClick={() => navigate(`/evidence/${record.id}/resubmit`)}>
                    Resubmit corrected entry
                  </Button>
                </div>
              </Alert>
            )}

            {category && (
              <Alert variant="info">
                <Info className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{category.flow_role_explanation}</span>
              </Alert>
            )}

            {record.invoice_payments && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">
                    Linked customer payments · {COVERAGE_LABELS[record.invoice_payments.coverage]}
                  </CardTitle>
                  <CardDescription>{record.invoice_payments.note}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 text-sm">
                  <p>
                    Linked so far: <strong>{formatINR(record.invoice_payments.linked_amount)}</strong> of{" "}
                    {formatINR(record.amount)} invoiced.
                  </p>
                  {record.invoice_payments.linked_payments.map((p) => (
                    <div key={p.id} className="flex justify-between border-t border-slate-100 pt-2">
                      <Link to={`/evidence/${p.id}`} className="text-emerald-800 hover:underline">
                        {p.title}
                      </Link>
                      <span className="text-slate-600">
                        {formatINR(p.amount)} · {p.status.toLowerCase()}
                      </span>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}

            <EvidenceDocuments record={record} canUpload={hasConsent} onChanged={load} />

            {(record.can_edit || record.can_withdraw) && (
              <div className="flex flex-wrap gap-3">
                {record.can_edit && (
                  <Button
                    onClick={() => navigate(`/evidence/${record.id}/edit`)}
                    disabled={!hasConsent || isBusy}
                  >
                    <Pencil className="h-4 w-4" /> Edit entry
                  </Button>
                )}
                {record.can_withdraw && (
                  <Button variant="outline" onClick={handleWithdraw} disabled={isBusy}>
                    <Undo2 className="h-4 w-4" /> Withdraw entry
                  </Button>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
