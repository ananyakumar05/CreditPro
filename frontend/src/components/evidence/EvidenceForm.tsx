import { useEffect, useMemo, useState, type FormEvent } from "react";
import { AlertCircle, Info } from "lucide-react";

import { ApiError } from "@/api/client";
import { evidenceApi } from "@/api/endpoints";
import {
  FLOW_ROLE_LABELS,
  FLOW_ROLE_SHORT_LABELS,
} from "@/components/evidence/EvidenceBadges";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import type {
  CategorySpec,
  EvidencePayload,
  EvidenceResponse,
  FieldSpec,
} from "@/types/api";
import { formatINR, todayISO } from "@/utils/format";

const GROUP_LABELS: Record<CategorySpec["group"], string> = {
  INCOME: "Income",
  COSTS: "Costs",
  ACTIVITY: "Activity",
  RECURRING: "Recurring obligations & repayments",
  CORROBORATION: "Summaries",
};
const GROUP_ORDER: CategorySpec["group"][] = [
  "INCOME",
  "COSTS",
  "ACTIVITY",
  "RECURRING",
  "CORROBORATION",
];

type DetailValues = Record<string, string | boolean>;

function initialDetails(category: CategorySpec, existing?: Record<string, unknown>): DetailValues {
  const values: DetailValues = {};
  for (const field of category.fields) {
    const current = existing?.[field.name];
    if (current !== undefined && current !== null) {
      values[field.name] = typeof current === "boolean" ? current : String(current);
    } else if (field.default !== undefined && field.default !== null) {
      values[field.name] = typeof field.default === "boolean" ? field.default : String(field.default);
    } else {
      values[field.name] = field.type === "boolean" ? false : "";
    }
  }
  return values;
}

function serialiseDetails(category: CategorySpec, values: DetailValues): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const field of category.fields) {
    const raw = values[field.name];
    if (field.type === "boolean") {
      out[field.name] = Boolean(raw);
      continue;
    }
    const text = typeof raw === "string" ? raw.trim() : "";
    if (text === "") continue; // optional and empty: let the server apply defaults
    out[field.name] = field.type === "integer" ? Number(text) : text;
  }
  return out;
}

