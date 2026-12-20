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

/** Create a new entry (no :id) or edit a pending one (with :id). */
export function EvidenceFormPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const hasConsent = useHasCoreConsent();
  const [categories, setCategories] = useState<CategorySpec[] | null>(null);
  const [existing, setExisting] = useState<EvidenceResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([evidenceApi.getCategories(), id ? evidenceApi.get(id) : Promise.resolve(null)])
      .then(([cats, record]) => {
        setCategories(cats);
        if (record && !record.can_edit) {
          setError("This entry is locked and can no longer be edited.");
        }
        setExisting(record);
      })
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load the evidence form."),
      );
  }, [id]);

  const ready = categories !== null && (!isEdit || existing !== null);

  return (
    <AppShell
      title={isEdit ? "Edit Evidence" : "Add Evidence"}
      subtitle={
        isEdit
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
        {ready && !(isEdit && existing && !existing.can_edit) && (
          <EvidenceForm
            categories={categories}
            initial={existing ?? undefined}
            submitLabel={isEdit ? "Save changes" : "Submit for review"}
            disabled={!hasConsent}
            onCancel={() => navigate(isEdit && id ? `/evidence/${id}` : "/evidence")}
            onSubmit={async ({ category, ...payload }) => {
              const saved =
                isEdit && id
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
