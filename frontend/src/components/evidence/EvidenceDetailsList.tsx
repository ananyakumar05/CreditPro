import type { ReactNode } from "react";

import { FLOW_ROLE_LABELS } from "@/components/evidence/EvidenceBadges";
import type { CategorySpec, EvidenceResponse, FieldSpec } from "@/types/api";
import { formatDate, formatDateTime, formatINR, formatPeriod } from "@/utils/format";

export function displayFieldValue(field: FieldSpec | undefined, value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (!field) return String(value);
  if (field.type === "select") {
    return field.options?.find((o) => o.value === value)?.label ?? String(value);
  }
  if (field.type === "date") return formatDate(String(value));
  if (field.type === "boolean") return value ? "Yes" : "No";
  if (field.label.includes("₹")) return formatINR(String(value));
  return String(value);
}

export function DetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 border-b border-slate-100 py-2.5 last:border-0 sm:flex-row sm:justify-between sm:gap-4">
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="text-sm text-slate-900 sm:text-right">{children}</dd>
    </div>
  );
}

/** Read-only rows for an evidence entry, labelled from its category spec. */
export function EvidenceDetailsList({
  record,
  category,
  renderLink,
}: {
  record: EvidenceResponse;
  category: CategorySpec | null;
  renderLink: (id: string, label: string) => ReactNode;
}) {
  return (
    <dl>
      <DetailRow label="Category">{record.category_label}</DetailRow>
      <DetailRow label="Treated as">{FLOW_ROLE_LABELS[record.flow_role]}</DetailRow>
      <DetailRow label="Period">{formatPeriod(record.period_start, record.period_end)}</DetailRow>
      <DetailRow label={category?.amount_label ?? "Amount"}>{formatINR(record.amount)}</DetailRow>
      {(category?.fields ?? []).map((field) => (
        <DetailRow key={field.name} label={field.label}>
          {field.type === "evidence_ref"
            ? record.linked_invoice
              ? renderLink(
                  record.linked_invoice.id,
                  `${record.linked_invoice.title} (${formatINR(record.linked_invoice.amount)})`,
                )
              : "—"
            : displayFieldValue(field, record.details[field.name])}
        </DetailRow>
      ))}
      {record.description && <DetailRow label="Notes">{record.description}</DetailRow>}
      <DetailRow label="Submitted">{formatDateTime(record.submitted_at)}</DetailRow>
      {record.status !== "PENDING" && (
        <DetailRow label="Status changed">{formatDateTime(record.status_changed_at)}</DetailRow>
      )}
      {record.resubmission_of_id && (
        <DetailRow label="Resubmission of">{renderLink(record.resubmission_of_id, "Original (rejected) entry")}</DetailRow>
      )}
      {record.resubmitted_as_id && (
        <DetailRow label="Resubmitted as">{renderLink(record.resubmitted_as_id, "Corrected entry")}</DetailRow>
      )}
    </dl>
  );
}