function DetailField({
  field,
  value,
  onChange,
  refOptions,
  disabled,
}: {
  field: FieldSpec;
  value: string | boolean;
  onChange: (value: string | boolean) => void;
  refOptions: EvidenceResponse[];
  disabled: boolean;
}) {
  const id = `detail-${field.name}`;
  const label = (
    <Label htmlFor={id}>
      {field.label}
      {field.required && <span className="text-red-600"> *</span>}
    </Label>
  );

  if (field.type === "boolean") {
    return (
      <label className="flex items-center gap-2 text-sm text-slate-800">
        <input
          id={id}
          type="checkbox"
          checked={Boolean(value)}
          disabled={disabled}
          onChange={(e) => onChange(e.target.checked)}
        />
        {field.label}
      </label>
    );
  }

  if (field.type === "select" || field.type === "evidence_ref") {
    const options =
      field.type === "select"
        ? (field.options ?? []).map((o) => ({ value: o.value, label: o.label }))
        : refOptions.map((r) => ({
            value: r.id,
            label: `${r.title} · ${formatINR(r.amount)} (${r.status.toLowerCase()})`,
          }));
    return (
      <div className="space-y-1.5">
        {label}
        <Select
          id={id}
          value={String(value)}
          disabled={disabled}
          required={field.required}
          onChange={(e) => onChange(e.target.value)}
        >
          <option value="">{field.required ? "Select…" : "None"}</option>
          {options.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
        {field.type === "evidence_ref" && refOptions.length === 0 && (
          <p className="text-xs text-slate-500">
            No pending or verified entries of this kind yet. You can leave this empty.
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-1.5">
      {label}
      <Input
        id={id}
        type={field.type === "date" ? "date" : field.type === "text" ? "text" : "number"}
        step={field.type === "number" ? "0.01" : field.type === "integer" ? "1" : undefined}
        min={field.min ?? undefined}
        max={field.max ?? undefined}
        maxLength={field.max_length ?? undefined}
        required={field.required}
        disabled={disabled}
        value={String(value)}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}

export function EvidenceForm({
  categories,
  initial,
  submitLabel,
  disabled = false,
  onSubmit,
  onCancel,
}: {
  categories: CategorySpec[];
  initial?: EvidenceResponse;
  submitLabel: string;
  disabled?: boolean;
  onSubmit: (payload: EvidencePayload & { category: string }) => Promise<void>;
  onCancel: () => void;
}) {
  const isEdit = Boolean(initial);
  const [categoryCode, setCategoryCode] = useState<string>(initial?.category ?? "");
  const category = useMemo(
    () => categories.find((c) => c.code === categoryCode) ?? null,
    [categories, categoryCode],
  );

  const [title, setTitle] = useState(initial?.title ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [periodStart, setPeriodStart] = useState(initial?.period_start ?? "");
  const [periodEnd, setPeriodEnd] = useState(initial?.period_end ?? "");
  const [amount, setAmount] = useState(initial?.amount ?? "");
  const [details, setDetails] = useState<DetailValues>({});
  const [refOptions, setRefOptions] = useState<EvidenceResponse[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (category) {
      setDetails(initialDetails(category, initial?.category === category.code ? initial.details : undefined));
    }
  }, [category, initial]);

  const refCategory = category?.fields.find((f) => f.type === "evidence_ref")?.ref_category;
  useEffect(() => {
    if (!refCategory) {
      setRefOptions([]);
      return;
    }
    evidenceApi
      .list({ category: refCategory })
      .then((items) =>
        setRefOptions(items.filter((i) => i.status === "PENDING" || i.status === "VERIFIED")),
      )
      .catch(() => setRefOptions([]));
  }, [refCategory]);

  const today = todayISO();

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!category) return;
    setError(null);
    if (periodEnd && periodStart && periodEnd < periodStart) {
      setError("Period end must be on or after period start.");
      return;
    }
    setIsSubmitting(true);
    try {
      await onSubmit({
        category: category.code,
        title: title.trim(),
        description: description.trim() || null,
        period_start: periodStart,
        period_end: periodEnd,
        amount: amount === "" ? null : String(amount),
        details: serialiseDetails(category, details),
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save this entry. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  }

  if (!category) {
    return (
      <div className="space-y-6">
        <p className="text-sm text-slate-600">
          Choose the kind of evidence you want to add. Only categories relevant to your segment are shown.
        </p>
        {GROUP_ORDER.map((group) => {
          const items = categories.filter((c) => c.group === group);
          if (items.length === 0) return null;
          return (
            <section key={group} className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-800">{GROUP_LABELS[group]}</h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {items.map((c) => (
                  <button
                    key={c.code}
                    type="button"
                    disabled={disabled}
                    onClick={() => setCategoryCode(c.code)}
                    className="rounded-lg border border-slate-200 bg-white p-4 text-left shadow-xs transition hover:border-emerald-700 hover:shadow-sm disabled:opacity-50"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-900">{c.label}</span>
                      <Badge variant="secondary" className="shrink-0 text-[10px]">
                        {FLOW_ROLE_SHORT_LABELS[c.flow_role]}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{c.description}</p>
                  </button>
                ))}
              </div>
            </section>
          );
        })}
        <Button variant="outline" type="button" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    );
  }

  return (
    <form className="space-y-5" onSubmit={handleSubmit}>
      {error && (
        <Alert variant="destructive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle className="text-base">{category.label}</CardTitle>
            {!isEdit && (
              <Button type="button" variant="ghost" size="sm" onClick={() => setCategoryCode("")}>
                Change category
              </Button>
            )}
          </div>
          <CardDescription>{category.description}</CardDescription>
          <Alert variant="info" className="mt-2">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              <strong>{FLOW_ROLE_LABELS[category.flow_role]}:</strong> {category.flow_role_explanation}
            </span>
          </Alert>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="evidence-title">
              Short title<span className="text-red-600"> *</span>
            </Label>
            <Input
              id="evidence-title"
              required
              minLength={3}
              maxLength={200}
              disabled={disabled}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Kharif paddy sale to FPO"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="evidence-start">
                Period start<span className="text-red-600"> *</span>
              </Label>
              <Input
                id="evidence-start"
                type="date"
                required
                max={today}
                disabled={disabled}
                value={periodStart}
                onChange={(e) => setPeriodStart(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="evidence-end">
                Period end<span className="text-red-600"> *</span>
              </Label>
              <Input
                id="evidence-end"
                type="date"
                required
                min={periodStart || undefined}
                max={category.allows_future_period_end ? undefined : today}
                disabled={disabled}
                value={periodEnd}
                onChange={(e) => setPeriodEnd(e.target.value)}
              />
            </div>
            <p className="text-xs text-slate-500 sm:col-span-2">
              {category.period_hint} One entry can cover up to 12 months.
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="evidence-amount">
              {category.amount_label}
              {category.amount_required && <span className="text-red-600"> *</span>}
            </Label>
            <Input
              id="evidence-amount"
              type="number"
              step="0.01"
              min={category.amount_required ? "0.01" : "0"}
              required={category.amount_required}
              disabled={disabled}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {category.fields.map((field) => (
              <DetailField
                key={field.name}
                field={field}
                value={details[field.name] ?? ""}
                refOptions={refOptions}
                disabled={disabled}
                onChange={(value) => setDetails((prev) => ({ ...prev, [field.name]: value }))}
              />
            ))}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="evidence-description">Notes (optional)</Label>
            <textarea
              id="evidence-description"
              maxLength={2000}
              rows={3}
              disabled={disabled}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="flex w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus-visible:border-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-700/30"
              placeholder="Anything a reviewer should know. Avoid sharing account numbers or ID numbers."
            />
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={disabled || isSubmitting}>
          {isSubmitting ? "Saving…" : submitLabel}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
