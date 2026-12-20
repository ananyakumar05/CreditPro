import { useEffect, useState } from "react";
import { PauseCircle } from "lucide-react";

import { ApiError } from "@/api/client";
import { assessmentApi } from "@/api/endpoints";
import { AssessmentView } from "@/components/assessment/AssessmentView";
import { SnapshotHistory } from "@/components/assessment/SnapshotHistory";
import { Alert } from "@/components/ui/alert";
import type { AdminAssessmentView, AssessmentResult } from "@/types/api";

export function AdminAssessmentPanel({ profileId }: { profileId: string }) {
  const [view, setView] = useState<AdminAssessmentView | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selected, setSelected] = useState<AssessmentResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    assessmentApi
      .forBorrower(profileId)
      .then(setView)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load the assessment."));
  }, [profileId]);

  useEffect(() => {
    if (!selectedId) {
      setSelected(null);
      return;
    }
    assessmentApi.borrowerSnapshot(profileId, selectedId).then((d) => setSelected(d.result)).catch(() => setSelected(null));
  }, [profileId, selectedId]);

  if (error) return <Alert variant="destructive">{error}</Alert>;
  if (!view) return <p className="text-sm text-slate-600">Loading assessment…</p>;
  const shown = selectedId ? selected : view.live;
  return (
    <div className="grid gap-5 xl:grid-cols-4">
      <div className="space-y-5 xl:col-span-3">
        {!view.live && !selectedId && (
          <Alert variant="warning">
            <PauseCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <span>{view.live_unavailable_reason}</span>
          </Alert>
        )}
        {shown && <AssessmentView result={shown} />}
      </div>
      <SnapshotHistory snapshots={view.snapshots} selectedId={selectedId} onSelect={setSelectedId} />
    </div>
  );
}
