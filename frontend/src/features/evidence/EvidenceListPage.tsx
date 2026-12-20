import { useEffect, useMemo, useState } from "react";
import { AlertCircle, FilePlus2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { evidenceApi } from "@/api/endpoints";
import {
  ConsentRestrictionBanner,
  useHasCoreConsent,
} from "@/components/evidence/ConsentRestrictionBanner";
import {
  EvidenceBasisBadge,
  EvidenceStatusBadge,
  FLOW_ROLE_LABELS,
} from "@/components/evidence/EvidenceBadges";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import type { CategorySpec, EvidenceResponse, EvidenceStatus } from "@/types/api";
import { formatINR, formatPeriod } from "@/utils/format";

const STATUSES: EvidenceStatus[] = ["PENDING", "VERIFIED", "REJECTED", "WITHDRAWN"];

export function EvidenceListPage() {
  const navigate = useNavigate();
  const hasConsent = useHasCoreConsent();
  const [items, setItems] = useState<EvidenceResponse[]>([]);
  const [categories, setCategories] = useState<CategorySpec[]>([]);
  const [statusFilter, setStatusFilter] = useState<EvidenceStatus | "">("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    evidenceApi.getCategories().then(setCategories).catch(() => setCategories([]));
  }, []);

  useEffect(() => {
    setIsLoading(true);
    setError(null);
    evidenceApi
      .list({ status: statusFilter || undefined, category: categoryFilter || undefined })
      .then(setItems)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load your evidence."),
      )
      .finally(() => setIsLoading(false));
  }, [statusFilter, categoryFilter]);

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const item of items) c[item.status] = (c[item.status] ?? 0) + 1;
    return c;
  }, [items]);

  return (
    <AppShell
      title="My Evidence"
      subtitle="Financial and activity records you have submitted for review. Only verified evidence counts towards financial figures."
    >
      <div className="space-y-5">
        <ConsentRestrictionBanner />

        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex flex-wrap gap-3">
            <div className="w-44">
              <label className="text-xs font-medium text-slate-600" htmlFor="filter-status">
                Status
              </label>
              <Select
                id="filter-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as EvidenceStatus | "")}
              >
                <option value="">All statuses</option>
                {STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s.charAt(0) + s.slice(1).toLowerCase()}
                  </option>
                ))}
              </Select>
            </div>
            <div className="w-64">
              <label className="text-xs font-medium text-slate-600" htmlFor="filter-category">
                Category
              </label>
              <Select
                id="filter-category"
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
              >
                <option value="">All categories</option>
                {categories.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.label}
                  </option>
                ))}
              </Select>
            </div>
          </div>
          <Button onClick={() => navigate("/evidence/new")} disabled={!hasConsent}>
            <FilePlus2 className="h-4 w-4" />
            Add evidence
          </Button>
        </div>

        {!statusFilter && !categoryFilter && items.length > 0 && (
          <p className="text-xs text-slate-600">
            {items.length} entries · {counts.PENDING ?? 0} pending · {counts.VERIFIED ?? 0} verified ·{" "}
            {counts.REJECTED ?? 0} rejected · {counts.WITHDRAWN ?? 0} withdrawn
          </p>
        )}

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {isLoading ? (
          <p className="text-sm text-slate-600">Loading evidence…</p>
        ) : items.length === 0 ? (
          <Card>
            <CardContent className="py-10 text-center text-sm text-slate-600">
              {statusFilter || categoryFilter
                ? "No entries match these filters."
                : "You have not submitted any evidence yet. Missing evidence lowers profile confidence only; it is never treated as negative financial behaviour."}
            </CardContent>
          </Card>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Entry</th>
                  <th className="px-4 py-3">Period</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3">Basis</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <Link to={`/evidence/${item.id}`} className="font-medium text-emerald-800 hover:underline">
                        {item.title}
                      </Link>
                      <div className="text-xs text-slate-500">
                        {item.category_label} · {FLOW_ROLE_LABELS[item.flow_role]}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {formatPeriod(item.period_start, item.period_end)}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-slate-800">
                      {formatINR(item.amount)}
                    </td>
                    <td className="px-4 py-3">
                      <EvidenceBasisBadge basis={item.evidence_basis} />
                    </td>
                    <td className="px-4 py-3">
                      <EvidenceStatusBadge status={item.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AppShell>
  );
}
