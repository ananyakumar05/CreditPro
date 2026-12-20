import { useEffect, useState } from "react";
import { AlertCircle, ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";

import { ApiError } from "@/api/client";
import { assessmentApi } from "@/api/endpoints";
import { AssessmentView } from "@/components/assessment/AssessmentView";
import { SnapshotHistory } from "@/components/assessment/SnapshotHistory";
import { useHasCoreConsent } from "@/components/evidence/ConsentRestrictionBanner";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import type { AssessmentResult, SnapshotSummary } from "@/types/api";
import { formatDateTime } from "@/utils/format";

export function AssessmentPage() {
  const hasConsent = useHasCoreConsent();
  const [live, setLive] = useState<AssessmentResult | null>(null);
  const [snapshots, setSnapshots] = useState<SnapshotSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selected, setSelected] = useState<AssessmentResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    assessmentApi.mySnapshots().then(setSnapshots).catch(() => setSnapshots([]));
    if (hasConsent) {
      assessmentApi
        .mine()
        .then(setLive)
        .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load your assessment."));
    }
  }, [hasConsent]);

  useEffect(() => {
    if (!selectedId) {
      setSelected(null);
      return;
    }
    assessmentApi
      .mySnapshot(selectedId)
      .then((d) => setSelected(d.result))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load the snapshot."));
  }, [selectedId]);

  const shown = selectedId ? selected : live;
  const selectedSummary = snapshots.find((s) => s.id === selectedId);

  return (
    <AppShell
      title="Assessment & Progress"
      subtitle="A transparent, rule-based view of your evidence. CreditPro is not a lender and this is not a credit score."
    >
      <div className="grid gap-5 xl:grid-cols-4">
        <div className="space-y-5 xl:col-span-3">
          {error && (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </Alert>
          )}
          {!hasConsent && !selectedId && (
            <Alert variant="warning">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <span>
                Core processing consent is withdrawn, so no new assessment is produced. Earlier snapshots remain
                available on the right.{" "}
                <Link to="/dashboard" className="font-medium underline">
                  Restore consent on your dashboard
                </Link>
                .
              </span>
            </Alert>
          )}
          {selectedSummary && (
            <Alert variant="info">
              <span>Showing the snapshot saved on {formatDateTime(selectedSummary.created_at)}.</span>
            </Alert>
          )}
          {shown && <AssessmentView result={shown} />}
        </div>
        <div>
          <SnapshotHistory snapshots={snapshots} selectedId={selectedId} onSelect={setSelectedId} />
        </div>
      </div>
    </AppShell>
  );
}
