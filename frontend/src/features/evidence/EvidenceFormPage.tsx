import { useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";

import { ApiError } from "@/api/client";
import { evidenceApi } from "@/api/endpoints";
import {
  ConsentRestrictionBanner,
  useHasCoreConsent,
} from "@/components/evidence/ConsentRestrictionBanner";
import { EvidenceForm } from "@/components/evidence/EvidenceForm";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import type { CategorySpec, EvidenceResponse } from "@/types/api";

/** Create a new entry, edit a pending one, or resubmit a rejected one. */
export function EvidenceFormPage({ mode = "edit" }: { mode?: "edit" | "resubmit" }) {
  const { id } = useParams();
  const isResubmit = mode === "resubmit" && Boolean(id);
  const isEdit = Boolean(id) && !isResubmit;
  const navigate = useNavigate();
  const hasConsent = useHasCoreConsent();
  const [categories, setCategories] = useState<CategorySpec[] | null>(null);
  const [existing, setExisting] = useState<EvidenceResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([evidenceApi.getCategories(), id ? evidenceApi.get(id) : Promise.resolve(null)])
      .then(([cats, record]) => {
        setCategories(cats);
        if (record && mode === "resubmit" && !record.can_resubmit) {
          setError("Only rejected entries that have not been resubmitted can be resubmitted.");
        } else if (record && mode === "edit" && !record.can_edit) {
          setError("This entry is locked and can no longer be edited.");
        }
        setExisting(record);
      })
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load the evidence form."),
      );
  }, [id, mode]);

  const ready = categories !== null && (!id || existing !== null);
  const blocked = Boolean(
    existing && ((isEdit && !existing.can_edit) || (isResubmit && !existing.can_resubmit)),
  );

  return (
    <AppShell
      title={isResubmit ? "Resubmit Evidence" : isEdit ? "Edit Evidence" : "Add Evidence"}
      subtitle={
        isResubmit
          ? "Correct the rejected entry. A new pending entry is created and linked to the original."
          : isEdit
            ? "Pending entries can be corrected until an administrator reviews them."
            : "New entries start as pending and are reviewed by an administrator."
      }
    >
      <div className="mx-auto max-w-4xl space-y-5">
        <ConsentRestrictionBanner />
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}
        {isResubmit && existing?.review?.note && (
          <Alert variant="warning">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <span>
              Rejected because: {existing.review.reason_label}. {existing.review.note}
            </span>
          </Alert>
        )}
        {ready && !blocked && (
          <EvidenceForm
            categories={categories}
            initial={existing ?? undefined}
            submitLabel={isResubmit ? "Resubmit for review" : isEdit ? "Save changes" : "Submit for review"}
            disabled={!hasConsent}
            onCancel={() => navigate(isEdit && id ? `/evidence/${id}` : "/evidence")}
            onSubmit={async ({ category, ...payload }) => {
              const saved =
                isResubmit && id
                  ? await evidenceApi.resubmit(id, payload)
                  : isEdit && id
                    ? await evidenceApi.update(id, payload)
                    : await evidenceApi.create({ category, ...payload });
              navigate(`/evidence/${saved.id}`, { replace: true, state: { saved: true } });
            }}
          />
        )}
      </div>
    </AppShell>
  );
}
